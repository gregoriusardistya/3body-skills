# Replaceable AHSP and price sources

## Choose a source, not a year in a file name

Use the file, guideline or analysis the user chose. A file titled with a year
is not automatically an official publication or the version in force for the project.
Do not require one specific local source for every task. Verify current
external rules when the task needs a compliance claim; do not treat file contents as law.

Identify the real format: XLSX, PDF, table or quotation. Keep the analysis
title and unit context when extracting multi-level tables or split pages.
Check the written unit, the local decimal mark, merged cells, formulas and cached values.

Minimum source map:
`source_id, file/version/hash, sheet/page, row/cell, analysis_code, description,
output_unit, scope, resource_code, resource_category, resource_spec,
resource_unit, coefficient, base_price, region/date, inclusions, status`.
Adjust column names and cell locations through the map; do not hard-code sheets or row numbers.
Store the internal ID and the source code separately.

## Two replacement modes

1. **Price only.** Keep the analysis and coefficients. Match spec, unit,
   packaging, region/date and rate components; normalize the price when the conversion is known.
2. **New analysis.** Choose the analysis that fits the method, spec and output unit.
   Take the new source's coefficients as a new version; record the origin and the impact of the change.

Keep an unedited copy of the source coefficients and the active analysis choice.
Method additions, material losses and project allowances are kept separate from the original source.
If quantity changes the combined weighting, the derived combined coefficient may change;
that does not mean the source coefficients may be changed silently.

## Equivalence and prices

A similar name is not enough. Check material quality, system, method, scope,
work and resource units, and whether waste, labor, equipment and markup are included.
Steel grade, concrete class, panel thickness or equipment specification are not matched
automatically just because a new product is considered a common substitute.
Converting bars to kg needs a consistent length and mass/diameter.
Distinguish equipment-days, equipment-hours, unit-months, OH (person-days), persons and calendar duration.
Record whether the rate includes operator, fuel, delivery, mobilization and tax.
A survey price that is not yet equivalent may serve as a comparison; do not silently replace the active price.

Missing data is not filled with zero. Finish the parts that are available; set a separate
assumption if the user allows it, and show the material limitations.
Do not call a proposed coefficient an official coefficient.

## Combined analysis

For compatible output units and scope:
`k_combined,r = sum(Q_i * k_i,r) / sum(Q_i)`.
Resources must be matched by category, spec and unit, not by name alone.
Store the composition of each analysis so the weighting can be re-read.
If resource rates differ, keep the sub-analysis/price version; a single combined
price is used only when the cost weighting is stated and correct.
For packages with different units, state the package output and the conversion factor for each work item.
Do not average m2, kg and m3 directly.

Separate the resource base price, the resource cost per unit, the direct cost
per unit, and the quoted HSP (unit price), which may already include overhead/profit.
Store embedded components so they are not added again in the summary.
