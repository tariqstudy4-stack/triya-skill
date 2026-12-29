"""python -m unittest discover tests"""
import contextlib
import copy
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import report  # noqa: E402
import triya  # noqa: E402


def example(name="bottle"):
    return json.loads((ROOT / "examples" / f"{name}.json").read_text(encoding="utf-8"))


class Calculation(unittest.TestCase):
    def test_totals_match_a_hand_calculation(self):
        r = triya.calculate(example())
        # 20 bottles x (0.12 x 9 + 0.9 x 0.3) + 1,000 washes x 0.012 x 0.3 + 24 x 0.25 - 1.6 x 6
        self.assertAlmostEqual(r["total"], 27.0)
        self.assertAlmostEqual(r["credits"], -9.6)
        self.assertAlmostEqual(r["products"][1]["total"], 1000 * (0.014 * 2.7 + 0.02 * 0.3 + 0.014 * 0.9))
        self.assertAlmostEqual(r["others"]["Acidification (mol H+ eq)"]["value"], 20 * (0.12 * 0.05 + 0.9 * 0.001) + 12 * 0.001 + 24 * 0.0009 - 1.6 * 0.03)
        self.assertAlmostEqual(r["primary_share"], 3.6 / 36.6)
        self.assertNotIn("PET bottle", r["processes"])
        self.assertEqual(r["stages"]["B2 Use"], 0)

    def test_company_scopes(self):
        r = triya.calculate(example("company"))
        self.assertAlmostEqual(r["scopes"]["Scope 1"], 420000 * 0.18 + 31000 * 2.6)
        self.assertAlmostEqual(r["scopes"]["Scope 2, market-based"], 30500)
        self.assertAlmostEqual(r["total"], sum(v for k, v in r["scopes"].items() if "market" not in k))
        self.assertAlmostEqual(r["what_if"][0]["totals"][0], r["total"] - 183000 + 30500)

    def test_loops_and_shares(self):
        use = lambda **k: {"unit": "kg", "per": "kg", **k}  # noqa: E731
        s = {"kind": "product", "title": "", "processes": [
            {"id": "a", "name": "a", "share": 0.5, "makes": {"amount": 1, "unit": "kg"}, "uses": [use(name="b", amount=500, **{"from": "b", "unit": "g"}), use(name="x", amount=2, factor=1)]},
            {"id": "b", "name": "b", "makes": {"amount": 1, "unit": "kg"}, "uses": [use(name="a", amount=0.4, **{"from": "a"}), use(name="y", amount=1, factor=3)]}],
            "products": [{"name": "p", "process": "a", "amount": 1}]}
        # a = 1 + 0.4 b and b = 0.25 a, so a = 1 / 0.9
        self.assertAlmostEqual(triya.calculate(s)["total"], (1 * 1 + 0.25 * 3) / 0.9)
        s["processes"][1]["uses"][0]["amount"] = 4
        with self.assertRaises(triya.StudyError):
            triya.calculate(s)

    def test_ranges_hold_nine_in_ten_draws(self):
        import random
        rng = random.Random(0)
        for middle, limits in ((9, [6, 14]), (-2, [-5, -1]), (0.5, [-1, 3])):
            draws = [triya.spread(middle, limits, rng.gauss(0, 1)) for _ in range(20000)]
            self.assertAlmostEqual(sum(limits[0] <= d <= limits[1] for d in draws) / 20000, 0.9, delta=0.01)
            self.assertAlmostEqual(triya.quantile(draws, 0.5), middle, delta=abs(middle) * 0.05 + 0.02)

    def test_similar_products_are_resampled(self):
        s = example("company")
        s["activities"] = [a for a in s["activities"] if a["name"] == "Steel sheet"]
        draws = triya.Model(s).simulate(500)[0]
        self.assertEqual({round(d / 180000, 6) for d in draws}, {1.7, 2.1, 2.3, 2.9})

    def test_same_input_in_two_products_does_not_blur_the_comparison(self):
        s = example()
        s["products"][1] = {**s["products"][0], "name": "copy", "amount": 1.01}
        self.assertGreater(triya.calculate(s)["products"][1]["first_is_lower"], 0.99)

    def test_units(self):
        self.assertAlmostEqual(triya.convert(3.6, "MJ", "kWh"), 1)
        for bad in (("kg", "kWh"), ("unit", "kg")):
            with self.assertRaises(triya.StudyError):
                triya.convert(1, *bad)


class Checks(unittest.TestCase):
    def errors(self, change, name="bottle"):
        s = example(name)
        change(s)
        return " | ".join(triya.check(s)[0])

    def test_examples_are_complete(self):
        for name in ("bottle", "company"):
            self.assertEqual(triya.check(example(name))[0], [])

    def test_what_stops_a_study(self):
        aluminium = lambda s: s["processes"][0]["uses"][0]  # noqa: E731
        cases = [
            (lambda s: s["decisions"].pop(1), "boundary"),
            (lambda s: s["decisions"][-1].update(choice=""), "same_function"),
            (lambda s: s.update(what_if=s["what_if"][2:]), "needs a what_if"),
            (lambda s: s.update(evidence=[e for e in s["evidence"] if e["round"] == 1]), "second research round"),
            (lambda s: [e.update(stance="supports") for e in s["evidence"]], "no evidence challenges"),
            (lambda s: s["evidence"][0].update(opened=False), "not opened"),
            (lambda s: aluminium(s).update(source="E99"), "no source"),
            (lambda s: aluminium(s).update(per="kWh"), "can't convert"),
            (lambda s: aluminium(s).update(similar=[1, 2]), "at least three"),
            (lambda s: s["processes"][0]["uses"][1].update(range=[1, 2]), "around the value"),
            (lambda s: s["what_if"][0]["set"][0].update(path=["processes", "nope", "x"]), "was not found"),
            (lambda s: s["products"][0].update(process="nope"), "no process"),
        ]
        for change, expected in cases:
            self.assertIn(expected, self.errors(change))


class Flow(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        shutil.copy(ROOT / "examples" / "logo.svg", self.folder)
        self.path = self.folder / "s.json"
        self.save(example())

    def save(self, study):
        triya.write(self.path, study)

    def run_it(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = triya.main([args[0], str(self.path), *args[1:]])
        return code, out.getvalue()

    def test_nothing_is_calculated_without_approval(self):
        code, text = self.run_it("calc")
        self.assertEqual(code, 2)
        self.assertIn("not approved", text)
        self.assertNotRegex(text, r"\d kg")
        self.assertFalse((self.folder / "s.results.json").exists())

    def test_late_changes_need_a_reason_and_are_listed(self):
        self.assertEqual(self.run_it("approve", "--by", "Ann")[0], 0)
        self.assertEqual(self.run_it("calc")[0], 0)
        study = triya.read(self.path)
        study["processes"][0]["uses"][0]["factor"] = 7
        self.save(study)
        self.assertEqual(self.run_it("calc")[0], 2)
        self.assertEqual(self.run_it("report", "--template", "lca")[0], 2)
        self.assertIn("--why", self.run_it("approve", "--by", "Ann")[1])
        self.assertEqual(self.run_it("approve", "--by", "Ann", "--why", "New supplier data")[0], 0)
        self.assertIn("run calc first", self.run_it("report", "--template", "lca")[1])
        self.assertEqual(self.run_it("calc")[0], 0)
        self.assertEqual(self.run_it("report", "--template", "lca")[0], 0)
        page = (self.folder / "s-lca.html").read_text(encoding="utf-8")
        self.assertIn("changed 1 time after", page)
        self.assertIn("New supplier data", page)

    def test_branding_can_change_without_a_new_approval(self):
        self.run_it("approve", "--by", "Ann")
        self.run_it("calc")
        study = triya.read(self.path)
        study["brand"]["color"] = "#aa3300"
        self.save(study)
        self.assertEqual(self.run_it("report", "--template", "summary", "--look", "bold")[0], 0)


class Reports(unittest.TestCase):
    def build(self, study, template, look="clean"):
        study = copy.deepcopy(study)
        study["approvals"] = [{"by": "Ann", "at": "2026-12-29T10:00", "result": 1}]
        return report.build(study, triya.calculate(study), template, look, ROOT / "examples")

    def test_every_template_in_every_look(self):
        for name, t in report.templates().items():
            study = example("company" if t["kind"] == "company" else "bottle")
            for look in report.looks():
                page = self.build(study, name, look)
                self.assertIn("Not independently verified", page)
                self.assertNotRegex(re.sub(r"base64,\S+", "", page), r"\bNone\b|\bnan\b")
        self.assertIn("Our emissions", self.build(example("company"), "summary"))
        with self.assertRaises(triya.StudyError):
            self.build(example("company"), "lca")

    def test_text_is_escaped(self):
        s = example()
        s["title"] = "<script>alert(1)</script>"
        s["evidence"][0]["url"] = "javascript:alert(1)"
        page = self.build(s, "lca")
        self.assertNotIn("<script", page)
        self.assertNotIn("href='javascript", page)

    def test_no_winner_when_a_choice_reverses_the_order(self):
        s = example()
        self.assertIn("Don&#x27;t claim a winner", self.build(s, "comparison"))
        s["what_if"] = [w for w in s["what_if"] if "8 times" not in w["name"]]
        self.assertIn("in every choice tested", self.build(s, "comparison"))
        s["goal"]["public"] = True
        self.assertIn("independent review panel first", self.build(s, "comparison"))

    def test_climate_only_is_not_called_a_full_lca(self):
        s = example()
        for _, i in triya.items(s):
            i.pop("also", None)
        self.assertIn("not a full LCA", self.build(s, "lca"))

    def test_text_is_readable_on_any_brand_colour(self):
        for color, ink in (("#ffffff", "#111111"), ("#ffe600", "#111111"), ("#000000", "#ffffff"), ("#0b5c7a", "#ffffff")):
            self.assertEqual(report.ink_on(color)[1], ink)


if __name__ == "__main__":
    unittest.main()
