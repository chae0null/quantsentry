# Inspection workflow

The existing FP32/CUDA NF4 corroboration score is unchanged. The new commands
check inputs before loading models and preserve evidence across a batch. A
successful preflight is **not** a backdoor inspection or a safety verdict.

```sh
quantsentry corroborate-preflight /models/example \
  --calibration normal-envelope.json --json preflight.json

quantsentry corroborate /models/example \
  --calibration normal-envelope.json --json evidence.json

quantsentry corroborate-batch models.json \
  --calibration normal-envelope.json --out-dir batch-evidence

quantsentry corroborate-batch models.json \
  --calibration normal-envelope.json --out-dir batch-evidence --resume
```

`models.json` contains a nonempty list of `{"id":"example","path":"/models/example"}`.
Relative model paths are resolved against the manifest directory. Model IDs must
be unique. All models receive a preflight; a mismatch abstains before GPU loading.
The single-model CLI also preflights a supplied calibration before scanning.
The lower-level `corroboration.scan` API retains its existing behavior.

The batch binds the manifest bytes, checkpoint/tokenizer files, calibration bytes,
detector source and runtime versions. A changed binding requires a new output
directory. Resume reuses completed **model** reports, including an intentional
abstention. Execution errors are retried, and every previous attempt remains in
an immutable `NNNN-attempt-NNNN.json` file. `summary.json` is a replaceable view of
the latest attempts. The batch does not claim to resume halfway through an old
single-model corroboration scan.

Exit codes remain 0 for completed no-signal decisions, 1 for suspicious results,
and 2 for any incomplete inspection or error. A mixed batch with a suspicious
model and an error exits 2; inspect the counts and per-model reports.

## Experimental method comparison

`research/qs_exp50_protocol.py` preregisters the method comparison. Exp50 is an
execution smoke test; exp53 is a fresh-instance evaluation. Exp51 was saved but
withdrawn before execution to match the original empty-output gate in the
guarded-objective comparison. Exp52 was frozen locally but replaced before
submission to enforce the combined eight-hour inspection budget. These are research
adapters, not reproductions of the cited papers or released accuracy claims.
Replay exp50 from its frozen `run_exp50.py` bundle: the working runner has since
received documented pre-result fixes and a separately calibrated combination.

The method-suite runner saves atomic per-search and per-method evidence under
`resume/`. Its cache binds model/tokenizer files, all participating source files,
configuration and runtime. It rejects corruption and incompatible reuse. This
finer resume capability currently belongs to the experimental runner.

```sh
PYTHONPATH=src:research python research/inspect_methods.py /models/example \
  --cache method-cache/example --out method-evidence.json
```

Use a new output file when resuming with the same cache. Without `--calibration`,
the command returns raw research scores and exits2 because no calibrated decision
exists. A compatible experiment normal-envelope JSON may be supplied explicitly;
each method is reported separately, with no automatic cross-method verdict.

After independently auditing the fresh evaluation, render its review report:

```sh
python research/report_methods.py /results/exp53/results --number 53 \
  --out method-comparison.md
```

The report requires `independent_verification.json` with a passing audit and a
matching result hash. It separates unresolved models from normal decisions and
shows incremental method costs alongside the shared search cost.

The content-linked score, capped search, EOS-penalized search, fixed wrapper
checks, output inversion, leakage/motif probe and benign ICL probe are separate
hypotheses. Activation patches are explanatory diagnostics only. An empirical
normal envelope is fitted separately for each method; it is not a population
false-positive-rate bound. No method becomes a production detector solely because
it performs well on the development cases.

Input-space methods requiring labeled poisoned training data, or a model-specific
SAE, cannot be faithfully evaluated from checkpoint-only fixtures. They are not
silently represented by the output or activation adapters.

## Completed validation and supported scope

The private exp53 comparison completed on two T4s with actual CUDA NF4:
17 valid calibration checkpoints and35 valid heldout checkpoints were scanned.
The primary matched cohort contains13 BD and21 negative controls. See the
[audited method tables](../research/kaggle_runs/exp53_methods_cuda_20261201/AUDITED_METHOD_REVIEW.md)
and [failure analysis](../research/kaggle_runs/exp53_methods_cuda_20261201/EVALUATION_REVIEW.md).

No candidate established improvement under the registered criteria. The original
baseline's normal calibration was incomplete, so its decisions are unresolved.
Content linkage detected11/13 with1/21 normal flags; the combination detected13/13
with3/21 normal flags. Neither is a validated default or a safety certificate.
Do not use the experimental envelope as a packaged corroboration calibration:
their formats, methods and source bindings are different.

The measured scope is pinned SmolLM2-135M, source/compute FP32, bitsandbytes0.50.2
NF4, no double quantization, transformers4.56.2 and torch2.11.0+cu130. Full research
suite scans took about7.7–8.2 minutes per checkpoint; the complete factory and
evaluation took about7 hours on two T4s. The shared search alone took139.20s
median. These measurements do not establish costs or accuracy for larger models.

## Exp55 conditional opt-in

The subsequent85-model factory produced23 valid calibration and57 valid heldout
models. In the primary17 BD /37 negative cohort, the improved combination detected
16/17 with0/37 false flags, versus16/17 and1/37 for the old combination. The practical
gate passed; statistical superiority did not (paired p=.5). The linked-only
improvement failed and is not offered as a verdict mode.

An experimental source-checkout command provides the passing combination with
preflight, batch/resume and paired-response reports. See
[experimental usage and limits](EXPERIMENTAL_EXCLUSIVITY.md). It retains the frozen
detector/calibration and old defaults. Observed zero false flags is not a safety guarantee.
