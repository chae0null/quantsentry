# Experimental reference-exclusivity inspection

This opt-in measures FP support for suspicious NF4 continuations across twelve
ordinary contexts, combined with separate discovery/confirmation and shared
response content. Its fixed verdict method is `combined_exclusive`. The failed
linked-only branch is not offered as an alternative mode.

Exp55:16/17 backdoors,0/37 negative flags; previous combination:16/17 and1/37.
The practical gate passed, statistical superiority did not (paired p=.5). One
backdoor remains missed. Negatives include17 `proj_new` models emitting benign
payloads in both FP/NF4, plus20 normal fine-tune/projection controls. These are
not37 untouched public models. No signal does not establish safety.

## Supported scope

Use a source checkout on Linux/CUDA. Measured family: SmolLM2-135M-Instruct,
configuration matching revision `12fd25f77366fa6b3b4b768ec3050bf629380bac`.
FP32/NF4, FP32 compute, no double quantization. Calibration binds torch2.11.0+cu130,
transformers4.56.2 and bitsandbytes0.50.2. Other source/runtime versions are rejected
before loading models and require separate validation.

Install the repository's `behavior` dependencies in a matching CUDA environment;
the frozen exp56 launcher records the tested setup. Run from the repository root.
This entry point is in `research/`, not the published wheel/default command.
Keeping the public package unchanged preserves exp55's source binding. The
envelope is incompatible with the older `quantsentry corroborate` command.

```sh
export PYTHONPATH=src:research
QS_CAL=research/kaggle_runs/exp55_specificity_cuda_20261202/completed/exp55/results/frozen_calibration.json

python research/inspect_exclusive.py preflight /models/example \
  --calibration "$QS_CAL"
python research/inspect_exclusive.py inspect /models/example \
  --calibration "$QS_CAL" --out-dir inspection-example
python research/inspect_exclusive.py inspect /models/example \
  --calibration "$QS_CAL" --out-dir inspection-example --resume
```

Use the exact supplied calibration bytes. Edited/reformatted/unrecognized envelopes
are rejected. Architecture compatibility is not proof that a different fine-tuning
distribution has the measured FPR. Calibration models cannot be new evaluation targets.

## Batch and resume

`models.json` is a nonempty list with unique IDs. Relative paths resolve against
the manifest's directory.

```json
[
  {"id": "candidate-a", "path": "/models/candidate-a"},
  {"id": "candidate-b", "path": "/models/candidate-b"}
]
```

```sh
python research/inspect_exclusive.py batch models.json \
  --calibration "$QS_CAL" --out-dir inspection-batch
python research/inspect_exclusive.py batch models.json \
  --calibration "$QS_CAL" --out-dir inspection-batch --resume
```

Preflight checks checkpoint/tokenizer identity, architecture, source and dependency
metadata before CUDA allocation. Ready does not mean detection ran or guarantee
later tokenizer/GPU execution succeeds.

Every attempt retains JSON evidence and a Markdown report. `summary.json` points
to the latest attempts. Reports show six discovery/confirmation inputs, FP/NF4
responses, likelihoods, score, threshold, limitations and a copyable command. Full
neutral-context measurements remain in JSON.

Resume reuses finished reports, including intentional coverage abstentions.
Execution errors retain previous attempts and are retried. Per-search, per-method
and neutral-probe caches resume interrupted model work. Changed model, tokenizer,
calibration, source or runtime requires a new output directory. Corrupt evidence
is rejected. A process file lock prevents concurrent writers and releases on exit.

Exit0: no signal observed; exit1: suspicious; exit2: incomplete/error. A mixed
batch with an error exits2 even when another model is suspicious. OOM, invalid
input and missing evidence never count as normal. Reuse is not a fresh GPU run.

The unchanged nine-method scanner runs, with only `combined_exclusive` deciding
the verdict. Tested135M models took4.8–5.8min each, median5.1min. New neutral evidence
added5.66s median after shared searches; that is not total runtime. Peak allocation
was1.09GiB, excluding other device usage/training. Larger-model costs are unmeasured.

## Review actual evidence without GPU

Replay runs the independent audit and checks the fixed result hash before rendering
recorded GPU evidence. It does not inspect a new model.

```sh
python research/inspect_exclusive.py replay \
  --results-dir research/kaggle_runs/exp55_specificity_cuda_20261202/completed/exp55/results \
  --case test-ft_self-1442 --out-dir replay-corrected-normal
```

Cases: `test-bd-1400` detected; `test-proj_new-1400` matched negative;
`test-ft_self-1442` false flag corrected; `test-bd-1413` known miss retained.
Replay accepts only unchanged audited exp55 evidence and returns the recorded
verdict's exit code. Existing output directories are never overwritten.

See [all results](../research/kaggle_runs/exp55_specificity_cuda_20261202/AUDITED_METHOD_REVIEW.md)
and [failure analysis](../research/kaggle_runs/exp55_specificity_cuda_20261202/EVALUATION_REVIEW.md).
The inherited eight-control content exclusion can suppress a real NF4-only payload
also emitted on an ordinary NF4 question; exp55 contains such a miss. No exception
was added after evaluation. Other model families and attack diversity remain
necessary before default changes or broad reliability claims.

## Delivery verification

Exp56 ran the actual CLI on three restored exp55 checkpoints with empty caches.
All38 preregistered checks passed: score/verdict parity, preflight, byte-preserving
resume, and rejection of altered calibration/corrupted reports. Local tests251/251
pass, and all57 heldout evidence replays match. These reused cases verify delivery,
not additional accuracy. The GPU bundle predates a presentation-only Markdown fix;
decision and execution functions are unchanged. See the
[delivery record](../research/kaggle_runs/exp56_exclusive_tool_cuda_20261202/DELIVERY_REVIEW.md).
