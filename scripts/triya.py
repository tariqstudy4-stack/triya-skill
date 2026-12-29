#!/usr/bin/env python3
"""Checks, calculates and reports a study.json. Python 3.10+, nothing to install.

    triya.py check    study.json
    triya.py approve  study.json --by NAME [--why REASON]
    triya.py calc     study.json
    triya.py templates
    triya.py report   study.json --template lca [--look clean] [--out FILE] [--pdf]
"""
import argparse
import copy
import csv
import datetime
import hashlib
import json
import math
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

RUNS = 2000
MATERIAL = 0.05  # a gap that can move the total by more than 5 % needs real data
Z90 = 1.645      # a 90 % range reaches this many standard deviations to each side

UNITS = {}
for group in ({"g": 1, "kg": 1e3, "t": 1e6}, {"Wh": 1, "kWh": 1e3, "MWh": 1e6, "GWh": 1e9, "MJ": 1e3 / 3.6, "GJ": 1e6 / 3.6},
              {"ml": 1, "l": 1e3, "m3": 1e6}, {"mm": 1, "cm": 10, "m": 1e3, "km": 1e6}, {"cm2": 1, "m2": 1e4, "ha": 1e8},
              {"kgkm": 1, "tkm": 1e3}, {"min": 1, "h": 60, "day": 1440}):
    for unit, size in group.items():
        UNITS[unit] = (size, id(group), group)

NEEDED = {
    "product": ["functional_unit", "boundary", "allocation", "end_of_life", "electricity", "data_gaps", "use_of_result"],
    "company": ["company_boundary", "scope2", "scope3", "base_year", "data_gaps", "use_of_result"],
}
# Typical error of a footprint by share of real supplier data, EU-27 industries 2022.
# https://github.com/tariqstudy4-stack/scope3-data-dilemma
BENCHMARK = ((0, 13.8), (20, 13.8), (30, 13.2), (40, 10.9), (50, 9.1), (60, 7.4), (80, 3.9))


class StudyError(Exception):
    """Something in the study has to be fixed first."""


def convert(amount, unit, to):
    if unit == to:
        return amount
    a, b = UNITS.get(unit), UNITS.get(to)
    if not a or not b or a[1] != b[1]:
        raise StudyError(f"can't convert {unit} to {to}")
    return amount * a[0] / b[0]


# ── study ───────────────────────────────────────────────────────────────────
def items(study):
    """Every line with a factor or a link, as (owner, item)."""
    if study.get("kind") == "company":
        return [(a, a) for a in study.get("activities", [])]
    return [(p, u) for p in study.get("processes", []) for u in p.get("uses", [])]


def factor_of(item):
    if item.get("factor") is not None:
        return item["factor"]
    return statistics.median(item["similar"]) if item.get("similar") else None


def fingerprint(study):
    """Changes when anything changes that affects the result or its meaning."""
    keys = ("kind", "functional_unit", "boundary", "warming_values", "decisions", "guess", "processes", "products",
            "activities", "scope2_method", "what_if", "left_out")
    text = json.dumps({k: study.get(k) for k in keys}, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def check(study):
    """(errors, warnings). Errors stop the calculation."""
    errors, warnings = [], []
    kind = study.get("kind")
    if kind not in NEEDED:
        return ['"kind" must be "product" or "company"'], []
    for key in ("title", "goal", "boundary"):
        if not study.get(key):
            errors.append(f'"{key}" is empty')
    if kind == "product" and not study.get("functional_unit"):
        errors.append('"functional_unit" is empty')
    if not study.get("guess"):
        warnings.append("no guess was recorded before the calculation")

    # decisions
    decisions = {d.get("id"): d for d in study.get("decisions", [])}
    needed = NEEDED[kind] + (["same_function"] if len(study.get("products", [])) > 1 else [])
    tested = {w.get("decision") for w in study.get("what_if", [])}
    for name in needed:
        d = decisions.get(name)
        if not d or not d.get("choice") or not d.get("why"):
            errors.append(f'decision "{name}" needs a choice and a reason (why)')
            continue
        if not d.get("against"):
            warnings.append(f'decision "{name}" has no argument against it')
        if d.get("flip") == "no" and name not in tested:
            errors.append(f'decision "{name}" would change if the result got worse, so it needs a what_if')

    # evidence
    evidence = {e.get("id"): e for e in study.get("evidence", [])}
    if not any(e.get("round") == 2 for e in evidence.values()):
        errors.append("there is no evidence from the second research round")
    if not any(e.get("stance") == "challenges" for e in evidence.values()):
        errors.append("no evidence challenges the plan; search against it, and record it if you find nothing")
    year = datetime.date.today().year
    for e in evidence.values():
        if not e.get("url") and not e.get("document"):
            errors.append(f'evidence {e.get("id")} has no url or document')
        if isinstance(e.get("year"), int) and year - e["year"] > 10:
            warnings.append(f'evidence {e["id"]} is from {e["year"]}')

    # data
    lines = items(study)
    if not lines:
        errors.append("there is no data to calculate")
    ids = {p.get("id"): p for p in study.get("processes", [])}
    if len(ids) != len(study.get("processes", [])):
        errors.append("two processes have the same id")
    for owner, i in lines:
        where = f'{owner.get("name")}: {i.get("name")}' if owner is not i else str(i.get("name"))
        if not isinstance(i.get("amount"), (int, float)):
            errors.append(f"{where} has no amount")
            continue
        for key in ("range", "amount_range"):
            r = i.get(key)
            middle = i["amount"] if key == "amount_range" else factor_of(i)
            if r and (len(r) != 2 or middle is None or not r[0] <= middle <= r[1]):
                errors.append(f"{where}: {key} must be [low, high] around the value")
        try:
            if i.get("from"):
                if i["from"] not in ids:
                    raise StudyError(f'there is no process "{i["from"]}"')
                convert(1, i.get("unit"), ids[i["from"]]["makes"]["unit"])
                continue
            if factor_of(i) is None:
                warnings.append(f"{where} has no factor and is left out of the total")
                continue
            convert(1, i.get("unit"), i.get("per", i.get("unit")))
        except StudyError as problem:
            errors.append(f"{where}: {problem}")
        if i.get("similar") and len(i["similar"]) < 3:
            errors.append(f"{where}: similar needs at least three values")
        source = evidence.get(i.get("source"))
        if not source:
            errors.append(f"{where}: the factor has no source in the evidence list")
        elif not source.get("opened"):
            errors.append(f"{where}: source {source['id']} was not opened and read")
        if not i.get("range") and not i.get("similar"):
            warnings.append(f"{where} has no range, so it is treated as exact")
    if kind == "company":
        if study.get("scope2_method") not in ("location", "market"):
            errors.append('"scope2_method" must be "location" or "market"')
        methods = set()
        for _, i in lines:
            if i.get("scope") not in (1, 2, 3):
                errors.append(f'{i.get("name")}: scope must be 1, 2 or 3')
            if i.get("scope") == 2:
                methods.add(i.get("method"))
                if i.get("method") not in ("location", "market"):
                    errors.append(f'{i.get("name")}: scope 2 needs the method "location" or "market"')
        if len(methods) == 1:
            warnings.append("Scope 2 is reported by one method only")
    else:
        for p in study.get("processes", []):
            if not p.get("makes") or not p["makes"].get("amount"):
                errors.append(f'{p.get("name")} must make something')
            if not 0 < p.get("share", 1) <= 1:
                errors.append(f'{p.get("name")}: share must be above 0 and at most 1')
        if not study.get("products"):
            errors.append('"products" is empty')
        for p in study.get("products", []):
            if p.get("process") not in ids:
                errors.append(f'product {p.get("name")}: there is no process "{p.get("process")}"')
    for w in study.get("what_if", []):
        try:
            apply_changes(study, w)
        except (StudyError, KeyError, IndexError, TypeError) as problem:
            errors.append(f'what_if "{w.get("name")}": {problem}')
    goal = study.get("goal") or {}
    if goal.get("public") and len(study.get("products", [])) > 1 and not study.get("review"):
        warnings.append("a public comparison needs an independent review panel first (ISO 14044)")
    return errors, warnings


def apply_changes(study, what_if):
    changed = copy.deepcopy(study)
    for change in what_if.get("set", []):
        at = changed
        *steps, last = change["path"]
        for step in steps:
            at = at[locate(at, step)]
        key = locate(at, last, new=True)
        at[key] = change["to"]
    return changed


def locate(at, step, new=False):
    if isinstance(at, list):
        if isinstance(step, int) and -len(at) <= step < len(at):
            return step
        for n, entry in enumerate(at):
            if isinstance(entry, dict) and step in (entry.get("id"), entry.get("name")):
                return n
    elif isinstance(at, dict) and (new or step in at):
        return step
    raise StudyError(f'"{step}" was not found')


# ── calculation ─────────────────────────────────────────────────────────────
def solve(matrix, demand):
    """Gaussian elimination with pivoting; studies have tens of processes, not thousands."""
    n = len(demand)
    rows = [list(row) + [d] for row, d in zip(matrix, demand)]
    for c in range(n):
        pivot = max(range(c, n), key=lambda r: abs(rows[r][c]))
        if abs(rows[pivot][c]) < 1e-12:
            raise StudyError("the processes form a loop that uses as much as it makes")
        rows[c], rows[pivot] = rows[pivot], rows[c]
        for r in range(c + 1, n):
            f = rows[r][c] / rows[c][c]
            if f:
                for k in range(c, n + 1):
                    rows[r][k] -= f * rows[c][k]
    x = [0.0] * n
    for r in reversed(range(n)):
        x[r] = (rows[r][n] - sum(rows[r][k] * x[k] for k in range(r + 1, n))) / rows[r][r]
    return x


class Model:
    """A study as numbers. `lines` hold every bought-in input and direct emission."""

    def __init__(self, study):
        self.study = study
        self.company = study["kind"] == "company"
        self.lines, self.links = [], []
        if self.company:
            self.processes = []
            for a in study["activities"]:
                counted = a["scope"] != 2 or a["method"] == study["scope2_method"]
                self.lines.append(self.line(a, None, 1.0, counted))
            return
        self.processes = study["processes"]
        index = {p["id"]: n for n, p in enumerate(self.processes)}
        for n, p in enumerate(self.processes):
            for u in p.get("uses", []):
                share = p.get("share", 1)
                if u.get("from"):
                    j = index[u["from"]]
                    size = convert(1, u["unit"], self.processes[j]["makes"]["unit"]) * share
                    self.links.append((j, n, u, size))
                else:
                    self.lines.append(self.line(u, n, share, True))
        self.index = index

    @staticmethod
    def line(item, process, share, counted):
        factor = factor_of(item)
        size = convert(1, item["unit"], item.get("per", item["unit"])) * share if factor is not None else 0.0
        return {"item": item, "process": process, "factor": factor, "size": size, "counted": counted}

    def scales(self, product, amounts=None):
        """How often each process runs for one product."""
        n = len(self.processes)
        matrix = [[0.0] * n for _ in range(n)]
        for i, p in enumerate(self.processes):
            matrix[i][i] = p["makes"]["amount"]
        for k, (j, i, u, size) in enumerate(self.links):
            matrix[j][i] -= (amounts[k] if amounts else u["amount"]) * size
        demand = [0.0] * n
        demand[self.index[product["process"]]] = product.get("amount", 1)
        x = solve(matrix, demand)
        if min(x) < -1e-9:
            raise StudyError("a process would have to run backwards; check the links and amounts")
        return x

    def values(self, scale):
        return [(l["item"]["amount"] * l["size"] * l["factor"] * (scale[l["process"]] if scale else 1.0))
                if l["factor"] is not None and l["counted"] else 0.0 for l in self.lines]

    def products(self):
        return [{"name": self.study["title"]}] if self.company else self.study["products"]

    def totals(self):
        return [sum(self.values(None if self.company else self.scales(p))) for p in self.products()]

    def simulate(self, runs=RUNS, seed=1):
        """One list of totals per product. All products share the same draws, so they can be compared."""
        rng = random.Random(seed)
        products = self.products()
        fixed = None if self.company else [self.scales(p) for p in products]
        uncertain_links = any(u.get("amount_range") for _, _, u, _ in self.links)
        out = [[] for _ in products]
        for _ in range(runs):
            same = {}
            scales = fixed
            if uncertain_links:
                amounts = [spread(u["amount"], u.get("amount_range"), rng.gauss(0, 1)) for _, _, u, _ in self.links]
                scales = [self.scales(p, amounts) for p in products]
            ran = []
            for l in self.lines:
                item = l["item"]
                if l["factor"] is None or not l["counted"]:
                    ran.append(0.0)
                    continue
                # The same input gets the same draw everywhere, so its errors don't cancel out.
                key = (item["name"], item.get("per"), item.get("source"), l["factor"])
                if key not in same:
                    same[key] = (rng.choice(item["similar"]) if item.get("similar")
                                 else spread(l["factor"], item.get("range"), rng.gauss(0, 1)))
                amount = spread(item["amount"], item.get("amount_range"), rng.gauss(0, 1))
                ran.append(amount * l["size"] * same[key])
            for n in range(len(products)):
                out[n].append(sum(v * (scales[n][l["process"]] if scales else 1.0) for v, l in zip(ran, self.lines)))
        return out


def spread(middle, limits, z):
    """A draw around `middle` that stays inside `limits` 9 times out of 10."""
    if not limits:
        return middle
    limit = limits[0] if z < 0 else limits[1]
    if min(middle, *limits) > 0:
        return middle * (limit / middle) ** (abs(z) / Z90)
    return middle + (limit - middle) * abs(z) / Z90


def quantile(values, q):
    values = sorted(values)
    at = q * (len(values) - 1)
    low = int(at)
    return values[low] + (values[min(low + 1, len(values) - 1)] - values[low]) * (at - low)


def benchmark(share):
    percent = share * 100
    for (a, x), (b, y) in zip(BENCHMARK, BENCHMARK[1:]):
        if a <= percent <= b:
            return x + (y - x) * (percent - a) / (b - a)
    return None


def calculate(study):
    model = Model(study)
    products = model.products()
    draws = model.simulate()
    scale = None if model.company else model.scales(products[0])
    values = model.values(scale)
    total = sum(values)
    burdens = sum(v for v in values if v > 0)
    base = abs(total) or burdens or 1.0

    lines, gaps, groups, others, scopes = [], {}, {}, {}, {}
    reported = {name for l in model.lines for name in l["item"].get("also", {})}
    for l, value in zip(model.lines, values):
        item = l["item"]
        owner = item if model.company else model.processes[l["process"]]
        times = scale[l["process"]] if scale else 1.0
        if not times:
            continue  # belongs to a compared product only
        amount = item["amount"] * times * (owner.get("share", 1) if scale else 1)
        lines.append({"option": products[0]["name"], "where": owner["name"], "stage": f"Scope {item['scope']}" if model.company else owner.get("stage", ""),
                      "name": item["name"], "category": item.get("category", ""), "amount": amount, "unit": item["unit"],
                      "factor": l["factor"], "per": item.get("per", item["unit"]), "value": value, "counted": l["counted"],
                      "source": item.get("source"), "primary": bool(item.get("primary")), "similar": len(item.get("similar", []))})
        if model.company and l["factor"] is not None:
            key = f"Scope {item['scope']}" + (f", {item['method']}-based" if item["scope"] == 2 else "")
            scopes[key] = scopes.get(key, 0.0) + item["amount"] * l["size"] * l["factor"]
        if l["counted"]:
            for by, name in (("stage", lines[-1]["stage"]), ("process", owner["name"])):
                groups.setdefault(by, {}).setdefault(name, 0.0)
                groups[by][name] += value
            for name in reported:
                entry = others.setdefault(name, {"value": 0.0, "missing": 0})
                if name in item.get("also", {}) and l["factor"] is not None:
                    entry["value"] += item["amount"] * times * l["size"] * item["also"][name]
                else:
                    entry["missing"] += 1
        if not l["counted"]:
            continue
        if l["factor"] is None:
            gaps.setdefault(item["name"], {"name": item["name"], "low": None, "high": None, "effect": None, "advice": "acquire"})
        elif item.get("similar") or (item.get("range") and not item.get("primary")):
            low, high = ((quantile(item["similar"], 0.05), quantile(item["similar"], 0.95)) if item.get("similar") else item["range"])
            size = item["amount"] * l["size"] * times
            g = gaps.setdefault(item["name"], {"name": item["name"], "low": 0.0, "high": 0.0})
            if g["low"] is not None:
                g["low"] += min(low * size, high * size)
                g["high"] += max(low * size, high * size)
                g["effect"] = (g["high"] - g["low"]) / 2 / base
                g["advice"] = "acquire" if g["effect"] > MATERIAL else "fill"
    for values_by_name in (*groups.values(), scopes):
        for name, v in values_by_name.items():
            values_by_name[name] = 0.0 if abs(v) < 1e-9 * (burdens or 1) else v  # rounding leftovers
    share = sum(v for v, l in zip(values, model.lines) if v > 0 and l["item"].get("primary")) / burdens if burdens else None

    compared = [{"name": p["name"], "total": t, "p5": quantile(d, 0.05), "p50": quantile(d, 0.5), "p95": quantile(d, 0.95),
                 "first_is_lower": None if d is draws[0] else sum(a < b for a, b in zip(draws[0], d)) / len(d)}
                for p, t, d in zip(products, model.totals(), draws)]
    for p in products[1:]:
        scale = model.scales(p)
        for l, value in zip(model.lines, model.values(scale)):
            item, owner, times = l["item"], model.processes[l["process"]], scale[l["process"]]
            if times:
                lines.append({"option": p["name"], "where": owner["name"], "stage": owner.get("stage", ""), "name": item["name"], "category": "",
                              "amount": item["amount"] * times * owner.get("share", 1), "unit": item["unit"], "factor": l["factor"],
                              "per": item.get("per", item["unit"]), "value": value, "counted": True, "source": item.get("source"),
                              "primary": bool(item.get("primary")), "similar": len(item.get("similar", []))})
    what_if = []
    order = sorted(range(len(products)), key=lambda n: compared[n]["total"])
    for w in study.get("what_if", []):
        totals = Model(apply_changes(study, w)).totals()
        what_if.append({"name": w["name"], "decision": w.get("decision"), "totals": totals,
                        "change": (totals[0] - total) / base,
                        "new_order": sorted(range(len(totals)), key=lambda n: totals[n]) != order})
    return {
        "fingerprint": fingerprint(study), "total": total, "p5": compared[0]["p5"], "p50": compared[0]["p50"], "p95": compared[0]["p95"],
        "credits": sum(v for v in values if v < 0), "burdens": burdens, "runs": RUNS,
        "stages": groups.get("stage", {}), "processes": groups.get("process", {}), "scopes": scopes, "lines": lines,
        "others": others, "primary_share": share, "benchmark_error": None if share is None else benchmark(share),
        "gaps": sorted(gaps.values(), key=lambda g: (g["effect"] is not None, -(g["effect"] or 0))),
        "products": compared, "what_if": sorted(what_if, key=lambda w: -abs(w["change"])),
    }


# ── commands ────────────────────────────────────────────────────────────────
def read(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as problem:
        raise StudyError(f"{path} is not valid JSON: {problem}")


def write(path, data):
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def results_path(study_path):
    path = Path(study_path)
    return path.with_name(path.stem + ".results.json")


def cmd_check(args):
    errors, warnings = check(read(args.study))
    for text in errors:
        print("FIX  ", text)
    for text in warnings:
        print("NOTE ", text)
    print(f"{len(errors)} to fix, {len(warnings)} to note.")
    return 1 if errors else 0


def cmd_approve(args):
    study = read(args.study)
    errors, _ = check(study)
    if errors:
        raise StudyError("fix these first:\n  " + "\n  ".join(errors))
    approvals = study.setdefault("approvals", [])
    now = fingerprint(study)
    if approvals and approvals[-1]["fingerprint"] == now:
        print("This plan is already approved.")
        return 0
    seen = any("result" in a for a in approvals)
    if seen and not args.why:
        raise StudyError("the plan changed after a result was seen; give the reason with --why")
    approvals.append({"by": args.by, "at": datetime.datetime.now().isoformat(timespec="minutes"), "fingerprint": now,
                      "why": args.why, "after_result": seen})
    write(args.study, study)
    print(f"Approved by {args.by}.")
    return 0


def approved(study):
    approvals = study.get("approvals") or []
    if not approvals or approvals[-1]["fingerprint"] != fingerprint(study):
        raise StudyError("this plan is not approved. Show it to the person, wait for a clear yes, then run approve")
    return approvals[-1]


def cmd_calc(args):
    study = read(args.study)
    approval = approved(study)
    errors, _ = check(study)
    if errors:
        raise StudyError("fix these first:\n  " + "\n  ".join(errors))
    results = calculate(study)
    approval["result"] = results["total"]
    write(args.study, study)
    out = results_path(args.study)
    write(out, results)
    table = out.with_name(Path(args.study).stem + ".inventory.csv")
    with table.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["option", "where", "stage", "input", "amount", "unit", "factor (kg CO2e)", "per", "kg CO2e", "in total", "maker's data", "source"])
        for l in results["lines"]:
            # A leading apostrophe keeps spreadsheets from running text as a formula.
            text = ["'" + t if t[:1] in "=+-@" else t for t in (l["option"], l["where"], l["stage"], l["name"])]
            writer.writerow([*text, l["amount"], l["unit"], l["factor"], l["per"], l["value"], l["counted"], l["primary"], l["source"]])
    print(f"Total: {results['total']:.4g} kg CO2e (90 % range {results['p5']:.4g} to {results['p95']:.4g})")
    if study.get("guess"):
        print(f"Guess before the calculation: {study['guess']['value']:.4g} kg CO2e")
    for name, value in sorted(results["processes"].items(), key=lambda e: -abs(e[1]))[:5]:
        print(f"  {name}: {value:.4g}")
    for p in results["products"][1:]:
        print(f"Compared with {p['name']}: {p['total']:.4g}. {results['products'][0]['name']} is lower in {p['first_is_lower']:.0%} of runs.")
    for w in results["what_if"]:
        print(f"What if {w['name']}: {w['totals'][0]:.4g} ({w['change']:+.0%})" + (" and the order changes" if w["new_order"] else ""))
    for g in results["gaps"]:
        effect = "not in the total" if g["effect"] is None else f"could move the total by {g['effect']:.0%}"
        print(f"Gap {g['name']}: {effect}. {'Get real data.' if g['advice'] == 'acquire' else 'The estimate is enough.'}")
    print(f"Saved {out.name} and {table.name}")
    return 0


def cmd_templates(args):
    import report
    for name, t in report.templates().items():
        print(f"{name:12} {t['title']}. {t['use']}")
    print("Looks:", ", ".join(report.looks()))
    return 0


def cmd_report(args):
    import report
    study = read(args.study)
    approved(study)
    path = results_path(args.study)
    results = read(path) if path.exists() else None
    if not results or results["fingerprint"] != fingerprint(study):
        raise StudyError("run calc first")
    out = Path(args.out or Path(args.study).with_name(f"{Path(args.study).stem}-{args.template}.html"))
    out.write_text(report.build(study, results, args.template, args.look, Path(args.study).parent), encoding="utf-8")
    print(f"Saved {out}")
    if args.pdf:
        pdf = report.to_pdf(out)
        print(f"Saved {pdf}" if pdf else "No browser was found to make the PDF. Open the HTML file and print it to PDF.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    for name, run in (("check", cmd_check), ("approve", cmd_approve), ("calc", cmd_calc), ("report", cmd_report), ("templates", cmd_templates)):
        p = commands.add_parser(name)
        p.set_defaults(run=run)
        if name != "templates":
            p.add_argument("study")
        if name == "approve":
            p.add_argument("--by", required=True)
            p.add_argument("--why")
        if name == "report":
            p.add_argument("--template", required=True)
            p.add_argument("--look", default="clean")
            p.add_argument("--out")
            p.add_argument("--pdf", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        return args.run(args)
    except (StudyError, OSError) as problem:
        print(f"Stopped: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
