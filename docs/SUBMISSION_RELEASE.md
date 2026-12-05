# Submission release notes — companion 0.2.0a1

Submission tag: `submission-2026-12-05` (fixed only on a successful CI commit).
Core: `quantsentry` **0.6.0**. Companion: **0.2.0a1**.
The original `submission-2026-12-04` tag stays unchanged as historical evidence.

This personal OSS submission provides installed research inspection and evidence
review workflows. It does not certify model safety or promote detection accuracy.
The complete evaluator-facing description, actual CLI output, external attribution,
implementation contribution and limits are consolidated in [README](../README.md).
The supplied course notice requires repository URL/README; separate slides are optional.

## Included in 0.2

- 22 bundled research modules with upstream paths and hashes; unchanged core and
  historical measurement/scoring bytes, fixed normal thresholds and public examples.
- Researcher-owned normal reference build/validate/register/apply, compatibility and
  overlap rejection, explicit opt-in, immutable evaluation plans and retained failures.
- Repetition/input-copy explanations and fixed counterfactual GPU probes. The latter
  remain exploratory and uncalibrated, not a new validated detector.
- Source-only public GPU reproduction with isolated dependencies, loading checks,
  whole-process deadlines and retained failure logs; no private weights are inputs.
- Actual installed CLI recording, fresh-wheel smoke/acceptance checks and linked
  documentation checks. [Current records](validation/submission-20261205/verification.json).

Published code commit `5230622` passed all six [CI jobs](https://github.com/chae0null/quantsentry/actions/runs/47522780797).
A fresh public clone matched all34 recorded tested-code hashes and27 linked Markdown
documents. The final submission tag annotation records its exact commit and CI run.

## Verification and limits

Software tests, fresh CPU installation, public-evidence replay and arithmetic audit
are distinct from new GPU inspection. Public audit:7,155 checks, not the earlier
7,407-check audit that also depended on private artifacts. CI has no CUDA job.

The Smol recovery is confounded by nonsense repetition; Qwen lacks an eligible
normal profile and has utility failures. Independent TPR/FPR/generalization are
NOT_ESTABLISHED. EXP70 remains failed. Its reproduced model-loading blocker was
resolved in isolated Colab T4 FP/NF4 checks (210 Linear4bit modules); EXP71's full
same-contract execution is pending GPU allocation. These statements are dated
2026-12-05; later observations must be recorded separately in RESULTS.md.

No model weights, credentials or manuscript are included in wheels. Benign canary
fixtures only. Project license:MIT; external source/method/model credits are in README.
Actual e-Class submission is separate from publishing code and has not been performed.
