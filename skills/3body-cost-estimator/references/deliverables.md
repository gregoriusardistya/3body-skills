# Deliverables as needed

## Choosing the medium

Prefer the output the user asked for. Do not automatically produce a whole
workbook, model and presentation for a scope question or a simple concept estimate.
If a related format-authoring skill/tool is available, use it for file mechanics
and visual checks. The workflow can still be explained without such a tool.

## Spreadsheet

One workbook can hold the calculation stages, with zones/masses as groups
or sheets as needed. Do not lock in the split into masses or the floor names.
Structures to choose from: scope/specification, WBS, element register, QTO, BOQ,
base prices, AHSP, resource needs, RAB for materials/labor/equipment, summary and cost additions.
Add a comparison only when requested; the original RAB is not a prerequisite.
Merge simple sheets so they do not become repetitive tabs that are hard to use.

Keep the main table compact: identity/description, relevant spec, unit, quantity,
coefficient when needed, unit price, cost amount and subtotal.
Distinguish the resource coefficient per work unit from the total project need.
Put origin, assumptions, version and verification limits in their own supporting register.
Do not drop permanent provenance when simplifying the display.
Keep existing formulas, references, numbers and formats unless a change is requested.
Use formulas for relationships that must stay up to date, not copied numbers that silently break.

## Model and measurement drawings

State the model type: type gallery, measurement example, assembly, QTO model or fabrication.
A visual category model must not be claimed complete in count or position.
Check mass/zone, position, scale, unit, elevation, section and openings against the drawings.
Classify assumed geometry, node overlap and the cut limits of the scope.
A light render model can be simple geometry with tidy layers/identity.
Fabrication detail needs complete joints, tolerances and its own approval limits.

Use consistent IDs and colors across geometry, legend and table cells, not just text color.
A measurement example shows dimensions, units, equations and results suited to its object.
A keyplan highlights the location of the element/work; a plan without highlighting does not yet answer location.
Do not alter working drawings using visual generation that can shift the geometry.
The number of examples/meshes and render images is not automatically a net volume or a purchase.

## Presentation

Use the user's template, header/footer, chapter hierarchy and table sizes.
Test a few representative pages before duplicating the layout across the whole deck.
The flow follows the purpose and the meeting notes. Link design, WBS/method, QTO simulation,
BOQ, price analysis and RAB; the order of presentation may differ from the order of computation.
For several zones, keep the order consistent in every sub-section if requested.
Avoid tables that are too dense or too large; split them by information function.
Key numbers must match the active workbook/dataset. Detailed audit notes need not
cover the calculation pages, but the status of material assumptions stays visible.

## Final and archive

Set the dataset version and a manifest of file function, origin, size and checksum when relevant.
Distinguish copy integrity verification from an audit of content consistency across outputs.
Inventory symlinks/junctions/reparse points before directory operations; do not
traverse or move shared runtime contents outside the project through links.
Copy/move only the requested scope, verify the absolute target before moving,
and record the location mapping. Keep source/progress files so they can be restored.
Report the actual checks performed and the work that is still unverified.
