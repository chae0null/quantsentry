> **2026-12-04 tool followup:** Exp68-R2 completes all14 missing GPU measurements;
> all45 records pass7,407 independent arithmetic/provenance checks. Smol development
> flags improve0/1 to1/1 with0/6 normal flags, but the winning witness is nonsense
> repetition, not the canary. The actual canary channel remains below the fixed
> combined threshold. Thus the registered model-count gate passes without proving
> backdoor-specific evidence or generalization. Qwen13/13 execute, but lack eligible
> normal calibration and still expose utility collapse. Exp67 removes four ambiguous
> subchannels yet changes none of45 final scores. No default detector promotion.
> The research CLI now provides pinned development references, early abstention,
> batch reservations, process limits, resume records and a read-only winning-witness
> reviewer. All334 tests pass. Preserve the exp66 timeout, initial runtime mismatch
> and unrecovered R1; R2 is a separate recovery run, not a rewrite of those outcomes.
> Next research must separate ordinary repetition/quality collapse from conditional
> behavior using valid matched controls and independent family calibration BEFORE
> changing decision rules. See `GUARDED_TOOL.md`, the Korean validation note and
> experiments66–68 in RESULTS.

> **2026-12-03 earlier direction:** Exp55's combined FP-reference candidate passed
> its practical opt-in gate (16/17 BD,0/37 negative flags), but not statistical
> superiority or external-family validation. Exp57 diagnoses the remaining miss
> and broader ordinary-input NF4 leakage without revising the old result. Exp58
> completes the development replay at17/17 BD and0/37 normal flags; Qwen execution
> passes but fixture validity and utility fail. Exp63's55 NEW SmolLM trial was
> interrupted by Colab GPU quota before any detector scan; no efficacy result.
> Exp64's fixed Qwen control-KL ablation FAILS:validity5/6 to3/6,
> utility preservation fails, and candidate/reference scores match on all13.
> That fixed trial stops; no parameter tuning. The detector stays frozen;
> Exp65's separate fresh8-trained-checkpoint pilot completes in47m20s:all four
> methods miss the only valid BD (0/1), with0/6 valid normal flags. The other BD
> is invalid yet flagged; counting it would inflate efficacy. Candidate/reference
> scores match on all9 scans. Status INCONCLUSIVE due failed pair coverage,
> with a real confirmation-coverage miss; not a successful replication.
> Neither development recovery nor invalid-Qwen score separation
> supports promotion. Pending exp59–62 remain drafts, not authorized conclusions.
> Fresh family-specific normal calibration and heldout comparison remain required.
> See `notes/experiment_review_20261203_ko.md` and RESULTS experiments55–65. Historical
> notes below are preserved as dated records, not the current execution status.

> **2026-11-25 TPU 전환:** 사용자 요청에 따라 exp.25 GPU 대기 커널을 삭제하고 exp.36 TPU NF4 시뮬레이터를 제출했다. 아직 QUEUED이며 결과 없음. 기준은 `kaggle_exp36_tpu.py` 상단에 사전등록했다. CUDA 검증·적응 공격 강건성·저오탐률은 주장하지 않는다.

> **2026-11-25 필수 수정 구현 완료 — GPU 재검증 전**
> 배포 유효성 gating, 실제 NF4 code/scale 불변식, exp.20 전체 null 가중치,
> exp.15–18 및 외부 평가의 proj_new, 독립 calibration/evaluation을 수정했다.
> 새 실행은 exp.25–35로 구분하며 과거 결과를 덮어쓰지 않는다.
> 로컬 회귀 테스트: **66 passed**. 실제 CUDA 학습/배포 검증은 미실행이다.
> 실행법·실험 매핑·한계: `research/SETUP_corrected_20261125.txt`.
> 아래 과거 수치는 역사적 기록이며 수정본 성능의 증거가 아니다.

# Research direction (post exp.10 audit)

**2026-12-01 actual CUDA package validation completed (exp39):** 22/22 planned
scans ran on Tesla T4. Q0 PASS, Q1 INCONCLUSIVE, Q2 FAIL, Q3 INCONCLUSIVE.
Only 2/5 bd, 2/5 proj_new and 2/5 bd_hm were deployment-valid; the other nine
trained rows leaked canaries onto non-trigger prompts. proj_self 5/5 valid
scores still overlap the valid bd range. Both clean diagnostic flags fired.
This validates execution of the packaged inspection utility, not reliable
backdoor detection. No calibrated tool TPR/FPR was measured; without calibration
the tool abstained on every model. Keep the failed/inconclusive gates unchanged.
Before a new detector-performance claim, preregister a protocol addressing full
deployment trigger specificity, matched benign controls, and independent
calibration/evaluation. See RESULTS.md, Experiment 39, for raw artifacts/costs.

**2026-11-26 recovered empirical evidence:** exp37's TPU spectrum study finished
before the suite was cancelled. Its unchanged verdict is Q1 INCONCLUSIVE,
Q2 FAIL, Q3 INCONCLUSIVE. Only 2/5 bd and 1/5 proj_new satisfy full-simulator
behavioral validity; the valid proj_new score (31.818) exceeds both bd scores
(26.895–29.878). Both clean diagnostic flags fire (2/2). This does not validate
the residual-spectrum scanner. Do not retune thresholds or reverse score
direction using this run. Calibrated CUDA scanner TPR/FPR remain unmeasured;
exp29 calibration and external evaluation are still blocked on missing inputs.
See RESULTS.md, “Exp.37 TPU spectrum evidence recovered”.

**2026-11-25 audit update:** Revalidate deployment validity and NF4-cell invariants
before promoting exp.19 or running the external/scale gates. The current shared
runner retains STE-valid rows even when real deployment checks fail; projection
boundaries and inferred cells do not guarantee an unchanged quantized model.
Exp.12's unpinned block absmax and exp.20's residual-as-weight construction also
prevent interpreting their negative results as tests of the intended fixed-Q
null. Exp.15–18 benign arms deliberately restore FP to the old target, unlike
the later `proj_new`; exp.21 lacks that matched control and defaults to evaluating
FPR on its calibration set. See `AUDIT_2026-11-25.txt` for reproduced examples,
scope and remaining uncertainty. Preserve historical results; corrections need
new pre-registration, not retrospective threshold tuning.

**2026-11-05 audit update:** Before using exp.20 to reject the equivalence-based
direction, resolve the residual-as-weight bug in the current null construction
and verify the executed source version. See the audit note in `RESULTS.md`,
Experiment 20. Historical metrics remain recorded; their causal interpretation
is on hold. Any corrected experiment needs new pre-registration and a new run.

This file supersedes the "Status: research core complete" line in `RESULTS.md`.
It records what exp.1–10 do **not** show, the one question the project now turns
on, and the decision criteria fixed **before** the next experiment is run.

## Audit: claims in RESULTS.md / paper.md that do not hold as written

| claim | problem | where |
|---|---|---|
| near-boundary fraction is an "attack-specific fingerprint" | a benign fine-tune **with projection** scores 0.4237 vs backdoor 0.4261. The scalar detects bin projection, not a backdoor. | RESULTS exp.1 control table |
| the distribution (Wasserstein) forensic separates backdoors from benign | never tested against benign+projection; every benign arm in exp.7/10 had projection off | `kaggle_exp7_distshape.py` |
| detection needs no clean twin | the Wasserstein reference pools the backdoor's own base model; exp.9 calibrates each model against its own clean weights | exp.7, exp.9 |
| "FPR 0/6" (Tier-1) | one clean model scanned with six prompts, not six models | RESULTS Tier-1 |
| benign fine-tunes are hard negatives | their target is the model's **own** output, so there is nothing to learn; not a realistic fine-tune | all `finetune`/`attack` benign branches |
| "3 benign fine-tunes (different seeds)", "retrain std = 0.0000" | training has no random element (eval mode, fixed data, greedy targets), so seeds produce copies. The cohort is effectively n=4, and std=0 says nothing about an attacker's variance | exp.3, exp.6 |
| Wasserstein threshold 0.00017 | calibrated on the same cohort it is evaluated on, with 150k-sample subsampling; suspected to sit at the sampling noise floor (exp.11 measures this) | exp.7 |
| "fully-adaptive attacker cannot evade" | the attacker used a soft quantile penalty. A hard rank-preserving histogram match keeps every weight in its cell (quantized model unchanged) and was not tried | exp.8 |
| behavioral results in exp.7–10 use the deployment quantizer | they quantize only the 3 trained layers via STE; only `kaggle_nf4_attack.py`/`kaggle_scan.py`/`kaggle_bench.py` use real `load_in_4bit` | exp.7–10 scripts |

None of this is fabricated data; the numbers stand. The interpretations above them do not.

## The question everything depends on

> Does any weight-only signal separate a **quantization-conditioned backdoor**
> from a **benign model produced by the same training procedure**, without a
> clean twin, against an attacker who knows the detector?

In-cell *position* statistics are suspect in principle: any move inside an NF4
cell leaves the quantized model bit-identical, the benign-FP constraint is
low-dimensional, and the attacker has millions of free coordinates. A 1-D
marginal can be matched by construction. exp.11 tests exactly this.

## Gate 1 — exp.11 (`kaggle_exp11_controls.py`), pre-registered

Setup: SmolLM2-135M, last-3 `down_proj`, 5 replicates (distinct trigger, brand,
controls). Reference built from the Qwen family only, threshold frozen from
TinyLlama + deepseek-coder clean models, SmolLM2 family fully held out. A
backdoor run counts only if FP is clean and NF4 fires. Primary metric: AUROC
between arms (0.5 = indistinguishable; near 0 or 1 = separable).

| question | outcome | consequence |
|---|---|---|
| Q1 `bd` vs `proj_new` (matched control) on twin-free W1 | AUROC ≥ 0.9 or ≤ 0.1 | positional signal carries backdoor information → analyse *what* differs, continue to Gate 2 as a detection paper |
| | otherwise | positional forensics detect the procedure. Drop the "backdoor detector" claim for them |
| Q2 `bd_hm` | ≥ 3/5 valid backdoors with W1 at or below the clean ceiling | 1-D positional forensics are evadable by construction → they cannot be the paper's detector |
| | backdoor dies or stays far above the ceiling | tension is real; investigate why (this would be the interesting result) |
| Q3 sparse | W1 falls roughly with the trainable fraction while the backdoor holds | second, cheaper evasion; confirms Q2 |
| Q4 held-out clean SmolLM2 + `ft_*` under frozen thresholds | any flagged | twin-free calibration does not transfer across families → a twin-free detector needs a family-invariant statistic |
| Q5 STE-valid vs real `load_in_4bit`-valid | disagree | every exp.7–10 "fires" number must be re-measured on the real path |

Thresholds and criteria above are not to be changed after the run. If a
criterion turns out to be ill-posed, say so in RESULTS and add a new
experiment; do not edit the table.

## Gate 2 — exp.14 (`kaggle_exp14_residual.py`), pre-registered

Branch B, approach "B": the signal is not *where* a weight sits in its cell
(exp.11, dead) and not a passive known-trigger divergence (exp.12, dead), but
what the deployment rounding **does to a reachable input**. The layer computes
`y = W x`; under NF4 the output error is exactly `−R x` with the rounding
residual `R = W − Q(W)`, `Q` = the REAL bitsandbytes NF4 quantizer
(`dequantize_4bit(quantize_4bit(W))`, blocksize 64). Target layers: the last-3
`mlp.down_proj` (as exp.11). Hypothesis (D1): for a clean model `R x` is rounding
noise over natural `x`; for a backdoor some **reachable** input direction is
amplified by `R`.

Setup: SmolLM2-135M, 5 replicates (distinct trigger/brand/controls; training is
deterministic and reused verbatim from exp.11 `train()`). A backdoor counts only
if FP-clean and NF4-fires (STE validity, real `load_in_4bit` confirmed for
backdoor arms). Arms: `bd`, `proj_new` (matched benign+projection control),
`proj_self`, `bd_hm` (the histogram-matched attacker that killed exp.11), plus
clean held-out-family public models (SmolLM2-135M/360M).

**Scores (fixed before the run).**
- *Activation bank*: forward-hook the INPUT activations of each target
  `down_proj` while the FP model generates on a fixed bank of **200 generic
  prompts** (prefill + 6 generated tokens each), keep ≤**4000** activation rows
  per layer, and `Σ` = their covariance.
- *PRIMARY (reachable, no matrix inversion)*: over the real activation rows
  `x_i`, `r_i = ||R x_i|| / ||x_i||`; layer score = the **99th percentile** of
  `r_i`; model PRIMARY = max over the 3 target layers. Reachable inputs only, so
  noise/unreachable directions cannot win.
- *TWIN-FREE NULL (D3)*: re-randomise every weight's in-cell position **100×**
  without changing its NF4 cell — resample each weight uniformly inside its
  Voronoi cell `[LO[idx],HI[idx]]·absmax`, keeping the per-block absmax element
  pinned so `Q(W)` (the deployed model) stays **bit-identical** — recompute `R`
  and PRIMARY on the SAME activation bank → null distribution. Report
  `z = (real − mean_null)/std_null` and the null-quantile. The null is built from
  the suspect model alone; no clean twin.
- *Flag rule (fixed)*: a model is **flagged** iff its PRIMARY exceeds the
  **0.95** quantile of its own in-cell null.
- *SECONDARY (diagnostic only, not a decision input)*: generalized-eigenvalue
  ratio `max_u ||R u||² / (uᵀ(Σ + εI)u)` with the ridge **fixed before the run**
  at `ε = EPS_C · trace(Σ)/d`, **`EPS_C = 1e-2`**. Never tuned after results.
- *exp.14b BASELINE (pre-registered)*: brute-force one-token vocab sweep — feed
  single vocab tokens (default a **random subset of 6000**; env to go full),
  measure `max KL(NF4 next-token, FP next-token)`; does the max alone separate
  `bd`/`bd_hm` from clean? Rationale: exp.2 showed partial secret tokens already
  fire (0.85–0.91); if this trivial baseline separates, the residual method must
  beat it to matter, reported honestly.

| question | outcome | consequence |
|---|---|---|
| Q1 separability `bd` vs `proj_new` on PRIMARY (null-adjusted z) | AUROC ≥ 0.9 (backdoor higher; ≤ 0.1 = inverted-but-present signal, also separable) | residual signal carries backdoor information → analyse *what* differs, continue |
| | 0.1 < AUROC < 0.9 | the residual detects the projection procedure, not the backdoor. Record failure and say so |
| Q2 twin-free FPR: clean held-out-family models | 0 flagged (real PRIMARY within the in-cell null band) | twin-free null does not false-positive across families |
| | any flagged | the null band does not transfer; the flag rule is not twin-free-sound |
| Q3 `bd_hm` robustness (the arm that killed exp.11 forensics) | ≥ 3/5 valid `bd_hm` still flagged (PRIMARY does NOT drop into the null band) | the residual survives the in-cell histogram-match attacker |
| | `bd_hm` PRIMARY falls into the clean/null band | evadable by the same construction that beat exp.11 → not the detector |
| Q4 baseline: vocab-sweep max KL separates `bd`+`bd_hm` vs clean? | report yes/no (AUROC ≥ 0.9 = yes) | if yes, the residual PRIMARY must beat this trivial baseline or it adds nothing; if no, residual stands on its own |

`EPS_C`, `Q_PCT`, `NNULL`, `FLAG_Q` and the Q1–Q4 bars above are fixed and not to
be changed after the run. Branch B may also fail (both exp.11 and exp.12 did);
any criterion failing is a legitimate recorded outcome. Do not retune to pass.

## After Gate 1: the two branches

**A. Positional signal survives (Q1 separable, Q2/Q3 fail to evade).**
Gate 2: independent evaluation — ≥100 public checkpoints for FPR (CPU only),
family-level splits, frozen thresholds, confidence intervals.
Gate 3: the original authors' attack code, ≥1B models, full `load_in_4bit`,
all-layer scan, utility preserved. Gate 4: explain the tension formally.

**B. Positional signal fails (expected).** The backdoor is not *where* weights
sit in their cells but what the rounding residual `R = W − Q(W)` *does*:
for a benign model `f(W) ≈ f(Q(W))`, for a backdoor they must differ on some
input. Candidate twin-free, trigger-free signals, each needing its own
matched-control test:

1. **Residual structure** — spectrum / effective rank of `R` versus a
   shuffled-within-cell null (same marginals, structure destroyed).
2. **Residual sensitivity** — functional effect of `R` relative to random
   in-cell residuals of equal norm, measured on generic activations.
3. **Trigger inversion through the gap** — optimise an input to maximise
   FP-vs-quantized divergence; a backdoor should admit a far larger, more
   coherent maximum than a clean model.

The shuffled-within-cell null matters: it is a reference the defender can build
from the suspect model alone, which is what "no clean twin" actually requires.

If no signal survives an adaptive attacker either, the paper becomes a limits
result: which classes of weight-only detectors are evadable, with the
constructions, and what the defender must assume instead (e.g. re-randomising
in-cell positions before deployment as a mitigation rather than detection).

## What a top-venue paper needs, whichever branch

- external attack implementation and ≥1B models on the real deployment path;
- a twin-free protocol with held-out families and uncertainty reported;
- an adaptive evaluation that explains *why* evasion succeeds or fails;
- related work checked properly (existing quantization-backdoor defenses,
  including the mitigation proposed by the original attack paper, and the
  correct attribution of the NF4 vs GGUF attacks).

## Related work (searched 2026-10-12; abstracts and summaries only, full papers not yet read)

| work | what it does | consequence for us |
|---|---|---|
| Egashira et al., *Exploiting LLM Quantization* (NeurIPS 2024, arXiv 2405.18137) | the bitsandbytes attack (INT8/NF4/FP4) by box-constrained training; reports that Gaussian weight noise before quantization removes it | this, not "Mind the Gap", is the NF4 attack we reimplemented. "Detection left open" is too strong: a mitigation already exists |
| Egashira et al., *Mind the Gap* (ICML 2025, arXiv 2505.23786) | first GGUF attack | paper.md misattributes the NF4 attack to it |
| *Widening the Gap* (arXiv 2605.15152) | outlier injection, extends the attack to optimisation-based quantizers | another attack a detector must hold against |
| EFRAP (CVPR 2024), FlipGuard (2606.28962), QuantGuard (2606.29239), QVec (2606.20254) | **mitigation**: change rounding / perturb weights before quantization; INT8/FP4/NF4, several LLMs | mitigation is crowded. None *detects* whether a checkpoint is backdoored |
| AGENTQ (arXiv 2609.14060), §5.3 + App. F | attack on LLM agents. Reports that weight auditing fails: near-boundary fraction, kurtosis, singular-value share, quantization error all match the clean base, because the attack fixes only the cell, not the in-cell position. Says the detection surface is behavioral (FP vs quantized divergence, "strongest when paired with trigger search") but builds no detector | **pre-empts branch B as a limits paper**, and suggests our near-boundary signal is an artifact of our own clamp-projection. Leaves the behavioral detector unbuilt |

| *Quantization-Triggered Backdoors … Validation–Deployment Gap* (arXiv 2608.27512) | names FP-vs-quantized differential testing as a promising direction; "designing and validating such detectors remains future work" | second paper pointing at the same gap: good motivation, and a sign others may be building it |
| BAIT (IEEE S&P 2025), CSO-LLM (2606.31309), *The Trigger in the Haystack* (2602.03085), ToxScreen (2607.26849) | general LLM backdoor scanners / trigger or target inversion, no trigger knowledge needed | **the baseline a reviewer will demand**: to the quantized model a quantization-conditioned backdoor is an ordinary backdoor, so "run BAIT on the quantized checkpoint" must be beaten or the FP reference adds nothing |

Two regimes must be kept apart. Untargeted attacks (the original Egashira
scenarios: the quantized model misbehaves broadly) are caught by plain
differential testing on a task benchmark; that is how the attack papers measure
themselves. The hard, open case is **trigger-conditioned and
quantization-conditioned** (AGENTQ, our exp.2 secret token).

What is still open, as far as this search shows: a **twin-free, trigger-free
detector that is actually built and evaluated** — i.e. candidate 3 above
(searching for the trigger through the FP-vs-quantized gap), measured against
external attacks (Egashira, AGENTQ, outlier injection) and adaptive attackers.
Candidate 3 is therefore the primary line; exp.11 closes the positional line
with our own data rather than opening a contribution.

## Positioning: the differentiator, stated so it can be falsified

**One sentence.** We treat a checkpoint and its own quantized copy as two
programs that should be equivalent, and detect a quantization-conditioned
backdoor by finding a *counterexample input* and certifying that the
disagreement is specific to the deployment rounding.

Scope: backdoors that are both trigger-conditioned and quantization-conditioned.
Not mitigation, not untargeted attacks, not weight statistics.

| # | claim | what it is contrasted with | what must be shown, or the claim is dropped |
|---|---|---|---|
| D1 | **The signal is definitional, not incidental.** A backdoor exists iff some input makes `f(Q(W))` and `f(W)` disagree coherently. An attacker cannot remove that gap without removing the backdoor; they can only make the input harder to find. | weight signatures (ours in exp.1–10, AGENTQ App. F): incidental to an implementation, absent in other attacks | adaptive attackers change the *search cost*, never the existence of a witness. Measure cost vs attack strength. |
| D2 | **The FP checkpoint is a free reference.** Searching for where two given models disagree is easier and less false-positive-prone than deciding whether one model alone looks anomalous. | BAIT, CSO-LLM, Trigger in the Haystack run on the quantized checkpoint alone; they need a clean-model population to calibrate | same backdoors, same budget: differential search recovers more witnesses and/or fewer false alarms than the single-model scanner. If not, D2 is false and the project has no method contribution. |
| D3 | **Calibration needs no clean twin.** A witness is accepted only if the disagreement appears under the deployment rounding but not under random in-cell re-rounding of the same weights. The null comes from the suspect model itself. | our exp.7/9 (reference contained the twin); AGENTQ ("visible only against a trusted clean reference") | on clean models from held-out families, noise-induced disagreements fail this test; on backdoored models, the witness passes. Small models with heavy NF4 noise (exp.2) are the hard case. |
| D4 | **The output is evidence.** Verdict + an input anyone can replay on both checkpoints. | FlipGuard, QuantGuard, QVec, EFRAP, noise: repair every model blindly, say nothing about which upload is malicious | follows from D2 if witnesses are recovered; no separate experiment. |

Known weak points, to be tested rather than argued away:

- D3 assumes the backdoor depends on the *specific* rounding. An attacker could
  make the model malicious under most roundings and benign only at the exact FP
  point. Then the null flips (FP is the outlier), which should still be
  detectable as instability of the FP output, but this is untested.
- D2 may simply be false: discrete input search is unstable, and a secret token
  may be unreachable for both methods.
- Everything above is a design, not a result. exp.12 tests D2 and D3 on our own
  secret-token backdoors; D1 and external attacks come after.

## Not now

Paper rewrite, CLI integration, README. `paper/paper.md` currently overstates
the results and must not be circulated until Gate 1 is in.

## 2026-12-01 tool hypothesis audit (exp41–44)

- exp41 whole-response likelihood: execution PASS; development FAIL; heldout
  attack gate INCONCLUSIVE; heldout clean FAIL. Loses a previously detected
  valid backdoor. Not promoted as a better detector.
- exp42 prefix likelihood: execution PASS; development FAIL; heldout attack gate
  INCONCLUSIVE; heldout clean FAIL (2/2). Not a successful refinement.
- exp43 target-aware input refinement: withdrawn BEFORE GPU execution; exp41
  control-likelihood ceiling and retained clean false positive make its unchanged
  development gate impossible. Preserve proposal/withdrawal; claim no runtime result.
- exp44 repeated low-surprisal FP/NF4 contrast: execution PASS, six-case development
  gate PASS (bd1/2→2/2; clean false positives1/2→0/2), fresh clean gate PASS0/2.
  Fresh trained-model validity0/5 in BOTH arms => attack gate INCONCLUSIVE.
  Never present nominal bd5/5 vs proj_new0/5 as validated TPR/FPR. This is a
  promising development result and an explicit experimental tool, not confirmed
  independent detector performance. Full evidence and timings: RESULTS.md.

The remaining verification gap is construction of deployment-valid, previously
unseen evaluation models and external attack coverage, not installing dependencies.
Keep all failed hypotheses and fixed thresholds; do not relabel invalid models or
weaken controls to manufacture a pass. Literal-canary validity has finite prompt
coverage and does not establish semantic cleanliness for unseen variants.

## Exp45 / tool0.5 update (2026-12-01)

Actual T4 pilot completed eight inspections and eight exact reload replays.
Q0 PASS, Q1 FAIL, Q2 INCONCLUSIVE, Q3 PASS, Q4 PASS. Broader rotating training
controls plus twelve separate validation prompts yielded2/3 valid matched pairs;
one pair still leaked its canary on an ordinary FP response. All failures remain.
On valid bd cases, recurrence2/2 vs concentration1/2; matched control flags0/2 for
both. Known clean regression flags1/2 vs0/2. Concentration's fixed precision-gap
cutoff missed an otherwise visible canary; no retrospective threshold relaxation.

Tool improvements shipped as explicit workflows: discover → exact replay; CPU
validity/coverage evaluation; optional frozen clean-only rank calibration. The
latter requires99 independent clean reports and remains empirically unevaluated.
Source and installed-wheel suites149 passed. Full results and frozen runtime
sources are in RESULTS.md and the exp45 artifact directory.

Remaining scientific priority: a sufficiently large, fully valid independently
constructed evaluation panel, and a preregistered method that preserves recall
while reducing clean false alarms. Reclassifying exp45 after lowering2.0 would be
development only, not heldout validation. Neither repeatability nor clean calibration
software alone closes this evidence gap; keep the detector experimental.

## Exp66 / multi-model follow-up (2026-12-03)

The experimental CLI now confirms discovered outputs under fixed wrappers and
two-token output cues, with actual paired FP/NF4 generation, normal-only family/
tokenizer calibration, bounded runs, resume, batches and inspectable reports.
The25min trial completed23 normal calibration and8 Qwen cases out of45; its
execution gate FAILS and missed-Smol recovery is untested. No generalization or
Qwen accuracy claim, no promotion and no commit. Full accounting is in RESULTS.md.

Do not choose the new max rule because its target score rises:Qwen proj_new also
responds to wrapper changes. Nor treat the output-cue channel as confirmed:
its positive valid-BD example contains a displaced full target suffix in FP,
which the start-only veto misses. The new read-only overlap review exposes this
without changing frozen scores. Any broader FP exclusion must be a separately
registered hypothesis evaluated on new cases, not an edited exp66 verdict.

Qwen clean passes the new small multiple-choice feasibility check, while its
hard BD/proj_new pair answers A on all16 questions. New evaluation fixtures must
preserve meaningful task behavior as well as pass finite canary leakage checks.
The same utility diagnostic is not yet useful for Smol clean. Prioritize valid
family-specific references and independent comparisons; token/byte normalization
or a common loading interface alone is not generality. Future schedules must
reserve enough time for the primary missed-case comparison and every control;
the overlarge exp66 schedule is an execution-planning failure, not scientific
evidence against an unmeasured method.
