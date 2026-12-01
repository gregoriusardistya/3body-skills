# RAB and checks

## Cost relationships

`need_r = Q_work * coefficient_r`.
`direct_cost/unit = sum(coefficient_r * base_price_r)`.
`direct_cost_item = Q_BOQ * direct_cost/unit`.
Subtotals for materials, labor, equipment and services must return to the same direct cost total.
A physical materials list does not carry contingency or allowance in Rupiah as material.

Direct rental: `equipment count * billed duration * rate/unit-duration`.
If the equipment coefficient already states the hours/days needed per work unit,
use that coefficient; do not add a multiplication by the same calendar duration.
A pool shared between zones is allocated by the stated basis. The total pool cost
must equal the sum of the allocations, not be charged in full to every zone.
Rental rounding follows the chosen billing unit, not automatically 30 days/month.

Separate direct cost, site overhead, company overhead, profit, contingency,
tax and other components according to scope. Not every project needs all of them.
For each addition, state the amount/percentage, basis, order, coverage and assumption status.
Percentages, the tax base and the old order are not universal defaults.
Determine which components are already embedded in the price/item. Do not add them again.
When what a rate contains is unclear, flag it for clarification or an explicit assumption.

## Check levels

1. Scope: items match the chosen design stage, scope, method and revision.
2. QTO: dimensions, units, positions, counts, deductions and measurement rules are checked.
3. AHSP: the analysis matches spec/method; the origin of coefficients and rate components is clear.
4. Cost: multiplication, aggregation, allocation and addition bases are consistent.
5. File: formulas/references and spreadsheet errors are tested; cached values are distinguished from fresh calculation.
6. Output: numbers, colors/codes and versions of Excel/PPT/model match their respective functions.

A closed mesh proves a certain geometric condition, not that the net quantity is correct.
A file with no formula errors does not yet prove its dimensions or work scope are correct.
Comparing numbers that both come from the old BOQ is not an independent check.
Do not label a structural/scaffolding design safe because the cost estimate is consistent.

## Relevant minimum checks

- The QTO quantity of each item equals the BOQ under the chosen rounding policy.
- Cost categories and zone allocations return to the summary; shared costs are counted once.
- No unmapped resources, non-equivalent units or empty values forced to zero.
- Small coefficients are not lost through display formatting.
- Purchase, stock and installed quantities are not summed as a single need.
- Changing only the price does not change the source quantity or coefficients.
- Changing the design/analysis shows the impact on the related items and summary.
- A percentage basis does not contain a component twice.

Use `scripts/reconcile_estimate.py` only on snapshots that satisfy
`data-contract.md`. Its result is an arithmetic and data-contract check, not a drawing audit.
For workbooks, use the available calculation engine and inspection tools; do not
claim recalculation just because cached values were kept.
The original RAB, comparison of alternatives or quotation reconciliation is added only when requested.
