# Extension software acceptance contract

Fixed before running the new extension tests, 2026-12-06 KST.

This is software/integration validation, not a prospective detection experiment.
No new weights, GPU measurements or performance-improvement claims are planned.
The example repetition method is a confound diagnostic, with default n=3 fixed
before public-evidence execution. Do not select n from outcomes.

Pass conditions:

1. A separate installed wheel registers and runs without modifying core sources.
2. Listing entry points does not import external plugins. Execution is explicit.
3. Plugins receive only allowlisted measurement fields, not arm, fixture IDs,
   canary labels, validity records, previous decisions or calibration labels.
4. The built-in anchor adapter reproduces the unchanged raw exp66 anchor score.
5. Missing data, malformed output, exceptions and timeouts never become negatives.
6. A method/configuration/source/runtime change cannot reuse another reference.
7. References retain failed scores in coverage; require clean>=1, >=4 each of
   normal_finetune/normal_projection/proj_new, and >=80% per-kind coverage.
8. Comparisons retain every planned case, matched BD/proj_new and clean, invalid
   cases and abstentions; report per-family conditional rates and all-valid bounds.
9. Public replay seals, 7,155 exp68 arithmetic checks and existing software tests
   remain valid. No frozen source/evidence or historical threshold is changed.
10. Fresh installed acceptance runs outside the checkout without torch or CUDA.

The public calibration/example cases are reused and cannot support independent
efficacy. Validity and lineage declarations remain researcher supplied. Hashes
detect content changes; they are not signatures or truth certificates. Installed
plugins are trusted local Python, and the subprocess is not a security sandbox.

## R1 correction registered after installed R0 failure

R0 failed at freezing the public roster: the Smol clean evaluation checkpoint is
identical to the calibration clean checkpoint. See `installed-methods-r0.json`.
Before rerunning: keep default overlap rejection. Add an explicit
`overlap_policy=retain_as_abstention` for retrospective roster accounting only.
Overlapping cases must never invoke either scorer or receive a negative verdict;
retain their planned and valid counts and mark them abstained. Test that the
scorer is not called for that case. All 22 original evaluation slots remain.
No scoring rule, n-gram parameter, reference threshold or validity label changes.
