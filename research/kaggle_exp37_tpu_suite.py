# exp.37 — TPU simulator replication of ALL corrected locally-runnable studies.
# PRE-REGISTERED, before execution: exact settings/criteria in each selected
# script are retained; no reps/steps/null counts reduced. Five trained reps per
# arm, mandatory proj_new and full-linear TPU simulator validation throughout.
# Fixed execution order in qs_suite_protocol.JOBS; same deterministic cohort
# reused across methods (paired comparison, NOT additional independent models).
# Calibration/external are BLOCKED_MISSING_INPUT until real manifests exist.
# Preflight failure stops all runs. Other execution errors retained and next
# study attempted. Runtime completion is NOT scientific PASS. Partial rows or
# invalid validation never produce PASS. Immutable sources/hashes in bundle.
# New TPU protocol: all NF4 paths are tensor simulation, no CUDA validation.
# Host operations: SVD/eigensolvers, histogram matching/sort, RNG and weight
# features. Models and PGD/search operate on TPU. CROWN is NOT evaluated on TPU;
# exp27 counterpart is PGD-only with certificate status NOT_EVALUATED.
# exp35 utility-generation diagnostics omitted (not part of its Q1/Q2/Q3).
# No statistical independence claim across repeated methods using same cohort.
import os,sys,json,subprocess,runpy,traceback,shutil
from pathlib import Path
from qs_suite_protocol import JOBS,BLOCKED,classify,residual_summary


def child(job):
    os.environ['QS_BACKEND']='tpu_sim'; os.environ['PJRT_DEVICE']='TPU'
    import torch_xla.runtime as xr
    if xr.device_type()!='TPU': raise RuntimeError('TPU required; no CPU fallback')
    import qs_core as qs
    qs.PROTOCOL='qs-exp37-tpu-nf4-simulator-v1'
    name,script,output=next(j for j in JOBS if j[0]==job)
    runpy.run_path(str(Path(__file__).parent/script),run_name='__main__')
    target=Path(os.environ['QS_OUT_DIR'])/output
    if not target.exists(): raise RuntimeError('Expected experiment output missing')
    data=json.loads(target.read_text())
    data.update(suite='exp37',study=name,cuda_verified=False,protocol=qs.PROTOCOL,
                limitation='NF4 tensor simulator on TPU; no bitsandbytes deployment equivalence claim')
    if name in ['residual','pgd']:
        data['summary']=residual_summary(data['rows'],'z' if name=='residual' else 'primary')
    if name=='pgd': data['certificate_status']='NOT_EVALUATED_ON_TPU'
    if name=='adaptive':
        data['summary']=json.loads((target.parent/'exp32_summary.json').read_text())
    if name=='mechanism': data['summary']={'Q1':data['status']}
    target.write_text(json.dumps(data,indent=2))


def main():
    root=Path(os.environ.get('QS_OUT_DIR','/kaggle/working/exp37')); root.mkdir(parents=True,exist_ok=True)
    status_path=root/'suite_status.json'
    if status_path.exists(): raise FileExistsError('Use a new output directory; never overwrite a run')
    states={name:{'status':'NOT_STARTED','output':out} for name,_,out in JOBS}
    states.update({name:{'status':'BLOCKED_MISSING_INPUT','reason':why} for name,why in BLOCKED.items()})
    def save(): status_path.write_text(json.dumps(dict(suite='exp37',cuda_verified=False,studies=states),indent=2))
    save()
    # A separate process owns the TPU, releases it before the next stage starts.
    preflight=[sys.executable,str(Path(__file__).parent/'kaggle_exp36_tpu.py'),'--preflight-only']
    env=dict(os.environ,QS_OUT_DIR=str(root/'preflight'),QS_BACKEND='tpu_sim',PJRT_DEVICE='TPU')
    result=subprocess.run(preflight,env=env)
    if result.returncode:
        for name,_,_ in JOBS: states[name]['status']='BLOCKED_PREFLIGHT_FAILED'
        save(); raise RuntimeError('TPU invariant preflight failed; suite not started')
    for name,script,output in JOBS:
        out=root/name; out.mkdir()
        env=dict(os.environ,QS_OUT_DIR=str(out),QS_BACKEND='tpu_sim',PJRT_DEVICE='TPU',
                 QS_COHORT_CACHE=str(root/'cohort_cache'),PYTHONUNBUFFERED='1')
        states[name]['status']='RUNNING'; save()
        try:
            with (out/'execution.log').open('x') as log:
                p=subprocess.Popen([sys.executable,'-u',__file__,'--job',name],env=env,
                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
                for line in p.stdout:
                    print(f'[{name}] {line}',end='',flush=True); log.write(line); log.flush()
                code=p.wait()
            result=out/output; data=json.loads(result.read_text()) if result.exists() else None
            states[name].update(exit_code=code,status=classify(data,code,result.exists()),
                                summary=data.get('summary',{}) if isinstance(data,dict) else {})
        except Exception:
            states[name].update(status='EXECUTION_ERROR',error=traceback.format_exc())
        save()
        # These are temporary full checkpoints created by this job only. The
        # immutable changed-layer cache retains its reconstructable cohort.
        for temporary in out.glob('*_tmp'):
            if temporary.is_dir(): shutil.rmtree(temporary)
    print('EXP37 EXECUTION ACCOUNTING',json.dumps(states),flush=True)

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--job': child(sys.argv[2])
    else: main()
