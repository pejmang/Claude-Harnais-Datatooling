#!/usr/bin/env python3
"""Live web view of the Data & AI harness runs: steps completed, current step, blockers.

    python3 tools/dashboard.py                    # http://127.0.0.1:8765
    python3 tools/dashboard.py --runs FOLDER      # another runs folder
    python3 tools/dashboard.py --port 9000

Read-only: the state is rebuilt from the files of each run at every request, the page refreshes itself,
nothing is ever written. The server listens on this machine only. Start it in a second terminal and
leave it open while a run is in progress.

The page calls its server with relative addresses, so it also works behind a reverse proxy under a
path. A run holds a company's figures: put authentication in front of it before exposing it.
"""

import argparse
import json
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import value

HERE = Path(__file__).resolve().parent
PAGE = HERE / "dashboard.html"
GLOBAL_RUNS = "data-ai-harness-runs"
CAPS = dict(value.CAPS)
STOP = ("MEASURE FIRST", "DROP")
STEPS = (
    ("frame", "Frame", "framer"),
    ("market", "Market study", "market-analyst"),
    ("options", "Three options", "3 designers"),
    ("score", "Score", "script"),
    ("challenge", "Challenge", "challenger"),
    ("architect", "Architect", "architect"),
    ("ux", "User experience", "ux-designer"),
    ("decision", "Your decision", "you"),
    ("prototype", "Prototype", "developers"),
    ("review", "Review", "reviewer"),
)
PRODUCT_ONLY = ("market", "ux")  # steps that exist only in product mode (methods/product-mode.md)
DELIVERABLES = {
    "frame": ["00-need.md", "01-framing.md"],
    "market": ["01b-market.md"],
    "options": ["02-options/%s.%s" % (a, x) for a in value.ANGLES for x in ("md", "json")],
    "score": ["evaluation.md", "evaluation.json"],
    "challenge": ["03-critique/critique.md"] + ["03-critique/%s.json" % a for a in value.ANGLES],
    "architect": ["04-solution.md"],
    "ux": ["04b-ux.md"],
    "review": ["05-review.md"],
}
READABLE = {f for files in DELIVERABLES.values() for f in files}
QUESTIONS = re.compile(r"^#*\s*\**\s*(?:\d+\.\s*)?\**\s*blocking questions.*$", re.I | re.M)
HEADING = re.compile(r"^#{1,6}\s", re.M)  # the questions are the last heading of the framing
TO_VERIFY = re.compile(r"\[TO VERIFY[^\]]*\]")


def default_runs():
    """`runs/` of the harness folder, or `data-ai-harness-runs/` of the current folder once installed."""
    if (HERE.parent / ".claude" / "skills" / "launch").is_dir():
        return HERE.parent / "runs"
    return Path.cwd() / GLOBAL_RUNS


def read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def file_info(run, rel):
    p = run / rel
    ok = p.is_file() and p.stat().st_size > 0
    info = {"path": rel, "present": ok}
    if ok:
        info["modified"] = p.stat().st_mtime
        if rel in CAPS:
            info["words"], info["cap"] = value.count(read(p)), CAPS[rel]
            info["too_long"] = info["words"] > info["cap"] * value.TOLERANCE
    return info


def open_questions(framing):
    """Blocking questions of the framing that have no recorded answer yet."""
    if "\n" + value.FRAMING_END in framing:
        return []
    m = QUESTIONS.search(framing)
    if not m:
        return []
    rest = framing[m.end():]
    nxt = HEADING.search(rest)
    section = rest[:nxt.start()] if nxt else rest
    lines = [re.sub(r"^[\s\-*\d.)]+", "", x).strip() for x in section.splitlines()]
    return [x for x in lines if "?" in x]


def option_errors(folder, check=value.validate):
    """Errors of the option files that exist (a missing file is reported by its step)."""
    errors = []
    for angle in value.ANGLES:
        p = folder / (angle + ".json")
        if not (p.is_file() and p.stat().st_size > 0):
            continue
        try:
            problems = check(json.loads(read(p)), angle)
        except ValueError as ex:
            problems = ["unreadable JSON (%s)" % ex]
        errors += ["%s/%s.json: %s" % (folder.name, angle, x) for x in problems]
    return errors


def describe(run):
    """Everything the page shows for one run, from the files present."""
    files = {step: [file_info(run, rel) for rel in rels] for step, rels in DELIVERABLES.items()}
    has = {f["path"]: f["present"] for group in files.values() for f in group}
    when = {f["path"]: f.get("modified", 0) for group in files.values() for f in group}
    product = value.run_mode(run) == "product"
    if not product:
        files = {step: group for step, group in files.items() if step not in PRODUCT_ONLY}
    blockers = []

    def block(step, level, text, items=()):
        blockers.append({"step": step, "level": level, "text": text, "items": list(items)})

    try:
        evaluation = json.loads(read(run / "evaluation.json")) if has["evaluation.json"] else {}
    except ValueError:
        evaluation = {}
        block("score", "error", "evaluation.json is unreadable: score again")
    verdict, reviewed = evaluation.get("verdict"), bool(evaluation.get("reviewed"))
    top = (evaluation.get("ranking") or [{}])[0]

    missing_options = [f["path"] for f in files["options"] if not f["present"]]
    missing_critique = [f["path"] for f in files["challenge"] if not f["present"]]
    prototype = run / "prototype"
    built = prototype.is_dir() and any(prototype.iterdir())
    review = read(run / "05-review.md") if has["05-review.md"] else ""
    to_fix = review.lstrip().splitlines()[0].upper().find("TO FIX") >= 0 if review.strip() else False
    # The user may ask to go on despite the verdict: the files then show it, and the page says so.
    overridden = reviewed and verdict in STOP and has["04-solution.md"]
    stopped = reviewed and verdict in STOP and not overridden

    done = {
        "frame": has["01-framing.md"],
        "market": has["01b-market.md"],
        "options": has["01-framing.md"] and not missing_options,
        "score": bool(evaluation),
        "challenge": reviewed and not missing_critique,
        "architect": has["04-solution.md"],
        "ux": has["04b-ux.md"],
        "decision": built or bool(review),
        "prototype": built,
        "review": bool(review),
    }
    detail = {
        "frame": "framing written" if done["frame"] else "framing is missing",
        "market": "market study written" if done["market"] else "market study is missing",
        "options": "three options written" if done["options"] else
                   "%d of 6 files written" % (6 - len(missing_options)),
        "score": ("scored after the challenge" if reviewed else "scored, before the challenge") if evaluation
                 else "not scored yet",
        "challenge": ("ratings" if product else "figures") + " corrected and scored again" if done["challenge"] else
                     ("challenge written, second scoring still to run" if not missing_critique
                      else "%d of 4 files written" % (4 - len(missing_critique))),
        "architect": "architecture written" if done["architect"] else "architecture is missing",
        "ux": "user experience written" if done["ux"] else "user experience is missing",
        "decision": "build requested" if done["decision"] else
                    ("validate the user experience, then ask for the build" if product
                     else "nothing is built without your request"),
        "prototype": "prototype folder started" if built else "not started",
        "review": review.strip().splitlines()[0].strip("#* ") if review.strip() else "not written",
    }

    # Blockers, from the most to the least serious.
    check = value.validate_product if product else value.validate
    for errors in (option_errors(run / "02-options", check), option_errors(run / "03-critique", check)):
        if errors:
            step = "options" if errors[0].startswith("02") else "challenge"
            block(step, "error", "Invalid option file: its author must redo it", errors)
    questions = open_questions(read(run / "01-framing.md")) if done["frame"] else []
    if questions:
        block("frame", "waiting", "The framing asks questions that have no answer yet", questions)
    if stopped:
        text = {"MEASURE FIRST": "Verdict MEASURE FIRST: no architecture before the assumptions are measured",
                "DROP": "Verdict DROP: no option holds, the run stops here"}[verdict]
        block("architect", "stop", text, top.get("reasons", []))
    elif overridden:
        block("architect", "warning", "Continued at the user's request despite the verdict %s: "
              "%s" % (verdict, "the product is not judged worth building" if product
                                             else "the value is not confirmed"), top.get("reasons", []))
    elif reviewed and verdict == "CONDITIONAL":
        block("decision", "warning", "Verdict CONDITIONAL: conditions to lift", top.get("reasons", []))
    if to_fix:
        block("review", "error", "The review concludes TO FIX", [])
    if evaluation:
        folder = "03-critique" if reviewed else "02-options"
        newer = [a for a in value.ANGLES if when.get("%s/%s.json" % (folder, a), 0) >
                 when["evaluation.json"] + 1]
        if newer:
            block("score", "warning", "Figures changed since the last scoring: score again",
                  ["%s/%s.json" % (folder, a) for a in newer])
    for step, group in files.items():
        long_files = ["%s: %d words, cap %d" % (f["path"], f["words"], f["cap"]) for f in group if f.get("too_long")]
        if long_files:
            block(step, "warning", "File over its word cap: its author must shorten it", long_files)
    to_verify = []
    for rel in sorted(READABLE):
        if rel.endswith(".md") and has[rel] and rel not in ("evaluation.md", "00-need.md"):
            to_verify += ["%s: %s" % (rel, m) for m in TO_VERIFY.findall(read(run / rel))]
    if to_verify:
        block("decision", "info", "%d item(s) left to verify" % len(to_verify), to_verify[:12])

    # State of each step.
    blocking = {b["step"] for b in blockers if b["level"] in ("error", "waiting", "stop")}
    steps, current = [], None
    for key, title, who in STEPS:
        if key in PRODUCT_ONLY and not product:
            continue
        if stopped and key in ("architect", "ux", "decision", "prototype", "review"):
            state = "blocked" if key == "architect" else "skipped"
        elif done[key]:
            state = "blocked" if key in blocking else "done"
        elif current is None:
            current, state = key, ("blocked" if key in blocking else "current")
        else:
            state = "pending"
        if state == "blocked" and current is None:
            current = key
        steps.append({"key": key, "title": title, "who": who, "state": state, "detail": detail[key],
                      "files": files.get(key, [])})
    if current == "decision":
        next(s for s in steps if s["key"] == "decision")["state"] = "waiting"
    finished = done["review"] and not to_fix

    activity = sorted(([f["modified"], f["path"]] for group in files.values() for f in group if f["present"]),
                      reverse=True)
    if built:
        newest = max((p.stat().st_mtime for p in prototype.rglob("*") if p.is_file()), default=0)
        activity = sorted(activity + [[newest, "prototype/"]], reverse=True)
    need = read(run / "00-need.md").strip()
    return {
        "slug": run.name, "mode": "product" if product else "use_case", "need": need[:600], "is_run": has["00-need.md"],
        "current": None if finished else current, "finished": finished, "stopped": stopped,
        "verdict": verdict, "reviewed": reviewed, "selected": evaluation.get("selected"),
        "steps": steps, "blockers": blockers,
        "ranking": evaluation.get("ranking", []), "before": evaluation.get("before_challenge", {}),
        "activity": activity[:12], "updated": activity[0][0] if activity else run.stat().st_mtime,
    }


def snapshot(folder):
    runs = []
    if folder.is_dir():
        for p in folder.iterdir():
            if p.is_dir() and not p.name.startswith("."):
                try:
                    runs.append(describe(p))
                except OSError:
                    continue  # a file vanished while it was being read: next refresh will see it
    runs.sort(key=lambda r: r["updated"], reverse=True)
    return {"folder": str(folder), "exists": folder.is_dir(), "now": time.time(), "runs": runs}


def deliverable(folder, slug, rel):
    """Text of a known deliverable of a run; None for anything else."""
    if rel not in READABLE or not slug or "/" in slug or "\\" in slug or slug.startswith("."):
        return None
    p = folder / slug / rel
    return read(p) if p.is_file() else None


def handler(folder):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, kind, body):
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/":
                self.reply(200, "text/html", read(PAGE))
            elif url.path == "/api/runs":
                self.reply(200, "application/json", json.dumps(snapshot(folder)))
            elif url.path == "/api/file":
                q = parse_qs(url.query)
                text = deliverable(folder, q.get("run", [""])[0], q.get("path", [""])[0])
                if text is None:
                    self.reply(404, "text/plain", "not a deliverable of a run")
                else:
                    self.reply(200, "text/plain", text)
            else:
                self.reply(404, "text/plain", "not found")

        def log_message(self, *args):
            pass

    return Handler


def main(argv=None):
    a = argparse.ArgumentParser(description="Live web view of the Data & AI harness runs.")
    a.add_argument("--runs", type=Path, default=None, help="runs folder (default: the harness one)")
    a.add_argument("--port", type=int, default=8765)
    o = a.parse_args(argv)
    folder = (o.runs or default_runs()).expanduser().resolve()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", o.port), handler(folder))
    except OSError as e:
        print("error: port %d is not available (%s). Try --port." % (o.port, e), file=sys.stderr)
        return 1
    print("Data & AI harness dashboard: http://127.0.0.1:%d  (runs: %s)" % (server.server_address[1], folder))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
