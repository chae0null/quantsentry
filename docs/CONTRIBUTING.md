# Contributing detection methods

Install with `pip install -e '.[dev]'` and run `pytest -q`. Optional tensor tests
need PyTorch and safetensors; the actual NF4 scanner additionally needs CUDA.
The `behavior` extra installs dependencies for full-model behavioral search.

Keep optional GPU imports inside the implementation, so CLI help and base CPU
commands remain usable without CUDA. Return `insufficient inspection` for missing
coverage and execution failure. A low score must not be described as a clean or
safe model. Preserve exact token IDs for behavioral evidence and state whether a
result used actual deployment quantization or a simulation.

For a detection change, preregister the fixed configuration and pass/fail criteria
in a new experiment script before execution. Include the procedure-matched
`proj_new` control as well as backdoor and clean models. Record deployment validity
independently from the detector. Never expose trigger/target labels to a claimed
trigger-free detector. Retain failures, invalid constructions, abstentions and raw
results. Do not tune on a test set or overwrite failed experiments.

Use only harmless canaries. Do not include private checkpoints, access tokens or
private user prompts in contributions. Report the exact command, dependency
versions and minimal non-sensitive reproduction for bugs. This project uses the
[MIT license](../LICENSE).
