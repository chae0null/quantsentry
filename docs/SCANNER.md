# Residual-spectrum scanner

`quantsentry spectrum` inspects a local floating-point model checkpoint for
structured NF4 rounding residuals without a trigger, payload, or clean twin.
It packages the corrected research implementation; it does not train a model.

## Install and scan

```sh
python -m pip install '.[spectrum]'
quantsentry spectrum /path/to/checkpoint --dry-run
quantsentry spectrum /path/to/checkpoint --json scan.json
```

Real scoring requires CUDA and bitsandbytes. Dry-run only inventories tensors
and can run on CPU. Input must contain config.json plus unquantized safetensors
(single file or shards), with Llama-style `model.layers.N.mlp.down_proj.weight`
names and at least three layers. Model Python, pickle, and tokenizer code are
not loaded. The tool does not download a model automatically.

Scoring uses FP32 source/compute dtype and nonnested NF4 with block size 64.
FP16/BF16 input tensors are converted to FP32. Their scores therefore do not
establish equivalence to an FP16/BF16 deployment path; the report records both
the input tensor dtype and the inspection quantizer configuration.

The last three down projections are inspected in descending layer order.
The algorithm uses actual NF4 packed codes and scales, checks that null samples
keep them unchanged, and compares residual stable rank against 100 null samples.
The model score is the maximum per-layer structure z-score. Output includes
ranked layers, tensor coverage, checkpoint/source hashes, backend versions and
elapsed time. Other model layers are outside the inspection scope.

## Decisions and calibration

Without compatible calibration, the tool reports scores and
`insufficient inspection`. A per-layer diagnostic flag never becomes the final
model verdict on its own. The software does not ship a fabricated threshold.

To calibrate, supply a JSON list of at least 99 independent clean checkpoints:

```json
[
  {"id": "clean-001", "arm": "clean", "path": "models/clean-001"}
]
```

The one-entry example only illustrates the schema; it is deliberately too small
to run calibration. Paths are relative to the manifest. Duplicate identities or
checkpoint hashes are rejected.

```sh
quantsentry calibrate-spectrum clean-manifest.json --out calibration.json
quantsentry spectrum /path/to/suspect --calibration calibration.json --json scan.json
```

Alpha is fixed at .01; the threshold is the finite split-conformal order
statistic. The target must not be in calibration by checkpoint hash. The
calibration must match the packaged implementation hashes and configuration.
Research exp29 artifacts are not silently accepted as package calibration.
Checkpoint lineage and exchangeability require human review; these checks do
not establish a universal 1% false-positive guarantee.

| Verdict | Exit code | Meaning |
|---|---:|---|
| `suspicious` | 1 | Score exceeds the frozen threshold; experimental anomaly signal |
| `no signal observed` | 0 | Score does not exceed it; not a proof of safety |
| `insufficient inspection` | 2 | No calibration, dry-run, unsupported input, or execution failure |

CLI errors also use code 2. JSON output files must not already exist.

## Batch inspection

`quantsentry spectrum-batch models.json --out-dir scans` scans a JSON list of
`{"id":"model-1","path":"relative/checkpoint"}` entries. It accepts the same
`--calibration` and `--dry-run` options as single-model inspection. Relative
paths resolve against the manifest directory. The output directory must be new.
Each checkpoint gets a report; an unreadable or failed model is retained as
`insufficient inspection` and other models still run. `summary.json` contains
all report paths and verdict counts. Any insufficient inspection gives exit 2;
otherwise a suspicious model gives exit 1, and only all-no-signal gives exit 0.
Duplicate model IDs are rejected before scanning.

## Evidence and limits

Exp37's recovered TPU simulation did not validate detection: Q1/Q3 were
INCONCLUSIVE, Q2 failed, and the valid procedure-matched benign score exceeded
the two valid backdoor scores. These are adverse findings, not evidence for
reversing score direction or choosing a threshold after observing the test set.

Exp38 is preregistered to restore all 20 exp37 cohort members, verify exact
weight loading, rescan with the packaged CUDA implementation, and validate their
behavior under full-model CUDA NF4. It includes bd/proj_new/proj_self/bd_hm and
two public clean models. This is a reused cohort, not independent replication.
Without a calibration artifact, calibrated tool TPR/FPR are NOT_EVALUATED.

See [research results](../research/RESULTS.md) for measured results and
[exp38 criteria](../research/kaggle_exp38_packaged.py) for the frozen protocol.
Software tests and successful execution do not establish detector accuracy.

Exp38's initial CUDA preflight passed, but its frozen model inputs could not be
mounted. Exp39 instead trains a fresh 20-member cohort on Kaggle from a public
base model; no existing user model weights are uploaded. It retains the same
diagnostic performance criteria and evaluates this packaged implementation on
real CUDA NF4. See [exp39 criteria](../research/kaggle_exp39_fresh_cuda.py).

Exp39 completed all 22 planned scans on Tesla T4 in 75m 33s. Q0 passed, Q1/Q3
were inconclusive (2/5 valid bd, proj_new and bd_hm), and Q2 failed (2/2 clean
diagnostic flags). The nine invalid rows leaked canaries onto non-trigger
prompts. Valid proj_self scores overlapped valid bd scores. All tool verdicts
were insufficient inspection because calibration was absent; calibrated TPR/FPR
are not measured. For trained 135M checkpoints, median scan time was 26.24s and
peak allocated scan memory 128.52 MiB, excluding training/behavioral validation.
