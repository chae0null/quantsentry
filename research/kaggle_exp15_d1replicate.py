# exp.28/15 — corrected successor of exp.15; original source is archived.
# PRE-REGISTERED in qs_search.py before execution: 5 bd + 5 proj_new,
# real deployment validation mandatory; missing valid models => INCONCLUSIVE.
# Q1 AUROC>=.9 on the fixed nextkl surrogate score. No fitted FPR threshold.
# Full float32 model: 1.5B needs more memory than the historical fp16 script.
from qs_search import run

if __name__=="__main__":
    run(mode="nextkl",mid="HuggingFaceTB/SmolLM2-135M-Instruct",variant="15")
