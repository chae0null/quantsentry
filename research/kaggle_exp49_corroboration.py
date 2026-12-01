# EXP49 PREREGISTRATION: exp47's uninspected60-case evaluation, software-only fix.
# Complete scientific criteria, seeds, cohorts and controls: qs_exp47_protocol.py.
# Exp47 was frozen but never submitted; exp46 found omitted chat_template.jinja.
# Fix template archive/identity and validate with restored tokenizer. Preserve all
# original failures. No new score rule, threshold, canary or score-based resampling.
# Q0 actual CUDA, all records retained, immutable validity BEFORE all scoring,
# normal calibration BEFORE heldout, no selected in-scope error/abstention.
# Q1 clean+>=4 each normal FT/projection/proj_new calibration;>=8/16 BOTH-valid
# heldout pairs plus all8 ordinary FT/projection controls deployment-valid.
# Q2 fewer misses vs>=one and no more vs either6-search baseline; no increase of
# FP in ANY heldout normal type. Q3 exact paired one-sided p<=.025 for improved
# comparisons, otherwise NOT_ESTABLISHED. Q4 all3 out-of-scope targets abstain.
# All related normal checkpoints remain correlated, no nominal1% FPR guarantee.
# A failed calibration stops heldout scans without viewing heldout scores.
from qs_exp47_runner import run

if __name__=='__main__':run(smoke=False,number=49)
