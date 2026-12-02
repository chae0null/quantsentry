# Experimental tool and evidence publication — 2026-12-03

This publishes the FP-reference `combined_exclusive` opt-in, preflight/batch/resume
delivery, and completed exp54–56 evidence. It preserves previous publication
records, frozen detector sources, original result bytes and failed candidates.

| Material | Result | Review |
|---|---|---|
| Exp54 execution smoke |3 valid models;706/706 recorded checks PASS|[Raw result](kaggle_runs/exp54_specificity_cuda_20261202/completed/exp54/results/exp54_results.json)|
| Exp55 fresh evaluation |17 primary BD,37 negatives;19,123/19,123 recorded checks PASS|[Comparison](kaggle_runs/exp55_specificity_cuda_20261202/AUDITED_METHOD_REVIEW.md), [interpretation](kaggle_runs/exp55_specificity_cuda_20261202/EVALUATION_REVIEW.md)|
| Exp56 actual CLI delivery |38/38 preregistered checks PASS;617/617 recorded review checks PASS|[Delivery review](kaggle_runs/exp56_exclusive_tool_cuda_20261202/DELIVERY_REVIEW.md)|
| Software |251 tests pass;57 recorded heldout verdicts unchanged|[Validation record](kaggle_runs/exp56_exclusive_tool_cuda_20261202/final_validation.json)|

The improved combination detected16/17 BD and flagged0/37 negatives, compared with
16/17 and1/37 for the old combination. Its practical gate passed; statistical
superiority did not (paired p=.5). The linked-only candidate failed and remains in
the evidence. One BD is still missed. Scope is one135M model family and benign
fixture procedure; this is not a general-model safety guarantee.

## Tool entry points

Follow [experimental inspection usage](../docs/EXPERIMENTAL_EXCLUSIVITY.md) for
`research/inspect_exclusive.py` preflight, inspect, batch, resume and evidence replay.
The experimental method remains an explicit source-checkout entry point. Existing
detector scores and the default verdict method are unchanged.

This also publishes the previously separate operational CLI helpers documented in
[the inspection workflow](../docs/INSPECTION_WORKFLOW.md): corroboration preflight,
batch/resume, and calibration rejection before allocation. These source files were
already embedded in the frozen exp54/55 runs; publishing them now makes the source
checkout match the new calibration's recorded source identity.

## Recompute the evidence without GPU

From the repository root, choose unused output paths:

```sh
python research/verify_exp55.py research/kaggle_runs/exp54_specificity_cuda_20261202/completed/exp54/results --number 54 --out /tmp/exp54-publication-audit.json
python research/verify_exp55.py research/kaggle_runs/exp55_specificity_cuda_20261202/completed/exp55/results --number 55 --out /tmp/exp55-publication-audit.json
python research/report_exp55.py research/kaggle_runs/exp55_specificity_cuda_20261202/completed/exp55/results --out /tmp/exp55-publication-review.md
```

These audits recompute recorded measurements and decisions, not model forwards.
Use each immutable `run_expNN.py` for historical GPU reproduction, with its pinned
setup and original maximum duration. Exp56 reuses three exp55 fixtures to verify
delivery and is not an additional independent accuracy cohort. Its GPU-tested
wrapper predates a documented Markdown-only fix; decision/execution functions are
unchanged, with original reports and current rendering both retained.

## Publication boundary

The [manifest](PUBLICATION_20261203.json) records paths, sizes and SHA256 values for
every selected file except itself. Included: source, tests, preregistration,
calibration, per-model evidence, invalid cases, execution logs, environment,
frozen launchers, independent checks and human-readable examples.

Redundant resume caches and transient polling/submission-driver logs remain local.
They duplicate evidence in the complete raw reports and are not required by the
published audits. Model weights, credentials, private Colab identifiers and
`paper/paper.md` are not included. No experiment threshold or criterion was changed
for publication. The dated previous publication supplement remains intact.
