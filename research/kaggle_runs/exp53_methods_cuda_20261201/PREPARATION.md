# Exp53 — frozen fresh comparison, execution pending

The exp50 private T4 smoke is still queued; no fresh GPU scores were observed
before freezing this replacement. Exp51 was quick-saved only and withdrawn
before execution. Its sources remain unchanged.

## Fixed comparison

57 cases:17 normal calibration,16 heldout bd/proj_new pairs,4 normal fine-tunes,
4 normal projections. The56 trained instances have new seeds, triggers and
canaries relative to exp49. These are related models from one base and factory,
not57 independently sourced architectures or attacks.

13 methods include9 separately scored candidate hypotheses and4 comparators.
Guarded search changes only the immediate-EOS-penalized objective, holding the
six seeds, contexts and original aggregation fixed. Capped search explicitly
tests a whole coverage policy, including the eligibility gate. Break out gains
that require extra searches from those due only to the gate change.

The combined corroboration/content score has its own max-normal calibration.
It is not a post-hoc OR of separately thresholded flags. Activation evidence
remains diagnostic even if its score separates these cases.

Calibration, validity and fixed criteria are in the embedded protocol. Every
failure stays recorded. No threshold, budget or cohort is changed after scoring.
Operational improvement and statistical superiority are separate outcomes.
At this small sample size, minor recall gains cannot reliably establish the
prespecified statistical superiority claim across nine candidates.

`proj_new` is negative for quantization-conditioned hiding: both FP and NF4 emit
the benign canary on its known fixture input. It is not an untouched clean model.
Literal-canary validity on72 normal prompts does not establish semantic utility.

## Execution and verification

Run only after inspecting the exp50 CUDA execution evidence. Kaggle limit12h;
current total estimate8–16h excluding provider queue time, to be refined using
smoke measurements. All fixtures are trained in the private runtime. No local
weights are uploaded. Download JSON/log evidence only.

Local source and installed experimental wheel:205 tests pass each. Public
release artifacts and existing detection scorer remain unchanged. These tests
do not establish CUDA performance. Independent `verify_exp51.py --number53`
checks raw recorded evidence and aggregates without importing detector helpers;
it does not repeat model forwards. Execution/model-level checks remain required.

Colab fallback notebook failed to allocate a T4; CPU substitution was declined.
No experiment source was uploaded to Colab and no experiment ran there.

Source launcher and `source_hashes.json` are immutable. Modify the working source
and create a new experiment identifier if a later smoke failure requires repair.

Exp52 was never submitted. Its local frozen source is retained with a withdrawal
record. Exp53 fixes only the shared8h inspection deadline; method scores, cases,
thresholds and scientific criteria are unchanged. Kaggle still enforces12h total.
