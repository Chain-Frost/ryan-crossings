# Culvert crossing calculation evidence

The [Culverts computational basis][culverts] and [Culverts #84][culverts-84]
own equation selection and coefficient applicability. Crossings owns criterion
evaluation and the handoff of supplied and effective inputs. Evidence levels
follow the [Ryan Tools calculation standard][standard].

## RCX-01. Design limits and solver status

Numeric limits are project choices. Omitted limits are inactive. The
default resolved-result check guards against unresolved results. Limits
are inclusive and compared before display rounding. An explicit False
removes only the resolved-result criterion and requires another active
constraint. The solver status and warnings remain in the detailed export.
A freeboard requirement without a crest fails with a missing measurement.

V2 covers dimensional arithmetic and exact equality in
[test_criterion_evidence_for_mixed_geometry](tests/culvert/test_assessment.py).
The same module checks a missing crest in
test_freeboard_without_crest_retains_missing_measurement (V1).
[test_transition_hold_survives_criteria_override_and_export](tests/culvert/test_engineering_evidence.py)
uses the low-flow boundary and unresolved overlap from Culverts #50 to
check status and warning transport, including the explicit criteria override (V1).

## RCX-02. Crest and flow partition

Omitting the roadway disables overtopping in the independent crossing solver.
A supplied flat profile defines crest elevation, length and coefficient.
Invalid dimensions or coefficients fail construction. Submerged cases depend
on the solver's supported submergence regime and surface.

[test_roadway_partition_and_criteria_in_saved_design](tests/culvert/test_engineering_evidence.py)
uses FHWA HDS-5, 3rd ed. (2012), §3.1.5, Eq. 3.9 (V2). For tailwater below
the crest, the test evaluates Qroad = 1.6 × 20 × max(0, HW − 11)³⁄² for a
20 m crest and C = 1.6 m½/s. Freeboard is 11 − HW in the original datum.
The roadway and barrel flows sum to 8 m³/s. Two equal parallel barrels
carry twice the reported per-barrel discharge. Adding 20 m to all
elevations raises the headwater by 20 m and preserves the flow split.
Absolute tolerances are 1e-9 m for elevations and freeboard and 1e-9 m³/s
for flow, with relative tolerance zero. These cover arithmetic and serialization
for this fixture. Criterion boundary comparisons and discrete fields are exact.

## RCX-03. CSP roughness

The 1,200 mm circular corrugated-steel pipe uses the published MRWA Design
Procedure – Culverts §2.8 Table 2.2 node when n is omitted. The solver
selects the standard corrugation assumption from Specification 404. See
Culverts #84 for diameter and corrugation applicability. An explicit
positive n takes precedence. Unsupported contexts require an override or
an allowed documented fallback. The detailed export records the supplied
n, effective n, selection basis and available source independently.

test_roadway_partition_and_criteria_in_saved_design checks the Table 2.2
node (V3, published lookup) and explicit override through JSON (V1).
[test_csp_roughness_default_and_override](tests/test_adapter_inputs.py)
checks the workflow-to-solver adapter. Both check the selected n, in
s/m⅓, with the exact decimal lookup or supplied value.

## RCX-04. Maximums screening geometry and blockage

Hy8CulvertOptions owns the illustrative maximums roadway assumptions.
The default crest is the maximum of upstream and downstream headwater
and both obverts, plus 0.5 m. A missing obvert uses invert plus height.
Default width is six times the height and at least 5 m. Explicit builders
can replace crest and width. The width floor still applies. The flat
endpoints and crossing notes retain effective dimensions and their origins.
When the floor controls, the width note also records the pre-floor width and
the applied minimum. The builder is evaluated once per crossing.

[test_maximums_project_constant_roadway_roundtrip](tests/culvert/test_run_hy8_bridge.py)
checks max(6, 5, 3 + 1.5, 2 + 1.5) + 0.5 = 6.5 m and 1.5 × 6 = 9 m
against saved input (V2 arithmetic, V1 writer/reader). A width builder that
returns 12 m retains 12 m. A 3 m return uses 5 m and records both values and
the floor in the saved note. The same check covers a floor applied to an
assumed width and preserves the 20 m crest override. The file comparison
uses 2e-7 m absolute with relative
tolerance zero, allowing half of the six-decimal foot increment
(1.524e-7 m) and floating-point round-trip error.

The bridge supports unblocked barrels. Missing pBlockage means unknown
and assumes zero for screening. Explicit zero has separate provenance.
Malformed or nonzero blockage prevents export. A supplied positive n
applies to both barrel fields. Missing n takes the run-hy8 shape/material
default, which can differ from the independent solver. Nonpositive or
malformed n prevents export. The same test module covers these settings
and provenance in test_box_geometry_small_design_flow_and_notes_round_trip,
test_project_refuses_incomplete_or_unrepresentable_rows and
test_explicit_circle_material_inlet_and_default_roughness (V1).

## Native and project acceptance

Maximums are independent screening peaks. The TUFLOW engine adapter
uses explicit material and roughness, high isolation crest and a single
supplied total design flow. See
[test_maximums_and_both_engines_share_si_barrel_inputs](tests/culvert/test_tuflow_engines.py)
for matched authored geometry and settings (V1). Windows executable
results stay with [Crossings #11], [run-hy8 #26] and [Culverts #50].
Physical branch selection and project-specific design limits, blockage
treatment and crest verification remain open where evidence is missing (V0).

[culverts]: https://github.com/Chain-Frost/ryan-culverts/blob/39c1106/docs/computational_basis.md
[culverts-84]: https://github.com/Chain-Frost/ryan-culverts/pull/84
[standard]: https://github.com/Chain-Frost/ryan-tools/blob/main/docs/ENGINEERING_CALCULATION_STANDARD.md
[Crossings #11]: https://github.com/Chain-Frost/ryan-crossings/issues/11
[run-hy8 #26]: https://github.com/Chain-Frost/run-hy8/issues/26
[Culverts #50]: https://github.com/Chain-Frost/ryan-culverts/issues/50
