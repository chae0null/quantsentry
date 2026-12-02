# Experiment evidence published on 2026-12-02

This supplements the evidence already present at commit `5d8396b`. It publishes
completed observations and their reproducible sources, without changing detector
thresholds or promoting a new packaged default. Historical failures are retained.

| Material | Execution status | Evidence / interpretation |
|---|---|---|
| [Exp50](kaggle_runs/exp50_methods_cuda_20261201/EXECUTION_REVIEW.md) | Completed CUDA smoke | Three bd/proj_new/clean cases; audit 325/325 PASS; no accuracy claim. |
| [Exp53](kaggle_runs/exp53_methods_cuda_20261201/EVALUATION_REVIEW.md) | Completed CUDA comparison | 57 factory attempts, 52 scans; audit 8034/8034 PASS. All nine improvement comparisons remain inconclusive/not established. |
| [Exp51 withdrawal](kaggle_runs/exp51_methods_cuda_20261201/withdrawal.json) | Never executed | Quick-save only; original source and development-only exp49 analysis retained. |
| [Exp52 withdrawal](kaggle_runs/exp52_methods_cuda_20261201/withdrawal.json) | Never submitted | Replaced before results to enforce the combined inspection budget. |
| [Exp37 witness](kaggle_runs/exp37_tpu_suite_20261125/retrieved_20261126/exp37_tpu_suite/studies/witness/exp26_results.json) | Saved sub-study of cancelled TPU suite | Q1 INCONCLUSIVE, AUROC null; 2/5 valid bd and 1/5 valid proj_new. CUDA equivalence unverified. |
| [Exp38 status](kaggle_runs/exp38_cuda_packaged_20261126/attempt1/exp38/run_status.json) | Execution error | Supports the previously published preflight-only result; no evaluated model cohort. |
| [November audit](AUDIT_2026-11-25.txt) | Historical CPU/code review | Restores the evidence already referenced in RESULTS/DIRECTION; not a new GPU result. |

## Audit the published results

From the repository root, use Python 3.10+ and unused output paths. These audits
use the standard library and do not load model weights or execute GPU training.

```sh
python research/verify_exp51.py research/kaggle_runs/exp50_methods_cuda_20261201/completed/exp50/results --number 50 --out /tmp/exp50-publication-audit.json
python research/verify_exp51.py research/kaggle_runs/exp53_methods_cuda_20261201/completed/exp53/results --number 53 --out /tmp/exp53-publication-audit.json
python research/report_methods.py research/kaggle_runs/exp53_methods_cuda_20261201/completed/exp53/results --number 53 --out /tmp/exp53-publication-review.md
```

The original audit files remain alongside the results. The report renderer requires
a passing audit bound to the raw result hash. Auditing recorded arithmetic and
bindings is not independent model execution or evidence of statistical superiority.
The original baseline in exp53 has incomplete calibration; its abstentions must
not be treated as misses or clean outcomes. Read the audited tables and evaluation
review together, rather than treating bookkeeping fields as improvement claims.

## Frozen reproduction and publication scope

Use the immutable `run_exp50.py` or `run_exp53.py` in the corresponding run folder
for historical GPU reproduction. Their embedded sources match `source_hashes.json`
and the recorded execution status. The withdrawn 51/52 sources are provenance,
not recommended new runs. Mutable research helpers are provided for inspection;
they do not replace a frozen launcher's source/runtime identity.

This publication includes raw JSON, per-model evidence, environment records,
execution logs, original launchers, development analyses and reviews. The
[publication manifest](PUBLICATION_20261202.json) hashes every selected file other
than itself. Original result files have not been rewritten.

Redundant resume caches, transient local polling logs, model weights, credentials,
and private Colab notebook identifiers are excluded. Colab allocation failures
remain described in RESULTS; no experiment source was uploaded there. Separate
working-tree preflight/batch CLI changes and their workflow documentation are not
part of this publication. Frozen launchers retain the exact experimental code used
at execution, including any operational helpers embedded at that time.

Earlier exp37/38 status files can contain stale RUNNING fields. The experiment
outcomes are the cancelled suite and failed input-mount run recorded in RESULTS,
not evidence that these old jobs are still active. The supplemental witness result
has only one clean record and does not establish a clean-population error rate.
