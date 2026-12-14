import contextlib
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import dashboard as d
import value


def option(angle, source="PROVIDED", gain=400000):
    return {"option": angle, "name": "Option " + angle,
            "annual_gains": [{"label": "gain", "amount_eur": gain, "source": source}],
            "costs": [{"label": "build", "type": "build", "amount_eur": 50000, "source": "ESTIMATED"},
                      {"label": "run", "type": "annual", "amount_eur": 20000, "source": "ESTIMATED"}],
            "lead_time_months": 3,
            "criteria": {"data": 4, "feasibility": 4, "adoption": 4, "compliance": 4, "innovation": 4},
            "blockers": []}


class Run:
    """A run folder filled step by step, as the harness does."""

    def __init__(self):
        self.folder = Path(tempfile.mkdtemp())
        self.run = self.folder / "2026-12-14-test"
        self.run.mkdir()

    def write(self, rel, text):
        p = self.run / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text if isinstance(text, str) else json.dumps(text), encoding="utf-8")

    def need(self):
        self.write("00-need.md", "Reduce stock-outs")

    def framing(self, text="## 1. Problem\nStock-outs.\n\n## 8. Blocking questions\nNone.\n"):
        self.write("01-framing.md", text)

    def options(self, **kw):
        for a in value.ANGLES:
            self.write("02-options/%s.md" % a, "Option text")
            self.write("02-options/%s.json" % a, option(a, **kw))

    def critique(self, **kw):
        self.write("03-critique/critique.md", "Critique")
        for a in value.ANGLES:
            self.write("03-critique/%s.json" % a, option(a, **kw))

    def score(self, reviewed=False):
        with contextlib.redirect_stdout(io.StringIO()):
            return value.evaluate(self.run, reviewed)

    def state(self):
        r = d.describe(self.run)
        return r, {s["key"]: s["state"] for s in r["steps"]}


class TestSteps(unittest.TestCase):
    def setUp(self):
        self.r = Run()

    def test_follows_a_run_to_the_end(self):
        r = self.r
        r.need()
        run, s = r.state()
        self.assertEqual((run["current"], s["frame"], s["options"]), ("frame", "current", "pending"))
        r.framing()
        r.write("02-options/frugal.md", "text")
        run, s = r.state()
        self.assertEqual((run["current"], s["frame"]), ("options", "done"))
        self.assertEqual(run["steps"][1]["detail"], "1 of 6 files written")
        r.options()
        self.assertEqual(r.state()[0]["current"], "score")
        r.score()
        run, s = r.state()
        self.assertEqual((run["current"], s["score"], run["reviewed"]), ("challenge", "done", False))
        r.critique()
        self.assertEqual(r.state()[0]["steps"][3]["detail"], "challenge written, second scoring still to run")
        r.score(reviewed=True)
        run, s = r.state()
        self.assertEqual((run["current"], run["verdict"], s["challenge"]), ("architect", "GO", "done"))
        r.write("04-solution.md", "Architecture")
        run, s = r.state()
        self.assertEqual((run["current"], s["decision"], s["prototype"]), ("decision", "waiting", "pending"))
        self.assertEqual(run["blockers"], [])
        r.write("prototype/README.md", "How to run")
        run, s = r.state()
        self.assertEqual((run["current"], s["decision"], s["prototype"]), ("review", "done", "done"))
        r.write("05-review.md", "COMPLIANT\n\nTests: 4 passed.")
        run, s = r.state()
        self.assertTrue(run["finished"])
        self.assertEqual(set(s.values()), {"done"})

    def test_measure_first_stops_before_the_architect(self):
        r = self.r
        r.need(), r.framing(), r.options(), r.score()
        r.critique(source="ASSUMPTION", gain=100000)
        self.assertEqual(r.score(reviewed=True), 5)
        run, s = r.state()
        self.assertTrue(run["stopped"])
        self.assertEqual((s["architect"], s["decision"], s["review"]), ("blocked", "skipped", "skipped"))
        stop = [b for b in run["blockers"] if b["level"] == "stop"][0]
        self.assertIn("MEASURE FIRST", stop["text"])
        self.assertIn("confirm by measurement", stop["items"][0])
        self.assertEqual(run["before"]["frugal"]["verdict"], "GO")

    def test_continued_despite_the_verdict(self):
        r = self.r
        r.need(), r.framing(), r.options(), r.score()
        r.critique(source="ASSUMPTION", gain=100000), r.score(reviewed=True)
        r.write("04-solution.md", "Architecture")
        run, s = r.state()
        self.assertFalse(run["stopped"])
        self.assertEqual((s["architect"], s["decision"], run["current"]), ("done", "waiting", "decision"))
        self.assertIn("despite the verdict MEASURE FIRST", run["blockers"][0]["text"])

    def test_verdict_before_the_challenge_does_not_stop_the_run(self):
        r = self.r
        r.need(), r.framing(), r.options(source="ASSUMPTION", gain=100000), r.score()
        run, s = r.state()
        self.assertFalse(run["stopped"])
        self.assertEqual((run["current"], s["architect"]), ("challenge", "pending"))


def product_option(angle, fit=4):
    return {"option": angle, "name": "Product " + angle,
            "capabilities": [{"label": "Concept graph", "kind": "table_stakes", "seen_in": ["Tool A"]},
                             {"label": "Scaffold from a use case", "kind": "differentiator", "seen_in": []}],
            "build_days": 30,
            "criteria": {"user_fit": fit, "differentiation": 4, "market_coverage": 4, "feasibility": 4, "compliance": 4},
            "blockers": []}


class TestProductMode(unittest.TestCase):
    def setUp(self):
        self.r = Run()
        self.r.need()
        self.r.write("mode", "product")

    def options(self, folder, **kw):
        for a in value.ANGLES:
            self.r.write("%s/%s.md" % (folder, a), "Option text")
            self.r.write("%s/%s.json" % (folder, a), product_option(a, **kw))

    def test_adds_the_market_study_and_the_user_experience(self):
        self.r.framing()
        s = self.r.state()[0]
        self.assertEqual(s["mode"], "product")
        self.assertEqual([x["key"] for x in s["steps"]],
                         ["frame", "market", "options", "score", "challenge", "architect", "ux", "decision",
                          "prototype", "review"])
        self.assertEqual(s["current"], "market")
        self.r.write("01b-market.md", "Market study")
        self.options("02-options")
        self.r.score()
        self.r.write("03-critique/critique.md", "Critique")
        self.options("03-critique")
        self.r.score(reviewed=True)
        s = self.r.state()[0]
        self.assertEqual((s["verdict"], s["blockers"], s["current"]), ("GO", [], "architect"))
        self.assertEqual(s["ranking"][0]["criteria"]["user_fit"], 4)
        self.r.write("04-solution.md", "Solution")
        self.assertEqual(self.r.state()[0]["current"], "ux")
        self.r.write("04b-ux.md", "User experience")
        s = self.r.state()[0]
        self.assertEqual(s["current"], "decision")
        self.assertEqual({x["key"]: x["state"] for x in s["steps"]}["decision"], "waiting")

    def test_drop_stops_before_the_architect_and_the_user_experience(self):
        self.r.framing()
        self.r.write("01b-market.md", "Market study")
        self.options("02-options")
        self.r.score()
        self.r.write("03-critique/critique.md", "Critique")
        self.options("03-critique", fit=1)
        self.r.score(reviewed=True)
        s = self.r.state()[0]
        states = {x["key"]: x["state"] for x in s["steps"]}
        self.assertTrue(s["stopped"])
        self.assertEqual((states["architect"], states["ux"]), ("blocked", "skipped"))

    def test_use_case_run_has_no_product_step(self):
        r = Run()
        r.need()
        s = r.state()[0]
        self.assertEqual(s["mode"], "use_case")
        self.assertNotIn("market", [x["key"] for x in s["steps"]])
        self.assertNotIn("01b-market.md", [f["path"] for x in s["steps"] for f in x["files"]])


class TestBlockers(unittest.TestCase):
    def setUp(self):
        self.r = Run()
        self.r.need()

    def blockers(self):
        return {b["level"]: b for b in self.r.state()[0]["blockers"]}

    def test_open_questions_then_answered(self):
        text = "## 1. Problem\nx\n\n## 8. Blocking questions\n1. What is the margin rate?\n- How many stores?\n"
        self.r.framing(text)
        run, s = self.r.state()
        self.assertEqual(s["frame"], "blocked")
        self.assertEqual(run["current"], "frame")
        self.assertEqual(self.blockers()["waiting"]["items"], ["What is the margin rate?", "How many stores?"])
        self.r.framing(text + "\n## Answers [PROVIDED]\n32%, 180 stores\n")
        self.assertEqual(self.r.state()[0]["blockers"], [])

    def test_invalid_option(self):
        self.r.framing(), self.r.options()
        bad = option("proven")
        bad["criteria"]["data"] = 9
        self.r.write("02-options/proven.json", bad)
        self.r.write("02-options/frugal.json", "{not json")
        run, s = self.r.state()
        self.assertEqual(s["options"], "blocked")
        items = self.blockers()["error"]["items"]
        self.assertEqual(len(items), 2)
        self.assertIn("02-options/proven.json: criterion `data`", items[1])

    def test_word_cap_and_to_verify(self):
        self.r.framing("word " * 600 + "[TO VERIFY: margin rate]")
        b = self.blockers()
        self.assertIn("01-framing.md: 604 words, cap 500", b["warning"]["items"][0])
        self.assertEqual(b["info"]["items"], ["01-framing.md: [TO VERIFY: margin rate]"])
        self.assertEqual(self.r.state()[1]["frame"], "done")

    def test_figures_changed_since_scoring(self):
        import os
        self.r.framing(), self.r.options(), self.r.score()
        p = self.r.run / "02-options/frugal.json"
        later = p.stat().st_mtime + 60
        os.utime(p, (later, later))
        self.assertEqual(self.blockers()["warning"]["items"], ["02-options/frugal.json"])

    def test_review_to_fix(self):
        self.r.framing(), self.r.options(), self.r.score(), self.r.critique(), self.r.score(reviewed=True)
        self.r.write("04-solution.md", "A"), self.r.write("prototype/a.py", "x")
        self.r.write("05-review.md", "**TO FIX**\n")
        run, s = self.r.state()
        self.assertEqual((s["review"], run["finished"], run["current"]), ("blocked", False, "review"))

    def test_folder_that_is_not_a_run(self):
        empty = Run()
        self.assertFalse(d.describe(empty.run)["is_run"])


class TestServer(unittest.TestCase):
    def setUp(self):
        self.r = Run()
        self.r.need(), self.r.framing()
        (self.r.folder / "secret.txt").write_text("secret")
        (self.r.run / "notes.txt").write_text("private")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), d.handler(self.r.folder))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = "http://127.0.0.1:%d" % self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as res:
            return res.read().decode("utf-8")

    def test_serves_page_state_and_files(self):
        self.assertIn("Data &amp; AI harness", self.get("/"))
        runs = json.loads(self.get("/api/runs"))["runs"]
        self.assertEqual([r["slug"] for r in runs], ["2026-12-14-test"])
        self.assertEqual(self.get("/api/file?run=2026-12-14-test&path=00-need.md"), "Reduce stock-outs")

    def test_serves_only_deliverables(self):
        for query in ("run=2026-12-14-test&path=notes.txt", "run=2026-12-14-test&path=../secret.txt",
                      "run=..&path=00-need.md", "run=2026-12-14-test/..&path=00-need.md",
                      "run=2026-12-14-test&path=/etc/passwd", "run=&path=00-need.md"):
            with self.assertRaises(urllib.error.HTTPError, msg=query) as c:
                self.get("/api/file?" + query)
            self.assertEqual(c.exception.code, 404)

    def test_missing_folder_gives_an_empty_list(self):
        s = d.snapshot(self.r.folder / "absent")
        self.assertEqual((s["exists"], s["runs"]), (False, []))


if __name__ == "__main__":
    unittest.main()
