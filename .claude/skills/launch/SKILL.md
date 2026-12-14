---
name: launch
description: Turns a business need into a Data & AI solution fitted to a company (framing, three options, computed value, challenge, architecture), then a prototype on agreement.
argument-hint: "<business need | file> | product <product idea> | resume <slug> | build <slug>"
disable-model-invocation: true
disallowed-tools: Skill
model: claude-sonnet-5-5
effort: medium
---

# Data & AI orchestrator

Request: $ARGUMENTS

Apply `CLAUDE.md`. You delegate design, critique and code; you do not cost, rate or design anything yourself. Between two steps, one line at most.

If the request is empty, ask for the business need in one sentence and stop. If it starts with `build`, go to stage 2. If it starts with `resume`, go to the resume section. If it starts with `product`, or plainly asks for a product, an application or a tool for a market rather than a use case inside one company, run in product mode (see Product mode) and say so in one line.

## Resume: `resume <slug>`
```bash
python3 tools/value.py status runs/<slug>
```
Code 2: report the message and stop. Otherwise resume at the step given, in the same folder, without replaying or rewriting what exists: at step 2, launch only the designers of the angles listed; at step 4, relaunch the `challenger` only if challenge files are missing. The budget counts only the agents launched since the resume.

## Product mode
The question changes from "is it worth its cost for this company?" to "would the target user choose this product over the market?". Same steps, with these differences:
- Step 0: the profile is that of the company building the product.
- Step 1: after creating the run folder, write the file `mode` containing `product`. Every agent brief of the run starts with "Product mode." The `framer`'s blocking questions (3 at most) bear on the target user, the core job and the must-have capabilities.
- Step 1b, after the framing: launch `market-analyst` with the paths of the need, of the framing and of `01b-market.md` to write. Then check the word caps.
- Steps 2, 4 and 5: add the path of `01b-market.md` to each brief.
- Step 5b, after the architect: launch `ux-designer` with the paths of the framing, of the market study, of the selected option (the `03-critique/` version), of `04-solution.md` and of `04b-ux.md` to write. Then check the word caps.
- Step 6: the table shows the product criteria of `evaluation.md` instead of money; add the 5 lines of "borrow / do differently" from the market study, the journey of the core job and the screens of `04b-ux.md`. Ask the user to validate or correct the user experience before any `build`; a correction relaunches the `ux-designer` only.
- Stage 2: each `developer` and the `reviewer` also receive the path of `04b-ux.md`.
- Budget: 8 agents at stage 1 (the six below, `market-analyst`, `ux-designer`).
- Verdicts are `GO`, `CONDITIONAL` and `DROP`; on `DROP`, no architect and no user experience.

## Budget (stage 1)
6 agents: 1 `framer`, 3 `designer`, 1 `challenger`, 1 `architect`. A single relaunch per missing, invalid or overlong file. Never write or shorten a deliverable in place of an agent.

## Word caps
After steps 1, 2, 4 and 5:
```bash
python3 tools/value.py words runs/<slug>
```
Code 2: for each file listed and not relaunched yet, an agent of the same role with the file path and the instruction "rewrite this file under its word cap, without changing any figure or label". A file still too long after its relaunch is kept as it is and mentioned in the report.

## 0. Company (once per company)
Find the company in the request; if it is not named, ask for it. If `profiles/<company>.md` is missing, ask 4 questions in a single AskUserQuestion call, free text allowed: sector, size and business lines concerned; Data & AI stack in place (cloud, warehouse, tools, allowed models); constraints (regulation, sovereignty, security, budget); Data & AI team (headcount, skills, available capacity). Write the answers as given in `profiles/<company>.md`, labelled `[PROVIDED]`. A missing answer is written `[TO VERIFY: ...]`, never guessed.

## 1. Frame
Create `runs/<YYYY-MM-DD-short-topic>/` (never an existing folder: an interrupted run is continued with `resume <slug>`). Write `00-need.md` there: an exact copy of the request or of the file.
Launch `framer` with: the path of the need, the path of the profile, the path of `01-framing.md` to write.
If the framing ends with blocking questions, ask the user (AskUserQuestion, 3 at most), append the answers at the end of `01-framing.md` under `## Answers [PROVIDED]`, then continue.

## 2. Three options
In one message, three `designer` agents, one per angle: `frugal`, `proven`, `innovative`. Each brief contains only: the angle, the paths of the framing and of the profile, the paths of `02-options/<angle>.md` and `02-options/<angle>.json` to write. Nothing about the other options.

## 3. Score
```bash
python3 tools/value.py evaluate runs/<slug>
```
Code 2: missing or invalid files, listed; relaunch once only those agents with the error message, then score again. The other codes are results.

## 4. Challenge
Launch `challenger` (fresh context) with: the paths of the framing, of the profile, of `02-options/`, of `evaluation.md`, and of the `03-critique/` folder to write. Then:
```bash
python3 tools/value.py evaluate runs/<slug> --reviewed
```
Codes: 0 `GO`, 3 `CONDITIONAL`, 5 `MEASURE FIRST`, 4 `DROP`; 2: invalid (one relaunch).
If `MEASURE FIRST` or `DROP`: do not launch the architect, go to the report.

## 5. Architect
Launch `architect` with: the angle ranked first in `evaluation.md`, the paths of the framing, of the profile, of the selected option (the `03-critique/` version), of `03-critique/critique.md`, and of `04-solution.md` to write.

## 6. Report (human gate)
Answer with: the verdict and the selected option in one sentence; the table of the three options taken from `evaluation.md` (verdict, score, adjusted net value, payback, share of assumptions, before and after the challenge); the conditions to lift; the 3 assumptions that weigh most and how to verify them; the architecture in 5 lines; the work packages of the plan; the remaining `[TO VERIFY]` items. Remind the user that the amounts rest on the source labels and that nothing has been built.
If `MEASURE FIRST`: the report becomes a measurement plan. For the option ranked first: the amount of annual gains to confirm (taken from `evaluation.md`) against the stated amount, then the assumptions of `03-critique/critique.md` with their cheapest test, in the order in which they weigh. Say that measurement results, once provided, replace the assumptions (see Follow-up) and that the run then resumes at scoring, without replaying the framing or the designers.
Otherwise, end by offering `build <slug>`. Do not build without that request.

## Stage 2: `build <slug>`
```bash
python3 tools/value.py gate runs/<slug>
```
Code other than 0: report the reason and stop.
Budget: 5 agents at most. Read in `04-solution.md` the work packages marked `prototype` (3 at most). For each, in order, a `developer` with: the package number, the paths of `04-solution.md` and of `runs/<slug>/prototype/`. Then a `reviewer` (fresh context) with the paths of `04-solution.md`, of `prototype/` and of `05-review.md` to write.
If the review concludes `TO FIX`: a single correcting `developer` with the path of `05-review.md`, then rerun yourself the test command given in the review and report its output as it is. Stop there.
Report: what runs and how to launch it, the test output, what the prototype proves and does not prove about the value, the open defects. Nothing is deployed.

## Follow-up
A follow-up request replays only the step concerned: a figure corrected or measured by the user goes into the option JSON (the one in `03-critique/` if it exists) with `PROVIDED`, then scoring again with the same options (`--reviewed` if the challenge has taken place), then step 5 if the verdict allows it; a change of constraint relaunches the designers concerned, not the framing.
