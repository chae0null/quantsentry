# exp.31 — corrected scale replication. PRE-REGISTERED: five reps, NNULL=100,
# Q1 bd/proj_new AUROC>=.9; Q2 zero clean flags; Q3 >=3/5 valid bd_hm flagged.
# Any missing valid trained arm -> INCONCLUSIVE. Flags are diagnostic, not
# calibrated model-level FPR. Full FP32 training/deployment source; GPU memory
# requirement must be measured, no claim this fits a T4. No parameter sweeps.
import os
import qs_core as qs

if __name__=='__main__':
    qs.configure(mid='Qwen/Qwen2.5-1.5B-Instruct',nl=3)
    root=os.environ.get('QS_OUT_DIR','/kaggle/working')
    qs.run_spectrum_experiment(['bd','proj_new','proj_self','bd_hm'],5,
        ['Qwen/Qwen2.5-0.5B-Instruct','Qwen/Qwen2.5-1.5B-Instruct'],
        out=os.path.join(root,'exp31_results.json'),tmp=os.path.join(root,'exp31_tmp'),nnull=100)
