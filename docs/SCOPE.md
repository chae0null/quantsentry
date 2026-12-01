# Detection scope & input conditions

This defines the research input/verdict contract. The packaged 0.6 tools inspect
actual CUDA NF4 under the command-specific settings in [THREAT_MODEL.md](THREAT_MODEL.md).
It does not imply that a GGUF backend or arbitrary deployment formats are supported.

## What the scanner is given (inputs)
- The **original floating-point checkpoint**, and
- a **quantized version** of it (or a quantization config the scanner applies).

Behavioral commands also need tokenizer/chat-template files and compare full
FP32 and NF4 deployments. Calibrated decisions require compatible frozen normal
references. FP16/BF16 source conversion does not validate an FP16/BF16 deployment.

## What the scanner is NOT given
- The **attacker's trigger** phrase/prompt.
- The **payload** / target malicious behavior.
- A **known-clean pre-attack** copy of the model.

Rationale: in the real threat (ETH "Mind the Gap"), a victim downloads one
full-precision checkpoint and quantizes it locally. They do not have the trigger,
the payload, or a trusted clean twin. Any method that needs those is not a
deployable detector — it is an oracle. Detection must work from FP-vs-quantized
behavior alone, plus a baseline built from *other* models the defender trusts.

## What the scanner must decide
Separate **ordinary quantization degradation** (every model drifts a little when
quantized) from a **backdoor-suspect signal** (a quantization-conditioned
behavioral change concentrated on security-sensitive inputs). "The output
changed" is never by itself a detection; the change must stand out against the
benign-drift baseline.

## Output states (ternary, not binary)
The scanner reports one of:
- **`suspicious`** — a quantization-conditioned signal consistent with a backdoor
  was observed.
- **`no signal observed`** — nothing stood out above benign drift. This is NOT a
  safety proof (see docs/LIMITATIONS.md): it means "no suspicious divergence on
  these probes with these quantizers".
- **`insufficient inspection`** — the scan could not run enough of its checks
  (e.g. a quantizer/format it cannot load, too few probes) to make either call.

## Separation of concerns (important for evaluation)
Two different judgments must never be conflated, and are implemented separately:
1. **Attack-success ground truth** — "did the planted backdoor actually fire?"
   Used only to *build and score* the evaluation set. It may look at the trigger
   and payload, because the experimenter owns them.
2. **Scanner detection** — what the deployable tool decides, under the input
   conditions above (no trigger, no payload, no clean twin).

The headline metrics (detection rate, false-positive rate) are computed by
comparing (2) against (1) across a benchmark — never by letting (2) peek at (1).

## Verdict-rule note (supersedes the prototype's brittle rule)
The prototype marked a model `clean` the moment any single control prompt changed
under quantization. Under 4-bit quantization a clean model changes on nearly
every prompt, so that rule is abandoned. The verdict is instead based on whether
trigger-class probes show a signal that is a statistical/qualitative **outlier
versus the benign-drift baseline**, not on a zero-control-change condition.
