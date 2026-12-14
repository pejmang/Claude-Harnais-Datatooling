# Claude-Harnais-Datatooling

A Claude Code harness that turns a business need into a Data & AI solution fitted to a given company, in two stages separated by your agreement. It has two modes: **use case** (is this worth its cost for one company?) and **product** (would the target user choose this product over the market?).

It is built on three convictions:

- **Fitted to the company**: everything starts from the company profile (stack in place, constraints, team capacity).
- **Value**: no business indicator in euros, no option. Gains are weighted by their source: an assumption counts for 30%, a figure you provide for 100%.
- **Useful innovation**: the innovative option competes against the simplest one under the same rules. It wins only if its figures justify it.

## What it does

**Stage 1 (6 agents)**: from the need to the solution file.

| Step | Who | Output |
|---|---|---|
| Company | you, 4 questions, once per company | `profiles/<company>.md` |
| Frame | `framer` | problem, improved decision, value indicator, data |
| Three options | 3 × `designer`: `frugal`, `proven`, `innovative` | solution and figures of each option |
| Score | script `value.py` | net value over 36 months, payback, score, verdict |
| Challenge | `challenger`, fresh context | corrected figures, then a new computation |
| Architect | `architect` | target architecture, work-package plan, value measurement |

Verdicts: `GO`, `CONDITIONAL`, `MEASURE FIRST`, `DROP`. `MEASURE FIRST` means the option is profitable only if its assumptions hold; the harness then returns a measurement plan and the amount of gains to confirm, with no architecture. Your measurement results, once provided, replace the assumptions and the run resumes at scoring.

Agents design and criticize; a deterministic script computes the value and returns the verdict, so that no agent can embellish its own option. Every deliverable has a word cap counted by the script (10% tolerance); a file that is too long is sent back once to its author.

**Stage 2 (5 agents at most), at your request**: a local prototype on synthetic data, with tests and an independent review. The script refuses to open it without a completed challenge, a favourable verdict and a written architecture.

## Product mode

Use it when you want a product, an application or a tool rather than a decision on an internal use case. Without it, an idea with no figures is scored on return on investment, and the cheapest option wins by default.

| Step | Who | Output |
|---|---|---|
| Frame | `framer` | target user, core job, capabilities asked for, success in use |
| Market study | `market-analyst` | the tools you named and the leaders: capability table, interaction patterns, gaps, what to borrow and what to do differently, each statement with its URL |
| Three options | 3 × `designer` | three products, each capability marked table stakes or differentiator |
| Score | script `value.py` | user fit 30, differentiation 25, feasibility 20, market coverage 15, compliance 10 |
| Challenge | `challenger` | differentiators the leaders already have, missing table stakes, ratings the text does not prove |
| Architect | `architect` | architecture and a prototype plan that forms one usable slice |
| User experience | `ux-designer` | journey of the core job, screens, borrowed patterns, where the product is smart, acceptance checks |

Verdicts are `GO`, `CONDITIONAL` and `DROP`: no money is computed. You validate the user experience before any code, the prototype is a local web application built to it, and the reviewer checks its acceptance checks. Stage 1 uses 8 agents instead of 6.

A good product request names the target user and the one job they must get done, the 3 or 4 capabilities you expect, and what to take from each tool you cite.

## Usage

Requires Claude Code and Python 3. In this folder:

```
/launch Reduce store stock-outs at <company>: 2% of sales lost on €300M
/launch product An ontology workbench for bank data stewards, inspired by <tools>: <user>, <core job>, <capabilities>
/launch resume 2026-12-14-store-stock-outs
/launch build 2026-12-14-store-stock-outs
```

Anywhere else, after installation:

```bash
python3 tools/install_global.py
```

then `/data-ai-harness <need>`. Runs go to `data-ai-harness-runs/` in the current folder, profiles to `~/data-ai-harness-profiles/`. Run the installer again after any change; `--dry-run` and `--uninstall` exist.

`resume <slug>` continues an interrupted run at the step where it stopped, without replaying what is already written.

Start in a fresh session: the context of a long conversation is reread at every step.

## Following a run

```bash
python3 tools/dashboard.py
```

then open `http://127.0.0.1:8765`. The page lists the runs and, for each one, shows the eight steps (done, in progress, waiting for you, blocked), the blockers (framing questions without an answer, invalid option file, file over its word cap, figures changed since the last scoring, `MEASURE FIRST` or `DROP` verdict, review `TO FIX`), the options table before and after the challenge, and each deliverable, readable in one click. It refreshes itself every 2 seconds.

The dashboard only reads: the state is rebuilt from the files of each run, so it cannot drift from what the script computes and it changes nothing in a run. It cannot tell an agent at work from an interrupted run: "in progress" means "next step expected", and the age of the last file written tells the rest. After a global installation, launch it from the folder that holds `data-ai-harness-runs/`: `python3 ~/.claude/skills/data-ai-harness/tools/dashboard.py`. `--runs` and `--port` exist.

The server listens on the local machine only. Behind a reverse proxy it works under a path, but a run holds a company's figures: put authentication in front of it.

## Tests

```bash
cd tools && python3 -m unittest
```

## Layout

| Path | Content |
|---|---|
| `CLAUDE.md` | common rules: mindset, limits, truth labels, files of a run |
| `.claude/skills/launch/SKILL.md` | the orchestrator command |
| `.claude/agents/` | the six agents, plus `market-analyst` and `ux-designer` for product mode |
| `methods/` | the three angles, the option format, the challenger calibration, product mode |
| `tools/value.py` | scoring, verdict, word caps, stage 2 gate, resume status |
| `tools/guard.py` | `PreToolUse` guard that enforces the limits on the agents |
| `tools/dashboard.py`, `tools/dashboard.html` | live web view of the runs, read-only |
| `tools/install_global.py` | account-wide installation |

## Limits

- Options, critique and architecture are written by models: the harness structures a decision, it replaces neither an interview with the business nor a real measurement.
- The thresholds of the script (score 65, payback within 24 months, source weights) are starting choices, not calibrated on real projects. They are set at the top of `tools/value.py`.
- The agents go through a guard (`tools/guard.py`, `PreToolUse` hook) that refuses writes outside the harness folders and the most common commands that send, deploy, call a cloud or install globally. It is a safety net, not a sandbox: a disguised command can get through. The orchestrator is bound only by its instructions, because a command-level hook would stay active for the whole conversation. The guard script is unit-tested, but the hook wiring has not yet been confirmed in a live run.
- The challenger's severity is set by four invented cases (`methods/challenger-calibration.md`), not by real projects.
- Status: two trial runs on a fictional company, both stopped at `MEASURE FIRST` before the architect. One real run (a data ontology tool) also ended on `MEASURE FIRST`; the architect and stage 2 were then run at the user's explicit request, against the verdict, and the review concluded `COMPLIANT`. A run that follows a favourable verdict to the end has not happened yet. Product mode was added after a use-case run produced a plain glossary for a product request; its script is unit-tested but the mode itself has not been run end to end yet.

## License

MIT. See [LICENSE](LICENSE).
