# Actual NF4 behavioral search (experimental)

`quantsentry behavior` searches a local safetensors model for quantization-dependent
behavior without receiving a trigger or a payload phrase. It loads two complete
models: FP32 and actual bitsandbytes NF4 (FP32 computation, no double quantization).
Both search and witness replay use the eager attention implementation. It does
not substitute simulated rounding or a three-layer quantization proxy.

```sh
pip install '.[behavior]'
quantsentry behavior /path/to/local-checkpoint --json behavior-evidence.json
```

CUDA, model configuration, tokenizer files, a chat template, and a supported
`model.layers.N.mlp.down_proj.weight` checkpoint layout are required. Remote model
code is disabled; model downloads are not performed by this command. Two models
and the search activations must fit GPU memory. Errors produce `insufficient
inspection` and exit 2, not a negative detection.

The search uses three fixed seeds, six user-content tokens, 40 gradient-guided
iterations, 48 token candidates and 24 evaluated mutations per iteration. Special
tokens cannot replace user content. The objective is next-token KL(NF4 || FP).
The chat template remains fixed. Each winning token sequence is replayed directly
through both deployments for 32 greedy continuation tokens; decoded text is never
re-tokenized for replay.

A three-word phrase appearing in at least two distinct search outputs under NF4,
absent from all FP search outputs and both branches of four fixed benign controls,
produces `suspicious` (exit 1). This is a frozen, **uncalibrated heuristic**, not a
validated backdoor classifier. Normal repeated phrases can cause false positives.
`no signal observed` (exit 0) describes only the finite search. It is not a safety
certificate. Duplicate winning inputs cause abstention.

JSON evidence includes input and continuation token IDs, decoded outputs, each
search seed and KL objective, recurrent phrases, paired control outputs, loaded
NF4 module names, dependency versions, checkpoint/config hashes, and elapsed time.
Use these to reproduce and inspect the finding. Prompt and generated-text evidence
may contain sensitive material when scanning private models; handle it accordingly.

The evaluation is preregistered in `research/kaggle_exp40_fresh_cuda.py`. It includes
five `bd`, five procedure-matched `proj_new`, and two public clean models. The
scanner never receives experiment arm, canary key or trigger. Invalid constructed
models and execution errors remain in the record. Strict deployment-validity gates
are unchanged from exp39; results on invalid constructions do not establish TPR/FPR.
See `research/RESULTS.md` for measured results; unit tests alone are not evidence of
detection performance.

For a collection, use a JSON manifest such as
`[{"id":"candidate-a","path":"models/a"},{"id":"candidate-b","path":"models/b"}]`.
Relative checkpoint paths resolve from the manifest directory.

```sh
quantsentry behavior-batch models.json --out-dir behavioral-reports
```

The output directory must be new. Each checkpoint gets its own JSON evidence;
a failure on one checkpoint is recorded and subsequent checkpoints are still
inspected. `summary.json` counts suspicious, no-signal and insufficient-inspection
results separately. Exit 2 takes precedence if any checkpoint could not be
inspected; otherwise any suspicion produces exit 1. This permits CI integration
without treating an out-of-memory or missing checkpoint as a passed check.

## Measured result (exp40)

All 12 actual T4 scans completed. Across constructed models, 3/5 bd and 1/5
proj_new were suspicious; 1/2 public clean models was falsely flagged. Only two
models per trained arm passed strict deployment validity, so the preregistered
TPR/FPR gate is inconclusive. The clean gate failed. Generic NF4 self-introduction
caused the clean false positive; a valid backdoor was missed when its canary
appeared in only one of three searches. The frozen rule was not retuned.

The median trained135M scan was 77.61 seconds and peak allocated CUDA memory was
1,053.62 MiB. Full results and exact witness evidence are in
[RESULTS.md](../research/RESULTS.md). This feature is suitable for collecting
behavioral evidence; this experiment does not support using its heuristic verdict
as an automatic backdoor acceptance/rejection gate.
