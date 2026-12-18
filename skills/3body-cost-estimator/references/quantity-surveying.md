# Quantity surveyor • design, time and cost

Apply the parts that change the decision. Match the project language and measurement rules.
Use the cost snapshot contract for RAB. The optional scenario file below is a separate view.

## Audit the measurement first

1. Freeze the comparison boundary (revision, mass, floor, WBS, units, quantity basis, price date,
   location, currency scale, exclusions). Carry unchanged scope once in each option.
2. For each changed line keep drawing/detail and revision, element IDs, rule, working dimensions,
   unrounded measured quantity, BOQ quantity, residual and reason. Distinguish model objects from
   physical units. At beam/slab intersections assign the overlap once. Compare exposed contact area
   with contact area, not gross plan area. Report unresolved residuals and which basis was priced.
3. Convert net installed quantities to stock lengths, sheets or packs using cut layout, bearings,
   overlap and reuse. An area ratio is a lower bound before detailing. A model bounding box is a
   spatial screen, not a bar cutting length. An average mass is not a maximum lifting load.
4. Map quantity × AHSP coefficient to each trade in OH (person-days). Preserve source rows,
   including supervision. Show original, retained, moved and added work. Moving fraction f of
   original work W leaves (1−f)W on site and adds fW × (1+handling factor) at the assembly station.
   The net increment is only the handling allowance. Round days per activity after dividing by crew.

## Choose a buildable alternative

Use the brief's categories. Useful prompts when absent: geometry and repetition, structural system
and sequence, materials and supply, detailing and assembly, space and access. For each record
existing condition → delay mechanism → drawing change → activity effect → remaining uncertainty.
Do not count the same saving under multiple criteria. Isolate a method-only or crew-only comparator.

- Trace vehicle approach → unloading → staging → horizontal and vertical transfer → final position.
  Check turning envelope, clear widths and heights, levels, obstructions, legal work windows,
  neighbors, equipment footprint and support, reach, weather and exclusion zones. Distinguish the
  finished plan from access during construction. A rental line does not prove feasibility.
- Screen by type and longest/heaviest unit. Recompute eligible OH after excluding infeasible units.
  If C workers have D available days, minimum work to move = max(0, W−C×D). Divide by eligible OH,
  not total OH, to test feasibility. If eligible OH is zero and work must move, reject that scenario.
  Check available fabrication time, movement and installation separately. Defer lifting and
  temporary works approval to the competent designer. Provide a fallback and its price/time impact.
- Compare A/B at fixed crew first, then at fixed deadline when relevant. Recalculate all predecessors
  for each crew. Report critical handoffs, start/finish days, peak headcount and peak intervals.
  A parallel branch saves only the reduction of the longest path. Re-run with sequential work if
  zones conflict. Keep waiting periods, inspection holds and procurement lead times explicit.
- Direct B = direct A − actually avoided cost + new costs. For a premium on steel, isolate steel
  from the installed rate. Separate labor, consumables, rental hours, minimum hire, mobilization,
  extra trips, standby and offloading. Check inclusions before adding them. Show assumptions on
  retained cost separately from a component-specific saving. Break-even fraction = new costs /
  eligible avoided cost, only for a positive denominator. Over 100% means parity is impossible
  within that pool. Show actual extra cost to erase savings, then consistent contingency and tax.
- State which evidence could reverse the choice. Example tests: one more sheet, another billed
  shift, reduced output, fewer eligible units, serial installation, delivery blocked. Reconcile
  WBS, revised BOQ, schedule, workbook and presentation from the same scenario IDs.

## Optional arithmetic check

From this skill directory run:
`python -B scripts/compare_options.py tests/fixtures/options.json --output comparison.json`.
Replace the fixture path with your own input. The example compresses earlier work into a
zero-crew offset. Its peaks describe the declared installation window only. Use full activities
for whole-project conclusions. Keep project data outside the skill.

- Input JSON: schema_version 1, optional positive integer target_days, options array with baseline
  first. Each has unique id, matching scope and currency (include scale), source_ref pointing to
  the input register, checks, activities and costs. Use pass, unknown or fail for each of access,
  supply and design. A failed check blocks that option. An unknown makes it conditional. Meeting
  the deadline is a separate result. Never translate an unchecked condition into pass.
- Activities have unique id, integer crew, either positive oh or fixed integer days, optional
  after (predecessor IDs), optional exclusive (one shared zone or resource ID). Fixed days can
  reserve workers or use crew 0 for a wait. For measured care inside a fixed window use fixed_oh
  (at most days × crew) once. Split active work from passive cure when concurrency changes. Use explicit
  milestones or split activities for overlaps. Day 1 starts the network. Finish-to-start links
  join at the latest finish. A shared exclusive ID rejects overlapping intervals. Add dependencies
  for a serial alternative. No automatic resource leveling, calendar or capacity verification.
- Costs are complete direct lines with id, quantity, unit and rate in the same currency scale.
  Use reconciled item totals as lots or their components, never both. Keep billed hours explicit
  and update them when changing crew. Check direct against the reconciled estimate. Distinct cost
  IDs cannot detect overlapping scope. A missing quotation stays in the risk register.
- Outputs include start/finish, explicit_oh including fixed_oh, peak days (inclusive),
  delta_days and delta_direct (option minus baseline) and extra_cost_to_parity. Decimal values are
  strings. Exit 2 indicates invalid input. The checker verifies arithmetic, not drawings or rates.

Further reading when available: Holm & Schaufelberger, Construction Cost Estimating (2021),
ch. 5 and 17 for site logistics and general conditions. Staib et al., Components and Systems
(2008), part B on transport and assembly. Haugan, Project Management Fundamentals (2006),
pp. 64–65 for network logic. Verify the edition before citing pages in a project.
