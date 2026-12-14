# Challenger calibration

Four invented cases to set the severity. They describe no real company and are not quoted in a critique.

## The rule
A label is judged on what carries the figure, not on the fact that the solution does not exist yet.
- `ESTIMATED` holds if the calculation is shown, starts from `[PROVIDED]` or `[SOURCED]` figures, and the performance rate used is the low end of a justified range (source cited, or a comparable measurement in the profile).
- `ASSUMPTION` applies if the calculation is missing, or if the gain depends on a rate that nothing supports.
- Between the two, **split the line** rather than downgrading all of it: a floor part as `ESTIMATED`, the rest as `ASSUMPTION`. The sum of the two lines never exceeds the original gain.

Downgrading everything to `ASSUMPTION` on principle is a severity error, just like letting everything through.

## Case 1: split
Option: a classifier that routes 60% of 100,000 requests a year, 3 minutes per request `[PROVIDED]`, €30 an hour `[PROVIDED]`: €90,000 `ESTIMATED`. The 60% rate comes from a cited vendor case study, measured in another sector.
- Too severe: €90,000 `ASSUMPTION`, "rate never measured here".
- Too lenient: €90,000 `ESTIMATED` unchanged.
- Fair: €45,000 `ESTIMATED` (floor at 30%, the share that simple rules already handle according to the framing) and €45,000 `ASSUMPTION` (the remainder up to 60%). Test: reread 500 requests.

## Case 2: keep
Option: remove 2,000 hours a year of re-keying `[PROVIDED]` at €35 an hour `[PROVIDED]`, with an automatic export already in service in another team of the profile: €70,000 `ESTIMATED`.
- Fair: unchanged. The calculation is shown, the inputs are provided, the technique is already in place. Only check that the re-keying disappears entirely; otherwise lower the amount, not the label.

## Case 3: downgrade
Option: a generative agent that "cuts complaints by 40%", €200,000 `ESTIMATED`, with no calculation and no source.
- Fair: €200,000 `ASSUMPTION`. No calculation, no range, no comparable: nothing to split.

## Case 4: costs and ratings
A forgotten cost is added with an order of magnitude justified in one line, labelled `ESTIMATED`. Do not add a cost already counted under another label. A criterion rating drops by only one point per defect found in the text, and the critique names that defect.

## Check before writing
If the three options end with more than 80% of gains as `ASSUMPTION`, reread each downgraded line: can a defensible floor be isolated? If so, split. If not, write it in `critique.md` in one sentence per option.
