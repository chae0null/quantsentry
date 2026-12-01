"""Build the reviewed exp37 private Kaggle bundle; never submits or trains."""
import ast,hashlib,json,zipfile
from pathlib import Path
from qs_suite_protocol import JOBS,BLOCKED

ROOT=Path(__file__).resolve().parent
DEST=ROOT/'kaggle_runs/exp37_tpu_suite_20261125'


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    names=sorted({j[1] for j in JOBS}|{
        'qs_core.py','qs_nf4.py','qs_nf4_sim.py','qs_protocol.py','qs_tpu_validation.py',
        'qs_search.py','qs_cohort_cache.py','qs_suite_protocol.py','kaggle_exp36_tpu.py',
        'kaggle_exp37_tpu_suite.py','kaggle_exp19b_calibrate.py','kaggle_exp21_external.py'})
    sources={name:(ROOT/name).read_text() for name in names}
    for name,source in sources.items(): ast.parse(source,filename=name)
    hashes={name:hashlib.sha256(text.encode()).hexdigest() for name,text in sources.items()}
    launcher='''# exp37: frozen TPU NF4 simulator suite. No CUDA/bitsandbytes execution.
# Preregistration is embedded in kaggle_exp37_tpu_suite.py and each study.
import os,sys,json,subprocess,hashlib,traceback
from pathlib import Path
from datetime import datetime,timezone
'''
    launcher+='SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\n'
    launcher+='''root=Path('/kaggle/working/exp37_tpu_suite'); root.mkdir(exist_ok=True)
src=root/'source'; src.mkdir(exist_ok=True)
for name,text in SOURCES.items():
    if hashlib.sha256(text.encode()).hexdigest()!=HASHES[name]: raise RuntimeError('Bundled source mismatch')
    (src/name).write_text(text)
status={'status':'INSTALLING','source_hashes':HASHES,'cuda_verified':False,
        'started_at':datetime.now(timezone.utc).isoformat()}
def save(): (root/'run_status.json').write_text(json.dumps(status,indent=2))
def run(cmd,env=None):
    with (root/'execution.log').open('a') as log:
        p=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
        for line in p.stdout:
            print(line,end='',flush=True); log.write(line); log.flush()
        rc=p.wait()
    if rc: raise RuntimeError(f'Command failed with status {rc}: {cmd[0]}')
save()
try:
    # Avoid ensurepip: some Kaggle images cannot bootstrap it.
    run([sys.executable,'-m','venv','--without-pip','/tmp/qs-exp37-env'])
    py='/tmp/qs-exp37-env/bin/python'
    run([sys.executable,'-m','pip','--python',py,'install','pip'])
    run([py,'-m','pip','install','torch==2.8.0','--index-url','https://download.pytorch.org/whl/cpu'])
    run([py,'-m','pip','install','torch_xla[tpu]==2.8.0','transformers==4.56.2','accelerate==1.10.1','numpy==2.3.3','scipy==1.16.2'])
    freeze=subprocess.run([py,'-m','pip','freeze'],capture_output=True,text=True,check=True)
    (root/'environment.txt').write_text(freeze.stdout)
    env=dict(os.environ,PJRT_DEVICE='TPU',QS_BACKEND='tpu_sim',QS_OUT_DIR=str(root/'studies'),
        PYTHONUNBUFFERED='1',HF_HOME='/tmp/qs-exp37-hf-cache',TOKENIZERS_PARALLELISM='false',
        XLA_USE_BF16='0',XLA_DOWNCAST_BF16='0')
    status['status']='RUNNING'; save()
    run([py,'-u',str(src/'kaggle_exp37_tpu_suite.py')],env)
    status['status']='EXECUTION_FINISHED_REVIEW_STUDY_STATUSES'
except Exception:
    status.update(status='EXECUTION_ERROR',error=traceback.format_exc()); raise
finally:
    status['finished_at']=datetime.now(timezone.utc).isoformat(); save()
'''
    ast.parse(launcher)
    (DEST/'run_exp37.py').write_text(launcher)
    (DEST/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    metadata=dict(id='chae0null/quantsentry-exp37-tpu-suite-20261125',title='Quantsentry Exp37 TPU Suite 20261125',
        code_file='run_exp37.py',language='python',kernel_type='script',is_private=True,
        enable_gpu=False,enable_tpu=True,enable_internet=True,machine_shape='TpuV5E8',
        dataset_sources=[],competition_sources=[],kernel_sources=[])
    (DEST/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2))
    (DEST/'experiment_inventory.json').write_text(json.dumps(dict(jobs=JOBS,blocked=BLOCKED),indent=2))
    with zipfile.ZipFile(DEST/'reviewed_sources.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name,text in sources.items(): z.writestr('research/'+name,text)
        z.writestr('source_hashes.json',json.dumps(hashes,indent=2))
        for name in ['CHECKPOINT_SEARCH_20261125.json','ADDITIONAL_CHECKOUT_REVIEW_20261125.json']:
            z.write(ROOT/name,'research/'+name)
    print(f'Built {len(sources)} source files; {len(JOBS)} runnable studies, {len(BLOCKED)} missing-input studies. {DEST}')

if __name__=='__main__': main()
