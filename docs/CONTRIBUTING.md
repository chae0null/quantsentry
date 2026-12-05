# Contributing

## Add a method without changing QuantSentry

Companion 0.3 exposes a versioned **CPU evidence-scoring** interface. Start with
[Adding methods](ADDING_METHODS.md) and the independently installable
[example package](../examples/method_plugin/README.md). Implement `score(evidence,
config)`, publish an explicit `quantsentry.evidence_methods` entry point, and use
the common method-specific calibration and retrospective comparison commands.
This interface does not replace GPU search or expose model activations.

External plugins can live in their authors' own repositories; inclusion upstream
is not required. A new plugin should document its method ID/version, license,
source attribution, supported inputs, score meaning, cost and limitations. An
upstream method proposal should include software tests and a minimal runnable
example. Registration or passing interface tests does not establish accuracy.
The maintainer reviews PRs; no external contributors or community usage are
claimed merely because the contribution mechanism exists.

Do not patch `experimental/src/quantsentry_experimental/engine/` copies. They are
frozen evidence dependencies. Extend the public API in `extensions/` and add
compatibility tests; incompatible API changes require a new schema/version.

## Other contributions

Documentation fixes, installation reports, CPU tests and evidence-audit improvements
are useful contributions as well as detection research. Use an issue to describe
the problem and scope, then submit a focused pull request against `main`. For a
larger research change, discuss the protocol before spending GPU time. Keep
unrelated formatting and historical evidence changes out of the pull request.

For software vulnerabilities, follow [SECURITY.md](../SECURITY.md). Software
citation metadata is in [CITATION.cff](../CITATION.cff); also record the exact commit
and experiment used. This is not a published-paper citation.

## Development checks

Install with `pip install -e '.[dev]'` and run `pytest -q`. Optional tensor tests
need PyTorch and safetensors; the actual NF4 scanner additionally needs CUDA.
The `behavior` extra installs dependencies for full-model behavioral search.
Use `pip install -e '.[test-cpu]'` to include the tensor/tokenizer software tests.
Run `python -m pytest -q -rs` and report skips rather than treating them as passes.
Pinned Python 3.12 setup, a CPU example, evidence audit and CI coverage are described
in [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

## Detection changes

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
