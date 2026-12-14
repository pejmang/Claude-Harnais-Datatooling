import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path

import value as v


def option(angle="proven", **fields):
    o = {
        "option": angle, "name": "Option " + angle,
        "annual_gains": [{"label": "Gain", "amount_eur": 400000, "source": "ESTIMATED"}],
        "costs": [{"label": "Build", "type": "build", "amount_eur": 60000, "source": "ESTIMATED"},
                  {"label": "Run", "type": "annual", "amount_eur": 24000, "source": "ESTIMATED"}],
        "lead_time_months": 6,
        "criteria": {"data": 4, "feasibility": 4, "adoption": 4, "compliance": 5, "innovation": 3},
        "blockers": [],
    }
    o.update(fields)
    return o


def write(run, folder, options):
    d = run / folder
    d.mkdir(parents=True, exist_ok=True)
    for o in options:
        (d / (o["option"] + ".json")).write_text(json.dumps(o), encoding="utf-8")


def silence():
    return contextlib.redirect_stdout(io.StringIO())


class Compute(unittest.TestCase):
    def test_figures(self):
        r = v.compute(option())
        # 30 months in service; weighted gains 240,000 per year
        self.assertEqual(r["gross_value_eur"], 1000000)
        self.assertEqual(r["adjusted_value_eur"], 600000)
        self.assertEqual(r["total_cost_eur"], 120000)
        self.assertEqual(r["adjusted_net_value_eur"], 480000)
        self.assertEqual(r["roi"], 4.0)
        self.assertAlmostEqual(r["payback_months"], 6 + 60000 / 18000, places=1)
        self.assertEqual(r["score"], 40 + 12 + 12 + 8 + 10 + 6)
        self.assertEqual(r["verdict"], "GO")

    def test_assumptions_give_conditions(self):
        o = option(annual_gains=[{"label": "G", "amount_eur": 400000, "source": "[assumption]"}])
        r = v.compute(o)
        self.assertEqual(r["assumption_share"], 1.0)
        self.assertEqual(r["verdict"], "CONDITIONAL")
        self.assertTrue(any("assumptions" in x for x in r["reasons"]))

    def test_drop(self):
        self.assertEqual(v.compute(option(blockers=["no right to use the data"]))["verdict"], "DROP")
        c = option()
        c["criteria"]["compliance"] = 1
        self.assertEqual(v.compute(c)["verdict"], "DROP")
        loss = option(annual_gains=[{"label": "G", "amount_eur": 10000, "source": "PROVIDED"}])
        r = v.compute(loss)
        self.assertEqual(r["verdict"], "DROP")
        self.assertIsNone(r["payback_months"])

    def test_measure_first(self):
        o = option(annual_gains=[{"label": "G", "amount_eur": 100000, "source": "ASSUMPTION"}])
        r = v.compute(o)
        self.assertEqual(r["verdict"], "MEASURE FIRST")
        self.assertEqual(r["adjusted_net_value_eur"], -45000)
        self.assertEqual(r["stated_net_value_eur"], 130000)
        self.assertEqual(r["annual_gains_threshold_eur"], 48000)
        self.assertIn("€48,000", r["reasons"][0])
        o["blockers"] = ["x"]
        self.assertEqual(v.compute(o)["verdict"], "DROP")

    def test_validation(self):
        self.assertEqual(v.validate(option(), "proven"), [])
        self.assertTrue(v.validate(option(), "frugal"))
        self.assertTrue(v.validate(option(lead_time_months=40), "proven"))
        self.assertTrue(v.validate(option(annual_gains=[]), "proven"))
        bad = option()
        bad["annual_gains"][0]["source"] = "CERTAIN"
        bad["criteria"]["data"] = True
        self.assertEqual(len(v.validate(bad, "proven")), 2)
        self.assertTrue(v.validate([], "proven"))

    def test_formatting(self):
        self.assertEqual(v.eur(-3500.4), "-€3,500")
        self.assertEqual(v.months_text(627.0), "never")
        self.assertEqual(v.months_text(None), "never")
        self.assertEqual(v.months_text(22.3), "22.3 months")


class Run(unittest.TestCase):
    def setUp(self):
        self.run = Path(tempfile.mkdtemp())
        self.options = [option(a) for a in v.ANGLES]

    def main(self, *args):
        with silence(), contextlib.redirect_stderr(io.StringIO()):
            return v.main(list(args) + [str(self.run)])

    def test_evaluate_then_review_then_gate(self):
        write(self.run, "02-options", self.options)
        self.assertEqual(self.main("evaluate"), 0)
        self.assertEqual(self.main("gate"), 4)  # no challenge yet

        corrected = copy.deepcopy(self.options)
        corrected[1]["annual_gains"][0]["source"] = "ASSUMPTION"
        corrected[2]["blockers"] = ["model not allowed"]
        write(self.run, "03-critique", corrected)
        with silence():
            self.assertEqual(v.main(["evaluate", str(self.run), "--reviewed"]), 0)
        e = json.loads((self.run / "evaluation.json").read_text(encoding="utf-8"))
        self.assertEqual([r["option"] for r in e["ranking"]], ["frugal", "proven", "innovative"])
        self.assertEqual(e["before_challenge"]["innovative"]["verdict"], "GO")
        self.assertIn("Before and after", (self.run / "evaluation.md").read_text(encoding="utf-8"))

        self.assertEqual(self.main("gate"), 4)  # no architecture
        (self.run / "04-solution.md").write_text("x", encoding="utf-8")
        self.assertEqual(self.main("gate"), 0)

    def test_missing_or_invalid_file(self):
        write(self.run, "02-options", self.options[:2])
        self.assertEqual(self.main("evaluate"), 2)
        self.assertFalse((self.run / "evaluation.json").exists())
        self.assertEqual(self.main("gate"), 2)

    def test_measure_first_closes_the_gate(self):
        weak = [{"label": "G", "amount_eur": 100000, "source": "ASSUMPTION"}]
        write(self.run, "02-options", [option(a, annual_gains=weak) for a in v.ANGLES])
        write(self.run, "03-critique", [option(a, annual_gains=weak) for a in v.ANGLES])
        with silence():
            self.assertEqual(v.main(["evaluate", str(self.run), "--reviewed"]), 5)
        (self.run / "04-solution.md").write_text("x", encoding="utf-8")
        self.assertEqual(self.main("gate"), 4)

    def test_words(self):
        self.assertEqual(self.main("words"), 0)
        (self.run / "01-framing.md").write_text(
            "word " * 540 + "| --- |\n## Answers [PROVIDED]\n" + "word " * 300, encoding="utf-8")
        self.assertEqual(self.main("words"), 0)
        (self.run / "04-solution.md").write_text("word " * 1000, encoding="utf-8")
        self.assertEqual(self.main("words"), 2)

    def test_all_dropped(self):
        write(self.run, "02-options", [option(a, blockers=["x"]) for a in v.ANGLES])
        self.assertEqual(self.main("evaluate"), 4)


class Status(unittest.TestCase):
    def step(self, run):
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            code = v.status(run)
        return code, s.getvalue()

    def test_resume_step_by_step(self):
        with tempfile.TemporaryDirectory() as d:
            run = Path(d)
            self.assertEqual(self.step(run)[0], 2)
            (run / "00-need.md").write_text("need", encoding="utf-8")
            self.assertIn("step: 1 ", self.step(run)[1])
            (run / "01-framing.md").write_text("framing", encoding="utf-8")
            write(run, "02-options", [option("frugal"), option("proven")])
            for a in ("frugal", "proven"):
                (run / "02-options" / (a + ".md")).write_text("text", encoding="utf-8")
            out = self.step(run)[1]
            self.assertIn("step: 2 ", out)
            self.assertIn("innovative", out)
            self.assertNotIn("frugal", out)
            write(run, "02-options", [option("innovative")])
            (run / "02-options" / "innovative.md").write_text("text", encoding="utf-8")
            self.assertIn("step: 3 ", self.step(run)[1])
            with silence():
                v.evaluate(run, False)
            self.assertIn("step: 4 ", self.step(run)[1])
            write(run, "03-critique", [option(a) for a in v.ANGLES])
            (run / "03-critique" / "critique.md").write_text("critique", encoding="utf-8")
            self.assertIn("--reviewed", self.step(run)[1])
            with silence():
                v.evaluate(run, True)
            self.assertIn("step: 5 ", self.step(run)[1])
            (run / "04-solution.md").write_text("solution", encoding="utf-8")
            self.assertIn("step: 6 ", self.step(run)[1])


def product_option(angle="proven", **fields):
    o = {
        "option": angle, "name": "Product " + angle,
        "capabilities": [{"label": "Concept graph", "kind": "table_stakes", "seen_in": ["Tool A", "Tool B"]},
                         {"label": "Use-case guided modelling", "kind": "differentiator", "seen_in": []}],
        "build_days": 40,
        "criteria": {"user_fit": 4, "differentiation": 4, "market_coverage": 4, "feasibility": 4, "compliance": 5},
        "blockers": [],
    }
    o.update(fields)
    return o


class Product(unittest.TestCase):
    def setUp(self):
        self.run = Path(tempfile.mkdtemp())
        (self.run / "mode").write_text("product\n", encoding="utf-8")

    def test_score_and_verdicts(self):
        r = v.compute_product(product_option())
        self.assertEqual(r["score"], 24 + 20 + 12 + 16 + 10)
        self.assertEqual(r["verdict"], "GO")
        thin = product_option(capabilities=[{"label": "List", "kind": "table_stakes", "seen_in": ["Tool A"]}])
        thin["criteria"].update(differentiation=1, market_coverage=2)
        r = v.compute_product(thin)
        self.assertEqual(r["verdict"], "CONDITIONAL")
        self.assertTrue(any("no differentiator" in x for x in r["reasons"]))
        dead = product_option()
        dead["criteria"]["user_fit"] = 1
        self.assertEqual(v.compute_product(dead)["verdict"], "DROP")
        self.assertEqual(v.compute_product(product_option(blockers=["x"]))["verdict"], "DROP")

    def test_validation(self):
        self.assertEqual(v.validate_product(product_option(), "proven"), [])
        self.assertTrue(v.validate_product(option(), "proven"))  # a use-case option is not a product option
        bad = product_option(build_days=-1)
        bad["capabilities"][0]["kind"] = "nice"
        self.assertEqual(len(v.validate_product(bad, "proven")), 2)

    def test_run_ranks_on_product_criteria_and_gate_needs_ux(self):
        frugal = product_option("frugal", capabilities=[{"label": "List", "kind": "table_stakes", "seen_in": ["A"]}])
        frugal["criteria"].update(differentiation=1, market_coverage=2)
        options = [frugal, product_option("proven"), product_option("innovative")]
        write(self.run, "02-options", options)
        write(self.run, "03-critique", options)
        with silence():
            self.assertEqual(v.main(["evaluate", str(self.run), "--reviewed"]), 0)
        e = json.loads((self.run / "evaluation.json").read_text(encoding="utf-8"))
        self.assertEqual(e["mode"], "product")
        self.assertEqual(e["ranking"][-1]["option"], "frugal")
        self.assertIn("product mode", (self.run / "evaluation.md").read_text(encoding="utf-8"))
        (self.run / "04-solution.md").write_text("x", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()), silence():
            self.assertEqual(v.main(["gate", str(self.run)]), 4)
            (self.run / "04b-ux.md").write_text("x", encoding="utf-8")
            self.assertEqual(v.main(["gate", str(self.run)]), 0)

    def test_status_has_market_and_ux_steps(self):
        s = io.StringIO()
        (self.run / "00-need.md").write_text("need", encoding="utf-8")
        (self.run / "01-framing.md").write_text("framing", encoding="utf-8")
        with contextlib.redirect_stdout(s):
            v.status(self.run)
        self.assertIn("step: 1b ", s.getvalue())


if __name__ == "__main__":
    unittest.main()
