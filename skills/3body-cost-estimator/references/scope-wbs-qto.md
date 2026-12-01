# Scope, WBS and QTO

## Basis before take-off

Record the estimate purpose, design stage, active revision, zone/level, work scope,
exclusions and measurement rules. Use level names proven in the documents;
informal user names may need to be matched to drawing elevations.
For conflicts between plan/detail/model, record the conflict, the chosen basis and its impact.
Do not state that one source is always more authoritative without the project context.

## WBS and identity

The WBS breaks down the work/results included in the scope. Method activities and the
execution sequence are mapped to the WBS, not forced into cost items one by one.
Depth follows the control purpose; avoid detail that does not help decisions.
Supporting work is considered when the method needs it: access, aids,
protection, testing, cleaning, or curing. Check the HSP coverage before adding cost.

Minimum register per entity:
- element: ID, zone/level, type, position, dimensions, revision/sheet, status;
- work: WBS, BOQ item, description, specification, unit, measurement rule;
- analysis: analysis ID/version, output unit and scope;
- resource: ID, category, specification, unit and price version.

Do not form IDs from row order, which changes when a table is sorted.
One item can summarize many elements and one element can produce
several works; store that relationship explicitly.

## Calculation

Determine gross, deductions and result per element before aggregation when detailed data is available.
Concrete, formwork, reinforcement, finishing and MEP have different measurement rules.
Do not use projected area for every kind of work.
Where elements meet, set the ownership of the volume and avoid double overlap.
For voids/openings, check the deduction rule according to the measurement basis.
Formwork is counted from the contact faces that actually need a mold under the method.
Reinforcement follows the applicable diameter, length and detail/zone; the number of labels
on a plan is not automatically the same as the number of bars or physical segments.
For architecture/MEP, use units, route length, components, connections and accessories
according to the system already determined; do not copy structural rules to everything.

The BOQ aggregates quantities by the same unit, spec and scope.
Do not use price to determine dimensions or change volume to fit a budget.
Assumed values must have assumption status, not be claimed as detail read from drawings.

## Net, consumption and purchase

Installed QTO is not the same as purchase. Consumption may include waste;
formwork stock can be reused; bar purchase is affected by the cutting pattern.
Dividing total weight by bar weight gives an equivalent/minimum,
not automatically a BBS (bar bending schedule) or a cutting optimization that is workable.
Equipment quantity is an inventory need; unit-duration is the basis of rental.

Set the internal precision and the rounding point. Follow 3 decimals if requested;
for physical objects, whole-unit purchase decisions still use the proper unit rounding.
Do not round small coefficients or length inputs earlier without a reason.

## Staged estimates and revisions

At concept stage, choose parameters that suit the object being estimated and explain the basis
and range. Do not demand an ID for every element that has not been designed.
As the design develops, replace the related allowance with a detailed take-off; do not stack both.
On a revision, trace element -> work -> analysis/price -> RAB -> affected documents.
Evaluate design changes on request without requiring the old RAB.
