# Changelog

## 0.5.0

- Add `confirm`: reload the same FP32/NF4 checkpoint and replay exact saved inputs;
  mismatches abstain and record their cause.
- Bind tokenizer files, model files, search configuration and implementation hashes
  in new behavior evidence. Retain explicit legacy digest scope for older reports.
- Add clean-only `calibrate-concentration` / `assess-concentration` with fixed
  alpha=.01, at least 99 independent references, duplicate/overlap rejection and
  conservative tie handling. Calibrated detection performance is not yet measured.
- Add `evaluate`: recompute deployment validity, preserve invalid cases and
  abstentions, report conditional rates, uncertainty and coverage separately.
- Complete exp45: 8/8 discoveries reproduced after model reload; two of three
  trained pairs were valid. Concentration missed one of two valid backdoors that
  recurrence detected, while reducing clean regression flags from 1/2 to 0/2.
  Preserve the failed generator gate and inconclusive formal performance gate.
  Historical experiment launchers and their original hashes remain frozen.
- Run CI against the built, installed package on Python 3.10–3.12.

## 0.4.0

- Package actual CUDA spectrum and trigger-free behavior inspection as explicit
  experimental commands, with batch evidence and failure reporting.
- Add repeated NF4 concentration and preserve unsuccessful contrastive alternatives.
- Record exp39–44 CUDA outcomes, including invalid evaluation constructions and
  failed/withdrawn hypotheses. Independent attack detection accuracy remains open.
- Replace the old NumPy/NPZ `spectrum` prototype with local safetensors inspection.
  The old `--nnull` interface is replaced by the fixed research protocol.
