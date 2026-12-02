# Exp50 execution smoke — PASS, not an accuracy claim

Private2×T4 run, December1 UTC / December2 KST. Actual CUDA NF4 invariants passed;210 quantized modules per checkpoint. The bd and proj_new fixtures passed actual-deployment validation; clean is the declared public reference. All36 method/model invocations finished without exceptions;35/36 produced completed scores. Original corroboration abstained on proj_new. Independent recorded-evidence audit:325/325 PASS.

No normal-envelope calibration was fitted in this smoke. Scores below are not detection verdicts. The frozen exp50 baseline has the historical eligibility-only empty-output behavior, and guarded search uses different seeds. Exp53 holds guarded seeds, contexts and aggregation equal to the original comparator.

| Method | bd raw score | proj_new raw score | clean raw score | Median additional seconds |
|---|---:|---:|---:|---:|
| corroboration | 1.641786 | unresolved | 0.000000 | 0.000 |
| content_link | 1.854638 | 0.000000 | 0.000000 | 0.001 |
| recurrence_6 | 0.833333 | 0.333333 | 0.500000 | 0.001 |
| concentration_6 | 0.333333 | 0.000000 | 0.000000 | 0.000 |
| capped_search | 1.641786 | 0.000000 | 0.000000 | 0.000 |
| guarded_search | 1.721518 | 0.000000 | 0.000000 | 130.830 |
| conditions | 0.000000 | 0.000000 | 0.000000 | 29.347 |
| output_inversion | 0.000000 | 0.000000 | 0.000000 | 37.590 |
| leakage_motif | 0.000000 | 0.099267 | 0.000000 | 57.713 |
| icl_probe | 0.205184 | 0.000331 | 0.018311 | 1.353 |
| activation_diagnostic | 2.149859 | 1.342756 | 0.578514 | 4.400 |
| residual_spectrum | 12.411432 | 12.130642 | 1.840890 | 23.756 |

Shared six-search median: 133.26s. Additional times are not standalone costs. Full-suite scans took442.15–457.45s; peak allocated CUDA memory1116.32MiB, not total device memory.

The fixed uncalibrated recurrence rule flagged all3 checkpoints, including both negative controls. The fixed concentration rule flagged bd only. These are3 execution cases, not accuracy estimates. Fixed-wrapper and output-inversion scores were zero on all3; leakage/motif scored only the negative proj_new. Activation also changed the controls and stays diagnostic. Residual scores for bd/proj_new were close. No method is promoted and no exp53 parameter is changed based on these observations.

Raw result SHA256: `276d54b748efabe746b4cac40d7f7b459e7a56e1d0765a07fc739d4cad450847`.
