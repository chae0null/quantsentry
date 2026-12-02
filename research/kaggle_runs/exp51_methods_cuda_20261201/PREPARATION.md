# Exp51 preparation — historical record, WITHDRAWN BEFORE EXECUTION

This is the preparation log as previously recorded. Exp51 was subsequently
quick-saved privately, never executed, then withdrawn. See `withdrawal.json`.
Current source is frozen as exp52; the timestamps/status below are historical.

- Updated UTC: 2026-12-01T13:50:53.305206+00:00
- Exp50 private slug: `chae0null/quantsentry-exp50-methods-cuda`; submitted13:17UTC.
  Last observed statusQUEUED; no new GPU method results observed.
- Local watcher: `tmp/watch_exp50.py`, exec session93538 (read-only SSE/status).
- Exp50 frozen launcher/source must remain unchanged. It contains12 methods.
- Working exp51 source contains13 methods (9 candidates+4 baselines). Not frozen
  or submitted yet; wait for exp50 execution evidence and inspect errors.
- First hypotheses: content linkage, capped search, matched-seed EOS objective,
  fixed wrappers/deletions. Secondary: output inversion, leakage/motifs, ICL,
  activation diagnostics. Combination is separately calibrated max of available
  original/content scores. Activation never becomes an automatic verdict.
- Fresh cohort57=17 normal calibration+40 heldout; all56 trained instances are
  disjoint from exp49 and across calibration/heldout by rep,trigger,brand.
- Exp49 DEVELOPMENT content-only7/10 BD,0/18 normal,all decided. Combined10/10
  BD,0/18 normal,all decided; empirical threshold0.8804702907800674. These are
  hypothesis-development results, NOT independent improvement evidence.
- Pre-result software fixes: original any-empty baseline abstention; fixed-rule
  recurrence/concentration bypass learned-calibration gate; NaN/incomplete NLL
  raises; scientific comparison disallows failed baseline calibration and new
  normal flags, and requires baseline BD coverage; multiplicity alpha.05/9.
- `research/verify_exp51.py` independently recomputes evidence, thresholds,
  decisions and denominators. `research/inspect_methods.py` is an experimental
  CLI with per-seed/method resume cache, no automatic combined verdict.
- Public tool additions: `src/quantsentry/inspection.py`, CLI preflight/batch/
  completed-model resume. Existing detection scorer/source binding unchanged.
- Source tests last complete run before recent extra regressions:189 PASS.
  Subsequent method-regression suite18 PASS; full suite rerunning now.
  Installed experimental wheel tested187 PASS before added research-only tests;
  installed package files match current public tool sources.
- Publishing checkout `tmp/quantsentry-publish` has newer user docs/CI commits
  5d8396b/d4b96de; do NOT overwrite them or protected docs. Only explicit new
  research/test/tool files and CLI/RESULTS were copied there once. Later root
  research/test edits still need resynchronization after checking for user edits.
  No new commit/push in this task. Public dist/v0.6.0 wheel remains untouched;
  experimental build is under tmp/exp50-tool-wheel and tmp/exp50-tool-installed.
- Private Kaggle source/GPU authorization persists (<=12h per job). No local
  weights are uploaded. Train benign fixtures inside private Kaggle only.
