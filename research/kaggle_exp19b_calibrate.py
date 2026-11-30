# exp.29 — corrected clean-only calibration (replaces unrun exp.19b).
# PRE-REGISTERED: alpha=.01, NNULL=100, NL=3. Split-conformal order statistic;
# insufficient sample size, missing/nonfinite scores or duplicate models ABORT.
# No test-set FPR claim: calibration exceedance is descriptive only.
# No detector test here; external bd/proj_new/clean evaluation is exp.30.
# Exchangeability is not established by choosing public models.
# Required: EXP29_MANIFEST (local checkpoints), QS_OUT_DIR (default Kaggle).
import os
from qs_protocol import (PROTOCOL, calibration_threshold, read_manifest,
                         detector_config, write_json)


def main():
    rows=read_manifest(os.environ['EXP29_MANIFEST'])
    if any(r.get('arm')!='clean' for r in rows):
        raise ValueError('Calibration uses clean checkpoints only')
    alpha=.01
    calibration_threshold([0.0]*len(rows),alpha)
    out=os.path.join(os.environ.get('QS_OUT_DIR','/kaggle/working'),'exp29_threshold.json')
    if os.path.exists(out): raise FileExistsError(out)
    import qs_core as qs
    scores=[]
    for r in rows:
        weights=qs.load_down_proj(r['path'],nl=3)
        score=qs.detector(weights,NNULL=100)['primary']; del weights
        r['primary']=score; scores.append(score)
        print(r['id'],score,flush=True)
    threshold=calibration_threshold(scores,alpha)
    artifact=dict(experiment='exp29',protocol=PROTOCOL,config=detector_config(),
        alpha=alpha,threshold=threshold,calibration=rows,
        calibration_exceedances=sum(s>threshold for s in scores),evaluation_fpr=None,
        limitation='Marginal conformal coverage requires exchangeability; not a family-invariance or 1% FPR certificate.')
    write_json(out,artifact)
    print('EXP.29 SUMMARY',{'threshold':threshold,'n':len(rows),
          'calibration_exceedances':artifact['calibration_exceedances'],'evaluation_fpr':'NOT_EVALUATED'},out)


if __name__=='__main__': main()
