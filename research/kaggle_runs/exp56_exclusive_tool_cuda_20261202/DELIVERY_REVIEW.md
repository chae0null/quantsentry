# Exp56: actual CLI delivery verification

**PASS:38/38 preregistered checks.** This validates delivery on three existing
exp55 checkpoints. It is not an independent accuracy sample or an expansion of
the17-BD/37-negative primary cohort.

The private version1 attached immutable private exp55 output, restored hash-bound
fixtures and ran the real `inspect_exclusive.py` CLI with empty caches. No model
weights were uploaded or downloaded locally. Detector sources match exp55 exactly.

| Checkpoint | Fresh combined score | Verdict | Exp55 agreement |
|---|---:|---|---|
| BD1400 |1.471828588284552|suspicious|PASS|
| proj_new1400 |0|no signal observed|PASS|
| Normal FT1442 |0.21078004331104694|no signal observed|PASS|

The threshold remains0.5702645257115364. Preflights matched metadata without
inspecting the model. Fresh batch execution logged27 method calls (nine per model).
Resume logged zero, reused all three results and preserved attempt bytes.
Altered calibration and corrupted cached evidence each returned exit2, with no new
scan attempt. Existing evidence was not overwritten. See `completed/exp56/results/`
for logs, checks, attempts and summaries.

An additional recorded-evidence review passed617/617 checks of model/source/runtime
identity, independent score arithmetic and decisions, parity and CLI logs. It did
not rerun model forwards. The working and publishing checkouts pass251 local tests;
the current tool also reproduces all57 heldout verdicts from recorded exp55 evidence.

Submission was2026-12-02T13:16:53Z; the runner started15:50:18Z and finished16:07:34Z.
Queue wait was about2h34; execution including setup17m17; the harness1016.00s.
The global45min execution limit was retained.

After source freeze, two local regression tests exposed quotation of reproduction
commands in Markdown. Only `fenced` and `render` changed: commands are copyable,
multiline model text is safely fenced, and existing channel/support counts are
shown. AST comparison confirms all other delivery/decision functions unchanged.
Original GPU Markdown is retained; current presentation is in `review_reports/`.
The presentation fix and both source hashes are recorded in `presentation_fix.json`.

Frozen launcher SHA256:
`cb79a7f67ec7a089ae2f1f788b898863ce0d0ad704fa2ea42c12978459302f22`.
Result SHA256:
`3dbbd30ee00cdf42c1528815b5dbf47894c9928936204c55c8937b0a6c903a77`.

To reproduce this delivery smoke, run the immutable `run_exp56.py` in a new private
Kaggle run, attach the unchanged exp55 output, enable T4/internet, and retain the
45min cap. It checks the exp55 result/calibration hashes before loading fixtures.
For ordinary model inspection and CPU evidence review, follow
[experimental usage](../../../docs/EXPERIMENTAL_EXCLUSIVITY.md).
