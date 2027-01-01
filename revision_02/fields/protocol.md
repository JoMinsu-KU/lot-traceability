# Post-review inspection and component records audit

R1 estimates and the R1 review are available before this verification. These are controlled removals with expected outcomes, not an independent field sample. The unit is a distinct board on the Bitron line and a distinct assembly record at CiP.

## PCB inspection

For each published split, verify both AOI archives against the SHA-256 checksums in revision_01/protocols/pcb_inputs.json. Treat NA as a literal repair code. Use only the original operator calls to define the scoring labels and generate aggregate counts of Bad calls. Keep all original alerts, including repeated locations. Verify that panels do not overlap between splits.

Generate one aggregate roster containing only panel P, board number F, component designator C and the number of AOI alerts per PFC. Generate a separate table containing only P, C and the Bad count per PC, with absent keys interpreted as zero. Other prespecified export keys are PFC, PF and P. The counts are the only link between tables at the retained key level. Serialize each table in sorted group-key order without source order, any unique row identifier, any alternate joining columns, per-alert labels, machine, pin, AOI code or an index. Compare against independently shuffled inputs. Allow every assignment of the stated number of positive decisions to alerts within a key. Count possible and required boards once each. Cross-check direct per-board bounds against explicit choices for small groups. Confirm that no true board falls outside the possible set and that required boards are in the reference.

Control for leakage by withholding OperatorLabel and retaining the board key with RepairLabel on each alert. Predict Good for NA and Bad otherwise. Tabulate all original operator and repair labels, row errors and conditional identification of boards from repair availability. This control is deliberately separate from the blinded inference.

## Cylinder assembly

Download the assembly and anomaly CSVs from the pinned CiP acquisition commit. Validate digests against revision_01/ocel/source_audit.json. Check uniqueness, cross-match coverage by class and both unmatched and matched counts. Use the intersection as the joint inquiry. Redact original row order and other joins, grouping only by retained digits. Compare all 15 choices of four digits, the three-, five- and six-digit prefixes and 1234 without reworked assemblies. Count a group as possible if touched by any tag and required if wholly tagged. Check that matched tags are included in the possible union. The nominal benchmark cohort is not the denominator.

## Artifacts

Keep aggregate tables with no individual identifiers. Retain only the sizes and SHA-256 digests of in-memory exports. Record input digests and source links, software and output hashes. The runner may use a local PHME_DATA cache or fetch the two public AOI ZIPs in memory. No raw files will be copied to this directory.
