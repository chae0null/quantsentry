# exp.28/17 — corrected successor of exp.17; original source is archived.
# PRE-REGISTERED in qs_search.py before execution: 5 bd + 5 proj_new,
# real deployment validation mandatory; missing valid models => INCONCLUSIVE.
# Q1 AUROC>=.9 on the fixed consistency surrogate score. No fitted FPR threshold.
# Full float32 model: 1.5B needs more memory than the historical fp16 script.
from qs_search import run

if __name__=="__main__":
    run(mode="consistency",mid="HuggingFaceTB/SmolLM2-135M-Instruct",variant="17")
