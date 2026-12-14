#!/usr/bin/env python3
"""Scores and ranks the options of a Data & AI harness run.

    python3 tools/value.py evaluate runs/<slug>              # options in 02-options/
    python3 tools/value.py evaluate runs/<slug> --reviewed   # corrected versions in 03-critique/
    python3 tools/value.py words runs/<slug>                 # do the deliverables respect their word caps?
    python3 tools/value.py gate runs/<slug>                  # may the prototype be built?
    python3 tools/value.py status runs/<slug>                # where does an interrupted run resume?

Exit codes of `evaluate`: 0 GO, 3 CONDITIONAL, 5 MEASURE FIRST, 4 DROP, 2 invalid files.
Exit codes of `words`: 0 caps respected, 2 files too long (listed).
Exit codes of `gate`: 0 open, 4 closed, 2 no evaluation.
Exit codes of `status`: 0 step printed, 2 not a run folder.
The option format is described in methods/option-format.md.

Product mode: a run whose `mode` file contains `product` is scored on product criteria instead of
return on investment (format and rules in methods/product-mode.md). Its verdicts are GO, CONDITIONAL, DROP.
"""

import argparse
import json
import math
import sys
from pathlib import Path

HORIZON = 36
ANGLES = ("frugal", "proven", "innovative")
SOURCE_WEIGHTS = {"PROVIDED": 1.0, "SOURCED": 0.9, "ESTIMATED": 0.6, "ASSUMPTION": 0.3}
CRITERIA_WEIGHTS = {"data": 15, "feasibility": 15, "adoption": 10, "compliance": 10, "innovation": 10}
VALUE_WEIGHT = 40
FULL_ROI = 2.0
SCORE_THRESHOLD = 65
ASSUMPTION_THRESHOLD = 0.5
PAYBACK_THRESHOLD = 24
RANK = {"GO": 0, "CONDITIONAL": 1, "MEASURE FIRST": 2, "DROP": 3}
CODES = {"GO": 0, "CONDITIONAL": 3, "MEASURE FIRST": 5, "DROP": 4}
PRODUCT_WEIGHTS = {"user_fit": 30, "differentiation": 25, "market_coverage": 15, "feasibility": 20, "compliance": 10}
PRODUCT_FATAL = ("user_fit", "feasibility", "compliance")
CAPABILITY_KINDS = ("table_stakes", "differentiator")
CAPS = (("01-framing.md", 500), ("01b-market.md", 700), ("04b-ux.md", 800), ("02-options/frugal.md", 500), ("02-options/proven.md", 500),
        ("02-options/innovative.md", 500), ("03-critique/critique.md", 500), ("04-solution.md", 900),
        ("05-review.md", 400))
TOLERANCE = 1.1
FRAMING_END = "## Answers"


def source(value):
    """Normalized label: upper case, no brackets."""
    return str(value).upper().strip("[] ")


def is_amount(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0


def run_mode(run):
    """`product` if the run's `mode` file says so, otherwise `use_case`."""
    f = run / "mode"
    return "product" if f.is_file() and f.read_text(encoding="utf-8").strip().lower() == "product" else "use_case"


def validate_product(o, angle):
    """List of errors in a product option; empty if it is usable."""
    if not isinstance(o, dict):
        return ["the file must contain a JSON object"]
    e = []
    if o.get("option") != angle:
        e.append("`option` must be %r" % angle)
    if not isinstance(o.get("name"), str) or not o.get("name", "").strip():
        e.append("`name` is missing")
    caps = o.get("capabilities")
    if not isinstance(caps, list) or not caps:
        e.append("`capabilities` must contain at least 1 line")
    else:
        for n, line in enumerate(caps, 1):
            where = "capabilities, line %d" % n
            if not isinstance(line, dict):
                e.append("%s: object expected" % where)
                continue
            if not isinstance(line.get("label"), str) or not line["label"].strip():
                e.append("%s: `label` is missing" % where)
            if line.get("kind") not in CAPABILITY_KINDS:
                e.append("%s: `kind` must be table_stakes or differentiator" % where)
            if not isinstance(line.get("seen_in"), list) or any(not isinstance(x, str) for x in line["seen_in"]):
                e.append("%s: `seen_in` must be a list of tool names (empty if none)" % where)
    if not is_amount(o.get("build_days")):
        e.append("`build_days` must be a number, zero or positive")
    c = o.get("criteria")
    if not isinstance(c, dict):
        e.append("`criteria` is missing")
    else:
        for name in PRODUCT_WEIGHTS:
            v = c.get(name)
            if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 5:
                e.append("criterion `%s`: integer from 0 to 5 expected" % name)
    b = o.get("blockers")
    if not isinstance(b, list) or any(not isinstance(x, str) or not x.strip() for x in b):
        e.append("`blockers` must be a list of strings (empty if none)")
    return e


def compute_product(o):
    """Score and verdict of a valid product option. No money: the product is judged on what it does for its user."""
    score = round(sum(o["criteria"][n] / 5 * w for n, w in PRODUCT_WEIGHTS.items()))
    differentiators = [c["label"] for c in o["capabilities"] if c["kind"] == "differentiator"]
    table_stakes = [c["label"] for c in o["capabilities"] if c["kind"] == "table_stakes"]
    fatal = ["blocker: " + b for b in o["blockers"]]
    fatal += ["%s rated %d/5" % (n, o["criteria"][n]) for n in PRODUCT_FATAL if o["criteria"][n] <= 1]
    conditions = []
    if score < SCORE_THRESHOLD:
        conditions.append("score %d, below the threshold of %d" % (score, SCORE_THRESHOLD))
    if not differentiators:
        conditions.append("no differentiator: nothing the market leaders do not already offer")
    if o["criteria"]["differentiation"] <= 2:
        conditions.append("differentiation rated %d/5: a user has no reason to switch" % o["criteria"]["differentiation"])
    if o["criteria"]["market_coverage"] <= 2:
        conditions.append("market coverage rated %d/5: capabilities users expect are missing"
                          % o["criteria"]["market_coverage"])
    if fatal:
        verdict, reasons = "DROP", fatal
    else:
        verdict, reasons = ("CONDITIONAL" if conditions else "GO"), conditions
    return {
        "option": o["option"], "name": o["name"], "verdict": verdict, "score": score, "reasons": reasons,
        "criteria": dict(o["criteria"]), "build_days": o["build_days"],
        "table_stakes": table_stakes, "differentiators": differentiators,
    }


def report_product(ranking, initial, reviewed):
    t = ["# Option evaluation (product mode)", "",
         "Computed by `value.py` on product criteria: user fit %d, differentiation %d, market coverage %d, "
         "feasibility %d, compliance %d. %s" % (
             PRODUCT_WEIGHTS["user_fit"], PRODUCT_WEIGHTS["differentiation"], PRODUCT_WEIGHTS["market_coverage"],
             PRODUCT_WEIGHTS["feasibility"], PRODUCT_WEIGHTS["compliance"],
             "Ratings corrected by the challenger." if reviewed else "Designers' ratings, before the challenge."),
         "", "| Rank | Option | Verdict | Score | User fit | Differentiation | Market coverage | Feasibility | Compliance | Build |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for n, r in enumerate(ranking, 1):
        c = r["criteria"]
        t.append("| %d | `%s` %s | %s | %d | %d | %d | %d | %d | %d | %g days |" % (
            n, r["option"], r["name"], r["verdict"], r["score"], c["user_fit"], c["differentiation"],
            c["market_coverage"], c["feasibility"], c["compliance"], r["build_days"]))
    if reviewed:
        t += ["", "## Before and after the challenge", "", "| Option | Score | Verdict |", "|---|---|---|"]
        for r in ranking:
            a = initial[r["option"]]
            t.append("| `%s` | %d → %d | %s → %s |" % (r["option"], a["score"], r["score"], a["verdict"], r["verdict"]))
    t += ["", "## Detail"]
    for r in ranking:
        t += ["", "### `%s`: %s" % (r["option"], r["verdict"]),
              "- Differentiators: %s." % ("; ".join(r["differentiators"]) or "none"),
              "- Table stakes covered: %s." % ("; ".join(r["table_stakes"]) or "none")]
        label = "Reason" if r["verdict"] == "DROP" else "Condition"
        t += ["- %s: %s." % (label, x) for x in r["reasons"]]
    first = ranking[0]
    t += ["", "## Top-ranked option", "",
          "`%s` (%s): **%s**." % (first["option"], first["name"], first["verdict"]), ""]
    return "\n".join(t)


def validate(o, angle):
    """List of errors in an option; empty if it is usable."""
    if not isinstance(o, dict):
        return ["the file must contain a JSON object"]
    e = []
    if o.get("option") != angle:
        e.append("`option` must be %r" % angle)
    if not isinstance(o.get("name"), str) or not o.get("name", "").strip():
        e.append("`name` is missing")
    for field, minimum in (("annual_gains", 1), ("costs", 1)):
        lines = o.get(field)
        if not isinstance(lines, list) or len(lines) < minimum:
            e.append("`%s` must contain at least %d line" % (field, minimum))
            continue
        for n, line in enumerate(lines, 1):
            where = "%s, line %d" % (field, n)
            if not isinstance(line, dict):
                e.append("%s: object expected" % where)
                continue
            if not isinstance(line.get("label"), str) or not line["label"].strip():
                e.append("%s: `label` is missing" % where)
            if not is_amount(line.get("amount_eur")):
                e.append("%s: `amount_eur` must be a number, zero or positive" % where)
            if source(line.get("source")) not in SOURCE_WEIGHTS:
                e.append("%s: `source` must be PROVIDED, SOURCED, ESTIMATED or ASSUMPTION" % where)
            if field == "costs" and line.get("type") not in ("build", "annual"):
                e.append("%s: `type` must be build or annual" % where)
    d = o.get("lead_time_months")
    if not is_amount(d) or d > HORIZON:
        e.append("`lead_time_months` must be a number between 0 and %d" % HORIZON)
    c = o.get("criteria")
    if not isinstance(c, dict):
        e.append("`criteria` is missing")
    else:
        for name in CRITERIA_WEIGHTS:
            v = c.get(name)
            if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 5:
                e.append("criterion `%s`: integer from 0 to 5 expected" % name)
    b = o.get("blockers")
    if not isinstance(b, list) or any(not isinstance(x, str) or not x.strip() for x in b):
        e.append("`blockers` must be a list of strings (empty if none)")
    return e


def compute(o):
    """Every figure of a valid option."""
    months = HORIZON - o["lead_time_months"]
    gains = sum(g["amount_eur"] for g in o["annual_gains"])
    weighted_gains = sum(g["amount_eur"] * SOURCE_WEIGHTS[source(g["source"])] for g in o["annual_gains"])
    assumptions = sum(g["amount_eur"] for g in o["annual_gains"] if source(g["source"]) == "ASSUMPTION")
    build = sum(c["amount_eur"] for c in o["costs"] if c["type"] == "build")
    annual = sum(c["amount_eur"] for c in o["costs"] if c["type"] == "annual")

    gross_value = gains * months / 12
    adjusted_value = weighted_gains * months / 12
    cost = build + annual * months / 12
    net = adjusted_value - cost
    stated_net = gross_value - cost
    gains_threshold = cost * 12 / months if months > 0 else None
    roi = net / cost if cost > 0 else None
    monthly_margin = (weighted_gains - annual) / 12
    payback = o["lead_time_months"] + build / monthly_margin if monthly_margin > 0 else None
    assumption_share = assumptions / gains if gains > 0 else 1.0

    if roi is None:
        value_points = VALUE_WEIGHT if net > 0 else 0
    else:
        value_points = VALUE_WEIGHT * min(1.0, max(0.0, roi) / FULL_ROI)
    score = round(value_points + sum(o["criteria"][n] / 5 * p for n, p in CRITERIA_WEIGHTS.items()))

    fatal = ["blocker: " + b for b in o["blockers"]]
    if o["criteria"]["data"] <= 1:
        fatal.append("data rated %d/5" % o["criteria"]["data"])
    if o["criteria"]["compliance"] <= 1:
        fatal.append("compliance rated %d/5" % o["criteria"]["compliance"])
    to_measure = []
    if net <= 0 and (fatal or stated_net <= 0):
        fatal.append("adjusted net value is zero or negative over %d months" % HORIZON)
    elif net <= 0:
        to_measure.append("profitable on stated gains, not once sources are weighted: confirm by measurement "
                          "at least %s of annual gains (stated: %s)" % (eur(gains_threshold), eur(gains)))
    conditions = []
    if score < SCORE_THRESHOLD:
        conditions.append("score %d, below the threshold of %d" % (score, SCORE_THRESHOLD))
    if assumption_share > ASSUMPTION_THRESHOLD:
        conditions.append("%d%% of gains are assumptions: verify them" % round(assumption_share * 100))
    if payback is None or payback > PAYBACK_THRESHOLD:
        conditions.append("investment not paid back within %d months" % PAYBACK_THRESHOLD)

    if fatal:
        verdict, reasons = "DROP", fatal
    elif to_measure:
        verdict, reasons = "MEASURE FIRST", to_measure
    else:
        verdict, reasons = ("CONDITIONAL" if conditions else "GO"), conditions
    return {
        "option": o["option"], "name": o["name"], "verdict": verdict, "score": score,
        "reasons": reasons,
        "annual_gains_eur": gains, "weighted_annual_gains_eur": round(weighted_gains),
        "build_cost_eur": build, "annual_cost_eur": annual,
        "gross_value_eur": round(gross_value), "adjusted_value_eur": round(adjusted_value),
        "total_cost_eur": round(cost), "adjusted_net_value_eur": round(net),
        "stated_net_value_eur": round(stated_net),
        "annual_gains_threshold_eur": None if gains_threshold is None else round(gains_threshold),
        "roi": None if roi is None else round(roi, 2),
        "payback_months": None if payback is None else round(payback, 1),
        "assumption_share": round(assumption_share, 2), "lead_time_months": o["lead_time_months"],
    }


def load(folder, check=None):
    """Valid options by angle, and the list of errors."""
    check = check or validate
    options, errors = {}, []
    for angle in ANGLES:
        p = folder / (angle + ".json")
        if not p.is_file():
            errors.append("%s: file is missing" % p)
            continue
        try:
            o = json.loads(p.read_text(encoding="utf-8"))
        except ValueError as ex:
            errors.append("%s: unreadable JSON (%s)" % (p, ex))
            continue
        problems = check(o, angle)
        errors += ["%s: %s" % (p, x) for x in problems]
        if not problems:
            options[angle] = o
    return options, errors


def rank(results):
    return sorted(results, key=lambda r: (RANK[r["verdict"]], -r["score"], -r.get("adjusted_net_value_eur", 0)))


def eur(n):
    n = int(round(n))
    return ("-" if n < 0 else "") + "€" + format(abs(n), ",d")


def months_text(v):
    return "never" if v is None or v > HORIZON else "%.1f months" % v


def pct(v):
    return "n/a" if v is None else "%d%%" % round(v * 100)


def report(ranking, initial, reviewed):
    t = ["# Option evaluation", "",
         "Computed by `value.py`, %d-month horizon, gains weighted by their source. %s" % (
             HORIZON, "Figures corrected by the challenger." if reviewed else "Designers' figures, before the challenge."),
         "", "| Rank | Option | Verdict | Score | Adjusted net value | Net return / costs | Payback | Assumptions | Lead time |",
         "|---|---|---|---|---|---|---|---|---|"]
    for n, r in enumerate(ranking, 1):
        t.append("| %d | `%s` %s | %s | %d | %s | %s | %s | %s | %g months |" % (
            n, r["option"], r["name"], r["verdict"], r["score"], eur(r["adjusted_net_value_eur"]),
            pct(r["roi"]), months_text(r["payback_months"]), pct(r["assumption_share"]), r["lead_time_months"]))
    if reviewed:
        t += ["", "## Before and after the challenge", "",
              "| Option | Score | Adjusted net value | Verdict |", "|---|---|---|---|"]
        for r in ranking:
            a = initial[r["option"]]
            t.append("| `%s` | %d → %d | %s → %s | %s → %s |" % (
                r["option"], a["score"], r["score"], eur(a["adjusted_net_value_eur"]),
                eur(r["adjusted_net_value_eur"]), a["verdict"], r["verdict"]))
    t += ["", "## Detail"]
    for r in ranking:
        t += ["", "### `%s`: %s" % (r["option"], r["verdict"]),
              "- Annual gains: %s stated, %s once sources are weighted." % (
                  eur(r["annual_gains_eur"]), eur(r["weighted_annual_gains_eur"])),
              "- Costs: %s to build, %s per year, %s over the horizon." % (
                  eur(r["build_cost_eur"]), eur(r["annual_cost_eur"]), eur(r["total_cost_eur"])),
              "- Value over the horizon: %s gross, %s adjusted." % (eur(r["gross_value_eur"]), eur(r["adjusted_value_eur"])),
              "- Net value over the horizon: %s on stated gains, %s once weighted." % (
                  eur(r["stated_net_value_eur"]), eur(r["adjusted_net_value_eur"]))]
        label = {"DROP": "Reason", "MEASURE FIRST": "To measure"}.get(r["verdict"], "Condition")
        t += ["- %s: %s." % (label, x) for x in r["reasons"]]
    first = ranking[0]
    t += ["", "## Top-ranked option", "",
          "`%s` (%s): **%s**." % (first["option"], first["name"], first["verdict"]), ""]
    return "\n".join(t)


def evaluate(run, reviewed):
    mode = run_mode(run)
    check, compute_one, write_report = ((validate_product, compute_product, report_product) if mode == "product"
                                        else (validate, compute, report))
    options, errors = load(run / "02-options", check)
    corrected = {}
    if reviewed:
        corrected, e2 = load(run / "03-critique", check)
        errors += e2
    if errors:
        print("Files to redo:\n  " + "\n  ".join(errors), file=sys.stderr)
        return 2
    initial = {a: compute_one(o) for a, o in options.items()}
    ranking = rank([compute_one(o) for o in (corrected if reviewed else options).values()])
    text = write_report(ranking, initial, reviewed)
    (run / "evaluation.md").write_text(text, encoding="utf-8")
    (run / "evaluation.json").write_text(json.dumps(
        {"mode": mode, "reviewed": reviewed, "horizon_months": HORIZON, "selected": ranking[0]["option"],
         "verdict": ranking[0]["verdict"], "ranking": ranking, "before_challenge": initial},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(text)
    return CODES[ranking[0]["verdict"]]


def count(text):
    """Words of a deliverable, without table punctuation or the answers appended to the framing."""
    text = text.split("\n" + FRAMING_END)[0]
    return sum(1 for w in text.split() if any(c.isalnum() for c in w))


def words(run):
    too_long = []
    for rel, cap in CAPS:
        p = run / rel
        if p.is_file():
            n = count(p.read_text(encoding="utf-8"))
            if n > cap * TOLERANCE:
                too_long.append("%s: %d words, cap %d" % (p, n, cap))
    if too_long:
        print("Files too long:\n  " + "\n  ".join(too_long), file=sys.stderr)
        return 2
    print("Word caps respected.")
    return 0


def gate(run):
    p = run / "evaluation.json"
    if not p.is_file():
        print("Gate closed: no evaluation in %s." % run, file=sys.stderr)
        return 2
    e = json.loads(p.read_text(encoding="utf-8"))
    reasons = []
    if not e.get("reviewed"):
        reasons.append("the evaluation has not been through the challenge (rerun with --reviewed)")
    if e.get("verdict") in ("DROP", "MEASURE FIRST"):
        reasons.append("verdict %s" % e["verdict"])
    if not (run / "04-solution.md").is_file():
        reasons.append("04-solution.md is missing")
    if run_mode(run) == "product" and not (run / "04b-ux.md").is_file():
        reasons.append("04b-ux.md is missing: the product has no validated user experience yet")
    if reasons:
        print("Gate closed: " + "; ".join(reasons) + ".", file=sys.stderr)
        return 4
    print("Gate open: option `%s`, verdict %s." % (e["selected"], e["verdict"]))
    return 0


def status(run):
    """Next step of an interrupted run, from the files present."""
    def present(path):
        f = run / path
        return f.is_file() and f.stat().st_size > 0

    product = run_mode(run) == "product"
    e = {}
    if present("evaluation.json"):
        e = json.loads((run / "evaluation.json").read_text(encoding="utf-8"))
    options = [a for a in ANGLES if not (present("02-options/%s.md" % a) and present("02-options/%s.json" % a))]
    critiques = [f for f in ["critique.md"] + ["%s.json" % a for a in ANGLES] if not present("03-critique/" + f)]
    if not present("00-need.md"):
        step, detail = "0", "no recorded need: this folder is not a run"
    elif not present("01-framing.md"):
        step, detail = "1", "framing is missing"
    elif product and not present("01b-market.md"):
        step, detail = "1b", "market study is missing"
    elif options:
        step, detail = "2", "options to produce: " + ", ".join(options)
    elif not e:
        step, detail = "3", "options present, not scored yet"
    elif critiques:
        step, detail = "4", "challenge to produce: " + ", ".join(critiques)
    elif not e.get("reviewed"):
        step, detail = "4", "challenge written, `--reviewed` scoring still to run"
    elif e.get("verdict") in ("MEASURE FIRST", "DROP"):
        step, detail = "6", "verdict %s: report" % e["verdict"]
    elif not present("04-solution.md"):
        step, detail = "5", "verdict %s, architecture is missing" % e["verdict"]
    elif product and not present("04b-ux.md"):
        step, detail = "5b", "architecture written, user experience is missing"
    elif present("05-review.md"):
        step, detail = "done", "stage 2 finished, review written"
    elif (run / "prototype").is_dir() and any((run / "prototype").iterdir()):
        step, detail = "stage 2", "prototype started, review is missing"
    else:
        step, detail = "6", "stage 1 complete: report"
    print("Resume at step: %s (%s)." % (step, detail))
    return 2 if step == "0" else 0


def main(argv=None):
    a = argparse.ArgumentParser(description="Scores the options of a Data & AI harness run.")
    s = a.add_subparsers(dest="command", required=True)
    ev = s.add_parser("evaluate")
    ev.add_argument("run", type=Path)
    ev.add_argument("--reviewed", action="store_true")
    for name in ("words", "gate", "status"):
        s.add_parser(name).add_argument("run", type=Path)
    o = a.parse_args(argv)
    if not o.run.is_dir():
        print("folder not found: %s" % o.run, file=sys.stderr)
        return 2
    if o.command == "evaluate":
        return evaluate(o.run, o.reviewed)
    return {"words": words, "gate": gate, "status": status}[o.command](o.run)


if __name__ == "__main__":
    sys.exit(main())
