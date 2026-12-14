# Product mode

Use-case mode asks: is this worth its cost for one company? Product mode asks a different question: **would the target user choose this product over what the market already offers?** There is no return-on-investment calculation. The run folder carries a `mode` file containing `product`.

## What changes
- **Market study first** (`01b-market.md`): the tools the user named, plus the leaders, studied before any option is designed. Every option is built on it.
- **Options are products, not projects**. The three angles become:
  - `frugal`: the thinnest product that still does the user's core job well. Table stakes for that job, plus at least one differentiator. A plain list or form that any leader already ships is not an option.
  - `proven`: parity with the leaders on the core job, built with techniques already in production, plus what the leaders do badly for the target user.
  - `innovative`: the product rethought around what AI makes possible today (assisted modelling, suggestions, agents), defensible and honest about what is not proven.
- **User experience before code** (`04b-ux.md`): journeys, screens and patterns, validated by the user at the human gate. The prototype implements it.
- **The prototype is the product's first usable slice**: a local web application on synthetic data that a target user could try, not a script that proves a figure.

## Format of a product option (`<angle>.json`)

```json
{
  "option": "proven",
  "name": "Use-case driven data catalog",
  "capabilities": [
    {"label": "Search across datasets and business terms", "kind": "table_stakes", "seen_in": ["Tool A", "Tool B"]},
    {"label": "Catalog scope drafted from a named use case", "kind": "differentiator", "seen_in": []}
  ],
  "build_days": 45,
  "criteria": {"user_fit": 4, "differentiation": 4, "market_coverage": 3, "feasibility": 4, "compliance": 4},
  "blockers": []
}
```

- `capabilities`: what the product does, in the user's words. `table_stakes`: users expect it because the leaders have it; `seen_in` names the tools of the market study that offer it. `differentiator`: none of the tools studied does it, or not for this user; `seen_in` is empty or lists tools that do it only partly.
- `build_days`: effort to a usable first version, shown for information. It does not enter the score.
- `criteria`: integers from 0 to 5. `blockers`: what forbids the option as it stands.

## What the script does
- Score out of 100: user fit 30, differentiation 25, feasibility 20, market coverage 15, compliance 10.
- `DROP`: a blocker, or user fit, feasibility or compliance rated 0 or 1.
- `GO`: score of at least 65, at least one differentiator, differentiation and market coverage rated 3 or more. Otherwise `CONDITIONAL`, with the conditions listed.
- There is no `MEASURE FIRST` in product mode.

## Criteria scale
| Rating | `user_fit` | `differentiation` | `market_coverage` | `feasibility` | `compliance` |
|---|---|---|---|---|---|
| 0-1 | no named user or job | a subset of one existing tool | misses what every leader has | out of reach of the team and the stack | forbidden or indefensible |
| 2-3 | user named, job only partly done | one real difference, easy to copy | core expectations met, visible gaps | feasible with reinforcement or a new component | feasible with a heavy file |
| 4-5 | the core job done end to end, in the user's own terms | a reason to switch that leaders cannot match quickly | everything users expect for this job | stack in place, current team | known framework, limited risk |

A rating must be backed by the market study or the framing: the challenger lowers any rating the text does not prove.
