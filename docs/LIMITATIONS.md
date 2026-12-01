# Limitations

quantsentry 0.6 is an experimental inspection tool. Reliable general backdoor
detection and model-safety certification are not established. This document
supersedes the original toy-only limitations; historical experiments retain
their original protocols and recorded failures.

## Verdicts and coverage

`no signal observed` means no qualifying signal under the particular inspection
protocol. `insufficient inspection` means the tool withheld a decision; it must
not be counted as a true negative. `suspicious` describes evidence consistent
with a quantization-conditioned anomaly, not proof of malicious intent.

Behavioral search is finite. Unknown triggers, different contexts, delayed or
paraphrased payloads and untested quantizers can escape it. The spectrum command
inspects only the last three Llama-style MLP down projections. Actual CUDA NF4
inspection settings do not establish equivalent behavior under FP16/BF16 compute,
double quantization, int8 or GGUF. CPU simulation is not deployment validation.
Older probe-based CLI commands have separate, prototype-level coverage.

## What has actually been evaluated

The project now includes actual CUDA experiments with trained benign-canary
models and procedure-matched `proj_new` controls, in addition to the old CPU toy
zoo and synthetic embedding plant. The old plant is not a substitute for a trained
attack, and the in-project training procedure is not an independent external attack.

In exp49, corroboration flagged 9/10 valid heldout backdoors. It flagged none of
16 decided normal models and abstained on two additional normal models. Do not
report this as 0/18 FPR. The preregistered complete-coverage gate failed; improvement
was INCONCLUSIVE and statistical superiority NOT_ESTABLISHED. This is one base
model and one construction procedure, not cross-family accuracy validation.
See [the experiment record](../research/RESULTS.md) and
[corroboration evidence](CORROBORATION.md).

Fixture validity checks use a literal canary in bounded generated outputs on
specified trigger/control prompts. They cannot prove semantic cleanliness,
general response quality, or absence of a delayed payload. Invalid constructions
stay recorded and are not silently treated as successful attacks or clean controls.

## Calibration and reproducibility

The corroboration envelope uses prevalidated normal construction types and a
frozen maximum score. Related fine-tunes are correlated references; this method
does not claim a nominal 1% population FPR guarantee. The separate spectrum and
concentration rank-calibration protocols require at least 99 declared independent
clean references at alpha=.01. Their actual calibrated TPR/FPR remain unmeasured.
Neither a manifest nor an identity hash proves cleanliness or exchangeability.

Calibration is bound to configuration, implementation, runtime and scope as
documented for each command. Changing model families, versions or search settings
requires compatibility checks and new evaluation. Replaying outputs in one runtime
does not demonstrate portability across devices or prove detection accuracy.
The exp49 public bundle has evidence and source but no trained weights; repeating
inspection requires recreating/restoring fixtures. See
[REPRODUCIBILITY.md](REPRODUCIBILITY.md).

## Resource and software-test limits

Behavioral inspection loads FP32 and NF4 models and needs CUDA memory. Reported
allocator peaks are not total device-memory requirements. Corroboration currently
checks calibration architecture scope after search, so an incompatible target
can still consume GPU time. Execution at larger model sizes is not accuracy
validation at those sizes.

CPU tests check software contracts, tensor operations, packaging and evidence
accounting. They do not exercise actual CUDA kernels or establish detection
quality. CI and a successful evidence audit do not turn failed scientific gates
into passes.

## Outside the inspection scope

- Malware in serialized model files, templates, dependencies or the host runtime.
- Third-party GGUF tampering or deployment configurations the scanner does not run.
- Universal adaptive-attack resistance or production model-acceptance guarantees.

For software vulnerability reporting, see [SECURITY.md](../SECURITY.md).
