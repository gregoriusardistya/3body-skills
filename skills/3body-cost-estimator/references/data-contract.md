# Cost-check snapshot contract

The helper `scripts/reconcile_estimate.py` uses the Python standard library.
The JSON input is already normalized by the file reader; it is not a universal XLSX/PDF adapter.
Change sheet/column locations in the source mapping, not in this calculation helper.

## Input fields

- `schema_version`: 1; `dataset_id`, `currency`: non-empty strings.
- `resources`: unique list of `id`, `category`, `unit`, `price`, `source_ref`, `included_additions`.
  Categories: `material`, `labor`, `equipment`, `service`, `allowance`.
  `included_additions` is the list of cost kinds already embedded, for example
  `overhead` or `profit`; `[]` only if their absence is known or explicitly assumed in the project basis.
- `analyses`: unique list of `id`, output `unit`, `source_ref`, `included_additions`,
  and `lines`. Each line: `resource_id`, the resource `unit`, `coefficient`.
- `items`: unique list of `id`, `zone`, `analysis_id`, output `unit`, `quantity`.
- `rentals`: optional list of `id`, `zone`, `resource_id`, `count`, `duration`, `duration_unit`.
  A directly rented resource must be in the equipment category and have the literal unit
  `unit*<duration_unit>`, for example `unit*day` or `unit*month` after normalization.
- `adjustments`: optional list of `id`, `kind`, fractional `rate`, and `basis` as a list of IDs.
  `basis` may contain `direct` and the IDs of adjustments already computed earlier.
  Kinds: `overhead`, `profit`, `contingency`, `tax`, `other`.

All numeric values are explicit, finite and non-negative. Use decimal strings
with a dot and no thousands separator, for example `"0.00008"` or `"150000"`.
Empty values, NaN, infinity and booleans are rejected; an explicit zero is not a substitute for missing data.
Units must be identical after normalization; the helper does not guess conversions or specification equivalence.
Items and rentals may each be empty on their own, but the snapshot must have a cost scope.

`source_ref` is the key to a provenance register or a source location, not a label
that proves the source is official. The detailed register outside the snapshot still keeps
the file/version/hash, cell/page, spec, method and assumption status.

A complete example input is in `../tests/fixtures/basic.json`; the numbers are test data only,
not recommended project rates or coefficients.

## Behavior and limits

An item uses quantity x coefficient x price. A direct rental uses count x duration x price,
with no extra multiplication by the BOQ volume. An adjustment uses rate x the sum of its explicit basis.
The helper keeps Decimal values without automatic rounding of money/coefficients;
numeric results are written as decimal strings. The output rounding policy is set by the project.

If a kind of addition is already embedded in one of the rates/analyses,
a global addition of the same kind is rejected. For a partial or item-specific basis,
use a separate analysis that has already been reconciled; this helper supports only a global basis.
The value `direct` means the sum of items before global additions; if prices contain
markup, that value is not a pure direct cost. The output reports `embedded_additions`.

The output includes the detail of needs and cost per item, category and zone, rental cost,
the subtotal before additions, the adjustment basis/value and the final total.
The helper does not validate quantities against drawings, missed resource types,
scope completeness, productivity reasonableness or cost overlap that is not flagged.
The helper does not change coefficients, optimize bars, check tax or
build a combined AHSP. Those methods are checked before normalization.

The CLI returns exit code 2 when the contract/calculation is invalid and writes a JSON error.
Tests: `python -m unittest discover -s tests -p "test_*.py" -v` from the skill folder.

## Portable exchange
Both CLI tools accept --portable. This rejects common drive, home, absolute path, network
share and email patterns in decoded JSON fields before writing. Use document IDs and sheet
or row references. Keep any local ID-to-file mapping outside shared deliverables.
This is a heuristic. Review free text for names, addresses, confidential rates and other
identifiers. Default mode preserves source references. Inputs with duplicate JSON keys are
invalid. A failed check leaves any previous output stale. Check exit status before use.
