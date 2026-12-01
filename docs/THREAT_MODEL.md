# Threat model

This describes the experimental 0.6 inspection tools. It supersedes the original
toy-probe-only description. [SCOPE.md](SCOPE.md) defines the input/verdict contract;
[LIMITATIONS.md](LIMITATIONS.md) explains what the evidence cannot establish.

## Threat and attacker

A quantization-conditioned backdoor behaves normally in the original
floating-point model but activates under a particular deployment quantizer.
The attacker controls the published checkpoint and its training/fine-tuning,
including changes that exploit quantization rounding. The assumed attacker
cannot alter the defender's scanner, trusted runtime, or calibration records.

Quantization-conditioned attacks motivate the project; support for one inspection
configuration does not imply coverage of every attack, quantizer or model family.
The research includes benign NF4 training experiments inspired by Egashira et al.,
*Exploiting LLM Quantization* (NeurIPS 2024). The separate *Mind the Gap* work
concerns GGUF. Current packaged CUDA inspection is NF4, not a GGUF detector.

## Defender inputs and trust assumptions

- A local floating-point safetensors checkpoint and configuration; behavioral
  inspection also needs its tokenizer and chat template.
- A trusted CUDA/bitsandbytes environment in which the tool constructs the NF4
  deployment. Behavioral inspection compares full FP32 and NF4 models.
- Compatible frozen normal-reference calibration when the command requires it.
  Reference labels, training lineage and independence need external justification;
  a JSON declaration does not prove that a model is benign.

The detector is not given the attacker's trigger, target payload, or a clean
pre-attack twin. Experiment labels are used separately to validate fixtures and
score detection. The local filesystem must remain unchanged during inspection.
Inspection does not establish that model files or the runtime are free of malware.

## Inspection methods and supported scope

- `spectrum` examines actual NF4 residual structure in the last three
  Llama-style MLP down projections. Other tensors are outside this inspection.
- `behavior`, `concentration`, and `corroborate` search for FP32/NF4 behavioral
  differences without supplied attack labels. Search budgets and decision rules
  are finite and protocol-specific. Corroboration adds new seeds and contexts
  and requires a compatible empirical normal envelope.
- `confirm` replays saved concentration evidence with exact input tokens after
  reloading the model. Repeatability does not prove malicious intent or accuracy.

These paths use actual CUDA NF4 with their documented settings, not arbitrary
FP16/BF16, nested-NF4, int8 or GGUF deployment equivalence. The older `scan`,
`bench`, `realbench`, toy fixtures and synthetic int8 plant are prototype paths;
their metrics must not be substituted for the packaged CUDA methods' accuracy.
See [SCANNER.md](SCANNER.md), [BEHAVIOR.md](BEHAVIOR.md),
[CORROBORATION.md](CORROBORATION.md) and [VALIDATION.md](VALIDATION.md).

## Evidence and benign evaluation

Reports distinguish `suspicious`, `no signal observed`, and
`insufficient inspection`. A signal is not proof of a backdoor; no signal is not
proof of safety. Missing coverage, incompatible calibration and execution errors
must not be silently counted as clean outcomes.

The repository contains CPU toy fixtures and GPU training/evaluation scripts for
harmless advertising phrases or canaries. Published experiment evidence includes
actual full-model FP32/NF4 outputs and procedure-matched `proj_new` controls.
The public exp49 bundle contains source, hashes and JSON evidence, not trained
weights. Its literal-canary validity checks are bounded and do not establish
general response quality. External-attack and cross-family accuracy remain open.
Current results, including failed and inconclusive gates, are in
[research/RESULTS.md](../research/RESULTS.md).
