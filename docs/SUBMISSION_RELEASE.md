# Submission release notes

Submission tag: `submission-2026-12-04`.
Companion version: `quantsentry-experimental` **0.1.0a1**.
Frozen core version: `quantsentry` **0.6.0**.

This submission packages the measured research engine and adds an installed CPU
demo, public arithmetic audit and a Korean design/report walkthrough. It does not
change detector scores, thresholds, core source bytes, fixture validity or the
scientific conclusions. The core version remains fixed because its source hashes
are part of the calibrated evidence contract.

Included:

- `experimental/`: standalone companion wheel/source distribution,18 frozen
  engine modules, a development-only profile and four public evidence examples.
- `docs/SUBMISSION.md`: problem, architecture, contributions, installation,
  five-minute demonstration, evaluation and limitations.
- `tools/smoke_submission.py`: fresh installed-wheel verification outside checkout,
  with no PyTorch/GPU/model downloads.
- CI job `submission-demo`: builds and tests both wheels and uploads the wheels
  with the verification report as an Actions artifact. This is not a PyPI publish.
- Public `audit-exp68`:7,155 recorded-evidence checks, distinct from the original
 7,407-check audit that also inspected private artifacts.

Local software tests:338 PASS. Local installed-wheel verification:PASS; all four
demo reports exactly match the recorded GPU review seals. See
`validation/submission-local-20261204.json` for the recorded local checks.
Check GitHub Actions for the exact tagged commit's remote outcomes. The tag is
created only after those required CI jobs succeed; its annotation records that run.

Scientific limits:the recovered Smol model is flagged mainly on nonsense repetition,
not its canary. The six normal development controls were not flagged, but this
small reused sample does not establish population FPR or independent generalization.
Qwen has no eligible calibration and retains utility failures. The four demo
examples are operational demonstrations, not a selected accuracy benchmark.

## Submission documentation follow-up

The follow-up records a fresh clone of the original tag, a no-cache installation
into a new virtual environment and 47 passing installed-CLI acceptance conditions.
It adds expected refusal paths to CI, a grading-evidence map, a Korean five-minute
script with Q&A, and captured demo evidence. See `GRADING_EVIDENCE.md` and
`validation/submission-acceptance-20261204.json` for scope and provenance.
Human usability testing, an actual spoken rehearsal, and the latest official
course rubric/deadline are still unverified. The original submission tag is kept
unchanged; any later submission tag must be a new tag on passing CI.

Historical failed/inconclusive runs remain public. No private checkpoint weights,
credentials or unpublished manuscript are included in the wheels. Only benign
canary evidence is used. License:MIT; maintainer/commit author:chae0null.
