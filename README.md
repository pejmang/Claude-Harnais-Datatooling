# Claude-Harnais-Datatooling

A Claude Code harness that turns a business need into a Data & AI solution fitted to a given company, in two stages separated by your agreement.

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

## Usage

Requires Claude Code and Python 3. In this folder:

```
/launch Reduce store stock-outs at <company>: 2% of sales lost on €300M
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

## Tests

```bash
cd tools && python3 -m unittest
```

## Layout

| Path | Content |
|---|---|
| `CLAUDE.md` | common rules: mindset, limits, truth labels, files of a run |
| `.claude/skills/launch/SKILL.md` | the orchestrator command |
| `.claude/agents/` | the six agents |
| `methods/` | the three angles, the option format, the challenger calibration |
| `tools/value.py` | scoring, verdict, word caps, stage 2 gate, resume status |
| `tools/guard.py` | `PreToolUse` guard that enforces the limits on the agents |
| `tools/install_global.py` | account-wide installation |

## Limits

- Options, critique and architecture are written by models: the harness structures a decision, it replaces neither an interview with the business nor a real measurement.
- The thresholds of the script (score 65, payback within 24 months, source weights) are starting choices, not calibrated on real projects. They are set at the top of `tools/value.py`.
- The six agents go through a guard (`tools/guard.py`, `PreToolUse` hook) that refuses writes outside the harness folders and the most common commands that send, deploy, call a cloud or install globally. It is a safety net, not a sandbox: a disguised command can get through. The orchestrator is bound only by its instructions, because a command-level hook would stay active for the whole conversation. The guard script is unit-tested, but the hook wiring has not yet been confirmed in a live run.
- The challenger's severity is set by four invented cases (`methods/challenger-calibration.md`), not by real projects.
- Status: two trial runs on a fictional company, both stopped at `MEASURE FIRST` before the architect. The architect and stage 2 have never run. The harness was written and tested in French, then translated; the English prompts have not been run yet.

## License

MIT. See [LICENSE](LICENSE).
