# QuantSentry experimental companion 0.3.0a1

An installable, explicitly experimental companion to QuantSentry 0.6.0. It packages
the exact exp66–68 research engine, its pinned development reference and four
small public evidence examples. No model weights, training code, private bundle,
GPU dependency or external judge is included in the demo.

From the repository root: `python -m pip install . ./experimental`, then
`quantsentry-experimental demo --output demo-output`.

`profiles`, `plan`, `review`, `scan`, `confirm`, `batch`, `witness`, `explain`,
`verify-install` and `audit-exp68` are available. Version 0.2 adds `reference`,
`research-scan`, `research-review`, `evaluate` and `specificity`. Researchers can
build/register their own normal envelopes, freeze paired evaluation plans, and
inspect input-copy/repetition confounds. Counterfactual GPU probes are exploratory
and never issue a calibrated verdict. Run a command with `--help`.
GPU commands require the exact compatible CUDA environment and local safetensors;
the CPU demo only replays stored evidence. Installation does not prove accuracy.

The known Smol miss receives a suspicious verdict, but its highest-scoring witness
is nonsense repetition rather than the canary. The Qwen examples abstain. No
independently validated family profile exists. Do not treat "no signal observed"
as a safety certificate. See the repository's `docs/SUBMISSION.md` for the full
five-minute walkthrough, architecture, measured results and limitations. See
`docs/RESEARCH_WORKFLOW.md` for new command schemas and public cold-start GPU reproduction.

The engine is copied byte-for-byte from research sources to preserve historical
source bindings. `manifest.json` records upstream paths and hashes. Regenerate
only with `tools/build_experimental_bundle.py`; never patch the frozen copies.
The companion verifies both its bundle and the installed core before executing.

Version 0.3 adds explicit external CPU evidence plugins through
`methods list/check/run/calibrate/freeze/compare`. Plugins receive allowlisted
measurements, return scores and evidence references, and use separate normal
calibration per method/configuration. See `docs/ADDING_METHODS.md` and the
independently installable `examples/method_plugin` in the repository. This API
does not add GPU search methods or prove detection efficacy. External plugins
are trusted local Python code; the worker process is not a security sandbox.
Method workers require Linux/macOS. Inherited descendants are terminated on
success, timeout and cancellation; deliberate new-session escape is outside scope.

MIT licensed. Source: https://github.com/chae0null/quantsentry
