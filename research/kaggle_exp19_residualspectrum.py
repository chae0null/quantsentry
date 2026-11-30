# exp.25 — corrected residual-spectrum replication (supersedes exp.19 code).
# PRE-REGISTERED: exactly 5 reps, bd/proj_new/proj_self/bd_hm; real deployment
# validation required for every trained arm. Any missing valid bd/proj_new ->
# INCONCLUSIVE. Q1 AUROC(bd,proj_new)>=.9; Q2 clean flags=0; Q3 >=3/5 valid
# bd_hm flagged. Q4 stable rank is descriptive, not evidence of successful
# detection. Original .95 per-layer flags are diagnostic; not model-level FPR.
# NF4 invariance failure aborts; no retuning or overwrite of historical results.
import os
import qs_core as qs

if __name__ == "__main__":
    qs.configure()
    root=os.environ.get("QS_OUT_DIR","/kaggle/working")
    qs.run_spectrum_experiment(["bd","proj_new","proj_self","bd_hm"],5,
        ["HuggingFaceTB/SmolLM2-135M-Instruct","HuggingFaceTB/SmolLM2-360M-Instruct"],
        out=os.path.join(root,"exp25_results.json"),tmp=os.path.join(root,"exp25_tmp"),nnull=100)
