# Format of an option (`<angle>.json`)

```json
{
  "option": "proven",
  "name": "Weekly stock-out forecast per store",
  "annual_gains": [
    {"label": "Lost sales avoided", "amount_eur": 420000, "source": "ESTIMATED"}
  ],
  "costs": [
    {"label": "Build: 90 days at €800", "type": "build", "amount_eur": 72000, "source": "ESTIMATED"},
    {"label": "Operations and compute", "type": "annual", "amount_eur": 30000, "source": "ASSUMPTION"}
  ],
  "lead_time_months": 5,
  "criteria": {"data": 4, "feasibility": 4, "adoption": 3, "compliance": 5, "innovation": 2},
  "blockers": []
}
```

## Fields
- `option`: `frugal`, `proven` or `innovative`. The file carries the same name.
- `annual_gains`: at least one line. Amount in euros per year, **at steady state and at the adoption really expected** (not 100% by default). One gain = one effect on the indicator of the framing; do not count the same effect twice.
- `costs`: `type` is `build` (paid once) or `annual` (running: licences, compute, operations, human oversight).
- `source`: `PROVIDED`, `SOURCED`, `ESTIMATED` or `ASSUMPTION`.
- `lead_time_months`: months before the first measurable value, from 0 to 36.
- `criteria`: integers from 0 to 5.
- `blockers`: what forbids the option as it stands (no right to use the data, compliance impossible, forbidden stack). Empty list otherwise.

## What the script does
- Horizon: 36 months. Gains and annual costs only run after `lead_time_months`.
- Each gain is weighted by its source: `PROVIDED` 1; `SOURCED` 0.9; `ESTIMATED` 0.6; `ASSUMPTION` 0.3. Costs are not weighted.
- Score out of 100: value 40 (full at a net return of 200% of costs), data 15, feasibility 15, adoption 10, compliance 10, innovation 10.
- `DROP`: a blocker, data or compliance rated 0 or 1, or an option that is not profitable even on its stated gains.
- `MEASURE FIRST`: profitable on the stated gains, but no longer once sources are weighted. The script gives the amount of annual gains to confirm by measurement. No architecture is written before that.
- `GO`: score of at least 65, less than half of the gains as `ASSUMPTION`, investment paid back within 24 months. Otherwise `CONDITIONAL`.

## Criteria scale
| Rating | `data` | `feasibility` | `adoption` | `compliance` | `innovation` |
|---|---|---|---|---|---|
| 0-1 | missing or no right to use | out of reach of the team and the stack | nobody asks for it | forbidden or indefensible | no advantage, copied within a month |
| 2-3 | exist, quality or access needs work | feasible with reinforcement or a new component | useful but changes habits | feasible with a heavy file | real gain, competitors can catch up |
| 4-5 | available, reliable, clear rights | stack in place, current team | requested, in a tool already used | known framework, limited risk | lasting advantage specific to the company |
