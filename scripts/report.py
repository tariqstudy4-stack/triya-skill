"""Builds a branded, self-contained HTML report from a study and its results."""
import base64
import json
import re
import shutil
import subprocess
import tempfile
from html import escape
from pathlib import Path

from triya import StudyError

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
LOGO_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml", ".webp": "image/webp"}
MODULES = ["A1", "A2", "A3", "A4", "A5", "B1", "B2", "B3", "B4", "B5", "B6", "B7", "C1", "C2", "C3", "C4", "D"]


def templates():
    return json.loads((TEMPLATES / "reports.json").read_text(encoding="utf-8"))


def looks():
    return sorted(p.stem for p in (TEMPLATES / "looks").glob("*.css"))


# ── small pieces ────────────────────────────────────────────────────────────
def e(value):
    return escape(str(value if value is not None else ""))


def num(x):
    if x is None:
        return "–"
    if x == 0:
        return "0"
    if abs(x) >= 100:
        digits = len(str(int(abs(x))))
        return f"{round(x, 3 - digits):,.0f}"
    return f"{x:.3g}" if abs(x) >= 0.001 else f"{x:.1e}"


def co2(x):
    if x is None:
        return "–"
    return f"{num(x / 1000)} t CO₂e" if abs(x) >= 10000 else f"{num(x)} kg CO₂e" if abs(x) >= 0.1 or x == 0 else f"{num(x * 1000)} g CO₂e"


def percent(x):
    return "–" if x is None else "under 1%" if 0 < abs(x) < 0.01 else "over 99%" if 0.99 < x <= 1 else f"{x:.0%}"


def table(head, rows, numbers=()):
    cell = lambda tag, n, text: f"<{tag}{' class=n' if n in numbers else ''}>{text}</{tag}>"  # noqa: E731
    return (f"<table{' class=small' if len(rows) < 7 else ''}><thead><tr>" + "".join(cell("th", n, e(h)) for n, h in enumerate(head)) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(cell("td", n, c) for n, c in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table>")


def bars(values, total):
    """Horizontal bars, largest first. Credits are hatched and named, not only coloured."""
    rows = sorted(values.items(), key=lambda v: -abs(v[1]))
    top = max((abs(v) for _, v in rows), default=0) or 1
    return "<div class=bars>" + "".join(
        f"<div class=name>{e(name or 'Not named')}{' (credit)' if v < 0 else ''}</div>"
        f"<div class=track><div class='bar{' credit' if v < 0 else ''}' style='width:{abs(v) / top * 100:.1f}%'></div></div>"
        f"<div class=val>{co2(v)}</div><div class=val>{percent(v / total) if total else ''}</div>" for name, v in rows) + "</div>"


def link(url):
    if not re.match(r"https?://", str(url or "")):
        return ""
    shown = re.sub(r"^https?://(www\.)?", "", url)
    return f"<a href='{e(url)}'>{e(shown)}</a>"


# ── sections: each returns (heading, html) or None ──────────────────────────
def summary(s, r):
    unit = "in " + e(s.get("year", "the year")) if s["kind"] == "company" else "per " + e(s["functional_unit"])
    top = sorted(r["processes"].items(), key=lambda v: -v[1])[:3]
    parts = [f"<p class=hero>{co2(r['total'])}</p><p class=lead>{unit}</p>",
             f"<p>The true value is likely between <b>{co2(r['p5'])}</b> and <b>{co2(r['p95'])}</b> (90% of {r['runs']:,} simulations, "
             "from the stated data ranges).</p>"]
    if top and r["burdens"]:
        parts.append("<p>What drives it: " + ", ".join(f"<b>{e(n)}</b> ({percent(v / r['burdens'])})" for n, v in top if v > 0) + ".</p>")
    if r["credits"] < 0:
        parts.append(f"<p>Credits of {co2(r['credits'])} are included. Without them the total is {co2(r['burdens'])}.</p>")
    missing = [g["name"] for g in r["gaps"] if g["effect"] is None]
    if missing:
        parts.append(f"<p class=warn>Not in the total, because no data was found: {e(', '.join(missing))}.</p>")
    if s.get("guess"):
        parts.append(f"<p>Guess before the calculation: {co2(s['guess']['value'])}.</p>")
    return "Result", "".join(parts)


def goal(s, r):
    g = s["goal"]
    rows = [("Reason", g.get("reason")), ("Readers", g.get("audience")), ("Public", "Yes" if g.get("public") else "No"),
            ("Measured per", s.get("functional_unit")), ("Year", s.get("year")), ("Covers", s.get("boundary")),
            ("Warming values", s.get("warming_values", "Not stated")), ("Prepared by", s.get("prepared_by"))]
    return "Goal and scope", table(["", ""], [(f"<b>{e(a)}</b>", e(b)) for a, b in rows if b])


def decisions(s, r):
    tested = {w["decision"]: w for w in reversed(r["what_if"]) if w.get("decision")}
    out = []
    for d in s["decisions"]:
        note = []
        if d.get("against"):
            note.append(f"<b>Against it:</b> {e(d['against'])}")
        if d.get("flip") == "no":
            note.append("The person said they would choose differently if the result got worse, so this choice was tested.")
        if d["id"] in tested:
            w = tested[d["id"]]
            note.append(f"<b>Tested:</b> with “{e(w['name'])}” the total changes by {w['change']:+.0%}.")
        if d.get("decided_by") == "suggested":
            note.append("Common practice, suggested by the assistant and accepted.")
        out.append((f"{e(d.get('question') or d['id'].replace('_', ' ').capitalize())}", f"<b>{e(d['choice'])}</b><br>{e(d['why'])}", "<br>".join(note)))
    return "Choices made before the calculation", table(["Question", "Choice and reason", "Checks"], out)


def inventory(s, r):
    html, options = "", list(dict.fromkeys(l["option"] for l in r["lines"]))
    for option in options:
        rows = [(e(l["where"]), e(l["name"]), num(l["amount"]), e(l["unit"]), "missing" if l["factor"] is None else f"{num(l['factor'])} / {e(l['per'])}",
                 "–" if l["factor"] is None else co2(l["value"]), e(l["source"])) for l in r["lines"] if l["option"] == option]
        html += (f"<h3>{e(option)}</h3>" if len(options) > 1 else "") + table(
            ["Process", "Input", "Amount", "Unit", "Factor, kg CO₂e", "Impact", "Source"], rows, (2, 4, 5))
    return "Data", html


def stages(s, r):
    html = bars(r["processes"], r["burdens"])
    named = {k: v for k, v in r["stages"].items() if k}
    if len(named) > 1:
        html += "<h3>By stage</h3>" + bars(named, r["burdens"])
    return "Where it comes from", html + "<p class=note>Shares are of the emissions before credits.</p>"


def modules(s, r):
    found, unclear = {}, []
    for name, v in r["stages"].items():
        m = re.match(r"([A-D]\d?)\b", name)
        if m and m[1] in MODULES:
            found[m[1]] = found.get(m[1], 0) + v
        else:
            unclear.append(name or "no stage")
    html = table(["Module", "Climate impact"], [(m, co2(found[m]) if m in found else "Not declared") for m in MODULES], (1,))
    if "D" in found:
        html += "<p class=note>Module D lies outside the product's life cycle. EN 15804 reports it apart; don't add it to the other modules.</p>"
    absent = [m for m in ("A1", "A2", "A3", "C1", "C2", "C3", "C4", "D") if m not in found]
    if absent:
        html += f"<p class=warn>EN 15804+A2 usually needs these modules too: {', '.join(absent)}.</p>"
    if unclear:
        html += f"<p class=warn>Not matched to a module: {e(', '.join(unclear))}. Start each stage name with its module, such as “A3 Manufacturing”.</p>"
    return "Results by module", html


def others(s, r):
    if not r["others"]:
        return "Other impacts", ("<p class=warn>Only climate change was assessed. ISO 14044 expects a full set of relevant impacts, such as "
                                 "water, acidification and resource use. On its own this is a carbon footprint, not a full LCA.</p>")
    rows = [(e(k), num(v["value"]), f"Incomplete. Inputs without a value: {v['missing']}" if v["missing"] else "All inputs") for k, v in r["others"].items()]
    return "Other impacts", table(["Impact", "Total", "Covers"], rows, (1,))


def uncertainty(s, r):
    low, mid, high = r["p5"], r["p50"], r["p95"]
    span = (high - low) or 1
    pos = lambda x: 10 + (x - low) / span * 80  # noqa: E731
    text = f"<div class=range role=img aria-label='90% range from {co2(low)} to {co2(high)}'><i style='left:10%;width:80%'></i><b style='left:{pos(mid):.1f}%'></b></div>"
    text += table(["Low (5%)", "Middle", "High (95%)"], [(co2(low), co2(mid), co2(high))], (0, 1, 2))
    exact = [l["name"] for l in r["lines"] if l["counted"] and l["factor"] is not None and not has_range(s, l["name"])]
    if exact:
        text += f"<p class=note>No range was given for {e(', '.join(dict.fromkeys(exact)))}, so the real range is wider.</p>"
    return "How certain it is", text + "<p class=note>The range covers the data only. Choices of method are tested separately.</p>"


def has_range(s, name):
    from triya import items
    return any(i.get("range") or i.get("similar") for _, i in items(s) if i.get("name") == name)


def what_if(s, r):
    if not r["what_if"]:
        return "What if we had chosen differently", "<p class=warn>No other choices were tested.</p>"
    many = len(r["products"]) > 1
    rows = [(e(w["name"]), co2(w["totals"][0]), f"{w['change']:+.0%}") + (("<b>Yes</b>" if w["new_order"] else "No",) if many else ()) for w in r["what_if"]]
    return "What if we had chosen differently", table(["Change", "Total", "Difference"] + (["Changes the order?"] if many else []), rows, (1, 2))


def verdict(r):
    """What the comparison supports, in one sentence."""
    first, *rest = r["products"]
    flips = any(w["new_order"] for w in r["what_if"])
    out = []
    for p in rest:
        chance = p["first_is_lower"]
        lower, other, sure = (first, p, chance) if first["total"] <= p["total"] else (p, first, 1 - chance)
        if flips:
            out.append(f"{lower['name']} has the lower total, but another reasonable choice changes the order. Don't claim a winner.")
        elif sure < 0.95:
            out.append(f"{lower['name']} has the lower total, but only in {percent(sure)} of simulations. The difference is not certain enough to claim.")
        else:
            out.append(f"{lower['name']} has a lower footprint than {other['name']}, in {percent(sure)} of simulations and in every choice tested.")
    return out


def comparison(s, r):
    if len(r["products"]) < 2:
        return None
    rows = [(e(p["name"]), f"<b>{co2(p['total'])}</b>", f"{co2(p['p5'])} to {co2(p['p95'])}") for p in r["products"]]
    html = f"<p class=lead>Each option for: {e(s['functional_unit'])}</p>" + bars({p["name"]: p["total"] for p in r["products"]}, 0)
    html += table(["Option", "Total", "90% range"], rows, (1, 2)) + "".join(f"<p class=key>{e(v)}</p>" for v in verdict(r))
    if s["goal"].get("public") and not s.get("review"):
        html += "<p class=warn>Not ready for the public: ISO 14044 asks for an independent review panel first.</p>"
    return "Comparison", html


def trust(s, r):
    html = f"<p><b>{percent(r['primary_share'])}</b> of emissions rest on the makers' own data.</p>" if r["primary_share"] is not None else ""
    if r["benchmark_error"]:
        html += (f"<p class=note>Among EU industries, footprints at this share were typically {r['benchmark_error']:.0f}% off "
                 "(<a href='https://github.com/tariqstudy4-stack/scope3-data-dilemma'>source</a>). That is a guide, not a result for this study.</p>")
    if r["gaps"]:
        rows = [(e(g["name"]), "Not in the total" if g["effect"] is None else f"{co2(g['low'])} to {co2(g['high'])}",
                 "Unknown" if g["effect"] is None else f"±{percent(g['effect'])}",
                 "<b>Get real data</b>" if g["advice"] == "acquire" else "Estimate is enough") for g in r["gaps"]]
        html += table(["Input without maker's data", "Likely range", "Could move the total by", "What to do"], rows, (2,))
    return "How far to trust it", html or "<p>All data comes from the makers.</p>"


def next_steps(s, r):
    todo = [f"Get real data for {g['name']}." for g in r["gaps"] if g["advice"] == "acquire"][:3]
    top = max(r["processes"].items(), key=lambda v: v[1], default=None)
    if top and top[1] > 0:
        todo.append(f"Look for reductions in {top[0]} first. It causes {percent(top[1] / r['burdens'])} of the emissions.")
    return "What to do next", "<ol>" + "".join(f"<li>{e(t)}</li>" for t in todo) + "</ol>"


def scopes(s, r):
    counted = s["scope2_method"]
    rows = [(e(k), co2(v), "No" if "Scope 2" in k and counted not in k else "Yes") for k, v in sorted(r["scopes"].items())]
    html = table(["Scope", "Emissions", "In the total"], rows + [("<b>Total</b>", f"<b>{co2(r['total'])}</b>", "")], (1,))
    if sum("Scope 2" in k for k in r["scopes"]) == 1:
        html += "<p class=warn>The GHG Protocol asks for Scope 2 by both methods where contracts are available. Only one is reported here.</p>"
    return "Emissions by scope", html


def categories(s, r):
    groups = {}
    for l in r["lines"]:
        if l["counted"]:
            key = f"{l['stage']}: {l['category'] or l['name']}"
            groups[key] = groups.get(key, 0) + l["value"]
    return "Emissions by category", bars(groups, r["burdens"])


def left_out(s, r):
    rows = [(e(x["category"]), e(x["why"])) for x in s.get("left_out", [])]
    return "Left out, and why", table(["Category", "Reason"], rows) if rows else "<p class=warn>Nothing is listed as left out. Check that all 15 Scope 3 categories were screened.</p>"


def limits(s, r):
    points = ["Not independently verified." if not s.get("review") else
              f"Reviewed by {s['review'].get('by', 'not named')} on {s['review'].get('date', 'no date')}: {s['review'].get('scope', 'scope not stated')}.",
              "The result holds only for the unit, boundary, place and year stated here."]
    if s["kind"] == "product" and not r["others"]:
        points.append("Only climate change is covered. A lower footprint can come with higher impacts elsewhere.")
    old = [x["id"] for x in s["evidence"] if isinstance(x.get("year"), int) and int(str(s.get("date", "2026"))[:4]) - x["year"] > 10]
    if old:
        points.append(f"Some sources are over 10 years old: {', '.join(old)}.")
    points += s.get("limits", [])
    return "Limits", "<ul>" + "".join(f"<li>{e(p)}</li>" for p in points) + "</ul>"


def claims(s, r):
    what = s["title"] if s["kind"] == "company" else r["products"][0]["name"]
    per = f"in {s.get('year')}" if s["kind"] == "company" else f"per {s['functional_unit']}"
    checked = f"reviewed by {s['review'].get('by')}" if s.get("review") else "not independently verified"
    say = [f"“{what}: {co2(r['total'])} {per} (likely {co2(r['p5'])} to {co2(r['p95'])}). Covers: {s['boundary']}. Calculated by {s.get('prepared_by', 'us')}, {checked}.”"]
    dont = ["“Green”, “eco-friendly”, “sustainable” or similar words without specific proof.",
            "“Carbon neutral” or “climate neutral” based on offsets.",
            "“Certified” or “ISO compliant” on the basis of this report."]
    if len(r["products"]) > 1:
        ready = s.get("review") or not s["goal"].get("public")
        for v in verdict(r):
            (say if "every choice tested" in v and ready else dont).append(v if "every choice tested" in v and ready else "That one option is better. " + v)
    return "What you can say", ("<h3>Supported by this report</h3><ul>" + "".join(f"<li>{e(x)}</li>" for x in say) + "</ul><h3>Not supported</h3><ul>"
                                + "".join(f"<li>{e(x)}</li>" for x in dont) + "</ul><p class=note>Rules differ by country. Have consumer claims checked by a lawyer.</p>")


def changes(s, r):
    rows = [(e(a["at"].replace("T", " ")), e(a["by"]), e(a.get("why") or "First plan"), co2(a.get("result")), "Yes" if a.get("after_result") else "No") for a in s["approvals"]]
    late = sum(bool(a.get("after_result")) for a in s["approvals"])
    text = f"<p>The plan was changed {late} time{'s' if late != 1 else ''} after a result had been seen.</p>"
    return "Record of approvals", text + table(["When", "Approved by", "Reason", "Result", "After seeing a result"], rows, (3,))


def evidence(s, r):
    stance = {"challenges": "Against the plan", "supports": "For the plan", "data": "Data"}
    rows = [(e(x["id"]), f"<b>{e(x.get('title'))}</b><br>{e(x.get('publisher'))}{', ' + e(x['year']) if x.get('year') else ''}{', ' + e(x['region']) if x.get('region') else ''}<br>"
             + (link(x.get("url")) or e(x.get("document"))), e(x.get("finding")), stance.get(x.get("stance"), "")) for x in s["evidence"]]
    return "Sources", table(["No.", "Source", "What it says", "Role"], rows)


def epd_notice(s, r):
    return "Status", ("<p class=warn><b>This is a draft, not an environmental product declaration.</b> It becomes one only after an independent "
                      "verifier has checked it against the product category rules and a programme operator has published it.</p>")


SECTIONS = {f.__name__: f for f in (summary, goal, decisions, inventory, stages, modules, others, uncertainty, what_if, comparison, trust,
                                    scopes, categories, left_out, limits, claims, changes, evidence, epd_notice)}
SECTIONS["next"] = next_steps


# ── page ────────────────────────────────────────────────────────────────────
def ink_on(color):
    """Black or white, whichever reads better on the brand colour."""
    parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    light = sum(w * (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4) for w, c in zip((0.2126, 0.7152, 0.0722), parts))
    return light, ("#ffffff" if 1.05 / (light + 0.05) >= (light + 0.05) / 0.05 else "#111111")


def logo(brand, folder):
    if not brand.get("logo"):
        return ""
    path = (folder / brand["logo"]).resolve()
    kind = LOGO_TYPES.get(path.suffix.lower())
    if not kind or not path.is_file():
        raise StudyError(f"the logo {brand['logo']} is not a PNG, JPG, SVG or WebP file next to the study")
    return f"<img class=logo alt='{e(brand.get('name', 'Logo'))}' src='data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}'>"


def build(study, results, template, look="clean", folder=Path(".")):
    found = templates().get(template)
    if not found:
        raise StudyError(f"there is no template {template}; choose from {', '.join(templates())}")
    if found["kind"] not in ("any", study["kind"]):
        raise StudyError(f"the template {template} is for a {found['kind']} study")
    if template == "comparison" and len(results["products"]) < 2:
        raise StudyError("a comparison needs at least two products")
    if look not in looks():
        raise StudyError(f"there is no look {look}; choose from {', '.join(looks())}")
    brand = study.get("brand") or {}
    color = brand.get("color") or "#1a6b6b"
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise StudyError("the brand colour must look like #1a6b6b")
    light, ink = ink_on(color)
    text = color if light < 0.18 else "#222222"  # pale brand colours are unreadable as text on white

    body, contents, n = [], [], 0
    for name in found["sections"]:
        section = SECTIONS[name](study, results)
        if section:
            n += 1
            contents.append(f"<li><a href='#s{n}'>{e(section[0])}</a></li>")
            body.append(f"<section id=s{n}><h2>{e(section[0])}</h2>{section[1]}</section>")
    css = (TEMPLATES / "base.css").read_text(encoding="utf-8") + (TEMPLATES / "looks" / f"{look}.css").read_text(encoding="utf-8")
    status = "Reviewed" if study.get("review") else "Not independently verified"
    example = "<p class=example>Example with made-up numbers</p>" if study.get("example") else ""
    company = brand.get("name") or study.get("company") or ""
    return (f"<!doctype html><html lang='{e(study.get('language', 'en'))}'><head><meta charset=utf-8>"
            f"<meta name=viewport content='width=device-width,initial-scale=1'><title>{e(study['title'])}: {e(found['title'])}</title>"
            f"<style>:root{{--brand:{color};--on-brand:{ink};--brand-text:{text}}}{css}</style></head><body>"
            f"<header>{logo(brand, folder) or f'<div class=wordmark>{e(company)}</div>'}<div><p class=kind>{e(found['title'])}</p><h1>{e(study['title'])}</h1>"
            f"<p class=meta>{e(company)}<br>{e(study.get('date'))}<br>{status}</p>{example}</div></header>"
            f"<main><nav aria-label=Contents><h2>Contents</h2><ol>{''.join(contents)}</ol></nav>{''.join(body)}</main>"
            f"<footer>{e(company)} · {e(study['title'])} · {status}. Made with "
            "<a href='https://github.com/tariqstudy4-stack/triya-skill'>triya-skill</a>.</footer></body></html>")


def to_pdf(html):
    """Prints with an installed Chrome, Edge or Chromium. Returns None if there is none."""
    names = ["google-chrome", "chromium", "chromium-browser", "chrome", "msedge", "microsoft-edge"]
    paths = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             r"C:\Program Files\Microsoft\Edge\Application\msedge.exe", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    browser = next(filter(None, map(shutil.which, names)), None) or next((p for p in paths if Path(p).exists()), None)
    if not browser:
        return None
    pdf = Path(html).resolve().with_suffix(".pdf")
    before = pdf.stat().st_mtime_ns if pdf.exists() else None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        try:
            subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}",
                            f"--print-to-pdf={pdf}", Path(html).resolve().as_uri()], capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            return None
    return pdf if pdf.exists() and pdf.stat().st_mtime_ns != before else None
