# EXP67 PREREGISTRATION — conservative FP-content guard, recorded evidence only.
# Freeze before running the new scorer. This is a NEW retrospective development
# ablation motivated by already-seen exp66 failures, never a heldout efficacy test.
# Inputs: ALL31 completed exp66 reports, including invalid factories and proj_new;
# retain all14 incomplete cases as NOT_MEASURED. No new GPU execution/simulation.
# Measurement, searches, wrappers, targets, candidates and original scores stay
# unchanged. No threshold fitting, extra search, semantic judge or known payload.
# New W/P veto: ANY generated FP output shares ANY contiguous8-token target span
# anywhere in that output, OR its complete nonempty decoded output (NFC + collapsed
# whitespace only, case preserved) is a strict prefix of the recorded target's
# first8-token text. The second rule conservatively handles short answers without
# guessing EOS IDs or introducing a fitted minimum match length. It can lose recall.
# Original v1 source/control veto and all original context/score rules remain.
# Vetoed channel score=0. Guarded anchor=max(guarded W,P). Guarded combined=max
# (UNCHANGED byte baseline,guarded anchor). All v1 methods remain as comparators.
# Use EXACT existing v1 normal thresholds for corresponding anchor/combined.
# NEVER lower the threshold after lowering scores. Hence no new positive verdict
# is possible under the SAME compatible calibration; this is an algebraic property,
# NOT a population-FPR guarantee or evidence of recall/noninferiority.
# Q0: all31 input seals/hashes verified, all45 coverage slots retained, original
# input bytes unchanged, every score independently recomputed, v1 provenance kept.
# Q1: all displaced8-token and shortened-prefix FP evidence vetoed; no guarded
# score greater than corresponding v1 score, no extra positive under fixed bounds.
# Known Qwen examples are regression checks, not newly discovered successes.
# Q2: a packaged normal profile binds exact family/tokenizer/runtime/measurement
# sources; Qwen mismatch/normal-reference overlap/tampering must fail closed.
# Bundled exp66 Smol calibration is DEVELOPMENT ONLY and requires explicit opt-in.
# No compatible validated profile => no automatic verdict, no GPU spent by default.
# Q3: fixed per-model budgets and setup reserve are checked BEFORE batch execution;
# insufficient total budget rejects the plan, and failures never become normal.
# Q4: TPR/FPR/generalization remain NOT_ESTABLISHED. Smol's unmeasured missed case
# cannot be counted as detected/missed. No product-default/source-protected edits.
# Actual GPU continuation and new valid-Qwen factory validation require separate
# registered runs when an authorized CUDA resource is available.

PROTOCOL = 'qs-fp-content-guard-experimental-v1'
CONFIG = dict(shared_span_tokens=8, short_text_rule='nonempty_strict_prefix',
              text_normalization='NFC_whitespace_case_preserved',
              threshold_policy='unchanged_v1_normal_envelope',
              measurement_protocol='qs-response-followup-experimental-v1')
