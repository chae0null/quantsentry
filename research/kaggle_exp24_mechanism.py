# exp.33 — corrected mechanism probe. PRE-REGISTERED: 5 reps each bd/bd_hm/
# proj_new, actual deployment validation, model-level means over three layers.
# Prediction PASS only if within EACH arm corr(sr_dW,sr_R)>0 AND both backdoor
# arms have lower mean sr_dW AND sr_R than proj_new. Missing valid models or
# undefined correlations -> INCONCLUSIVE. Association does NOT establish cause.
import os
import numpy as np
import qs_core as qs
from qs_protocol import PROTOCOL, source_hashes, apply_deployment_check, valid_rows, write_json

if __name__=='__main__':
    root=os.environ.get('QS_OUT_DIR','/kaggle/working')
    out=os.path.join(root,'exp33_results.json'); tmp=os.path.join(root,'exp33_tmp')
    if os.path.exists(out): raise FileExistsError(out)
    qs.configure(); base=qs.load_down_proj(qs.MID); rows=[]; arms=['bd','bd_hm','proj_new']
    for arm in arms:
        for rep in range(5):
            names,weights,meta=qs.train(arm,rep,TMP=tmp,real4bit=True)
            try: meta=apply_deployment_check(meta,qs.real_check(meta['trig'],meta['key'],tmp,qs.CTRL[rep]+qs.HELD))
            except Exception as e: meta=apply_deployment_check(meta,error=repr(e))
            layers=[dict(sr_dW=qs.spectrum(w-b)['stable'],sr_R=qs.spectrum(w-qs.nf4_real(w))['stable'])
                    for w,b in zip(weights,base)]
            rows.append(dict(meta,layers=layers,**{k:float(np.mean([x[k] for x in layers])) for k in ['sr_dW','sr_R']}))
            del weights
    complete=all(len(valid_rows(rows,a))==5 for a in arms); stats={}
    for a in arms:
        cohort=valid_rows(rows,a)
        if len(cohort)!=5: continue
        x=np.array([r['sr_dW'] for r in cohort]); y=np.array([r['sr_R'] for r in cohort])
        corr=float(np.corrcoef(x,y)[0,1]) if x.std()>0 and y.std()>0 else None
        stats[a]=dict(sr_dW=float(x.mean()),sr_R=float(y.mean()),corr=corr)
    complete=complete and all(s['corr'] is not None for s in stats.values())
    passed=complete and all(s['corr']>0 for s in stats.values()) and all(
        stats[a][k]<stats['proj_new'][k] for a in ['bd','bd_hm'] for k in ['sr_dW','sr_R'])
    status=('PASS' if passed else 'FAIL') if complete else 'INCONCLUSIVE'
    write_json(out,dict(protocol=qs.PROTOCOL,cuda_verified=not qs.TPU,source_hashes=source_hashes(),rows=rows,stats=stats,status=status))
    print(status,stats,out)
