# EXP47 PREREGISTRATION — full criteria and fixed cohort in qs_exp47_protocol.py.
# Q0 CUDA+immutable validity-before-score+normal calibration-before-heldout, no errors.
# Q1 >=8/16 BOTH-valid new bd/proj_new pairs, all8 fresh benign controls valid;
# calibration needs clean base and>=4 each normal fine-tune/projection/proj_new.
# Q2 fewer misses than at least one budget-matched6-search baseline, no more misses
# than either, and no more false positives in ANY heldout normal construction type.
# Q3 one-sided paired discordance p<=.025 for each improved baseline (2 planned
# comparisons); otherwise statistical improvement NOT_ESTABLISHED.
# Q4 all3 known out-of-scope architectures explicitly abstain. No silent transfer.
# Fixed60-case plan, no dynamic resampling: plan() is canonical (56 trained,
# clean135M reference,3 out-of-scope references).16 heldout matched pairs.
# All labels frozen before scanning; max-normal threshold uses normals only.
# Correlated normal references do not imply a 1% FPR guarantee. All failures retained.
from qs_exp47_runner import run

if __name__=='__main__':run(smoke=False)
