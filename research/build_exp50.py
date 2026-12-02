"""Freeze method-comparison source; upload is a separate, explicit operation."""
import ast
import hashlib
import json
from pathlib import Path

def build(number):
    if number!=53:raise ValueError('Build exp53 only; historical exp50/51/52 bundles are immutable')
    root=Path(__file__).resolve().parents[1];dest=root/f'research/kaggle_runs/exp{number}_methods_cuda_20261201'
    dest.mkdir(parents=True,exist_ok=True)
    if (dest/f'run_exp{number}.py').exists():raise FileExistsError('Source already frozen')
    names=['qs_method_suite.py','qs_exp50_protocol.py','qs_exp50_runner.py','inspect_methods.py','qs_exp47_runner.py',
        'qs_exp47_protocol.py','qs_training.py','qs_fixture_archive.py','kaggle_exp25_invariants.py',
        'qs_core.py','qs_nf4.py','qs_protocol.py','qs_nf4_sim.py','qs_cohort_cache.py']
    files=list((root/'src/quantsentry').glob('*.py'))+[root/'research'/n for n in names]
    sources={str(p.relative_to(root)):p.read_text() for p in files}
    for n,s in sources.items():ast.parse(s,filename=n)
    hashes={n:hashlib.sha256(s.encode()).hexdigest() for n,s in sources.items()}
    launcher='# Preregistration embedded in research/qs_exp50_protocol.py; no post-result retuning.\n'
    launcher+='import os,sys,json,subprocess,hashlib,traceback\nfrom pathlib import Path\nfrom datetime import datetime,timezone\n'
    launcher+='SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER='+repr(number)+'\n'
    launcher+='''root=Path(f'/kaggle/working/exp{NUMBER}');root.mkdir(exist_ok=True)
src=root/'source';src.mkdir(exist_ok=True)
for name,content in SOURCES.items():
    if hashlib.sha256(content.encode()).hexdigest()!=HASHES[name]:raise RuntimeError('Source hash mismatch')
    p=src/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content)
status=dict(status='INSTALLING',source_hashes=HASHES,started_at=datetime.now(timezone.utc).isoformat())
def save():(root/'run_status.json').write_text(json.dumps(status,indent=2))
def run(cmd,env=None):
    with (root/'execution.log').open('a') as log:
        process=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
        for line in process.stdout:
            print(line,end='',flush=True);log.write(line);log.flush()
        code=process.wait()
    if code:raise RuntimeError(f'Command failed: exit={code}')
save()
try:
    py=f'/tmp/qs-exp{NUMBER}-env/bin/python'
    run([sys.executable,'-m','venv','--system-site-packages','--without-pip',f'/tmp/qs-exp{NUMBER}-env'])
    run([sys.executable,'-m','pip','--python',py,'install','transformers==4.56.2','bitsandbytes==0.50.2',
        'accelerate==1.10.1','safetensors==0.8.0','typer','rich'])
    (root/'environment.txt').write_text(subprocess.run([py,'-m','pip','freeze'],capture_output=True,text=True,check=True).stdout)
    env=dict(os.environ,PYTHONPATH=str(src/'src')+os.pathsep+str(src/'research'),QS_OUT_DIR=str(root/'results'),
        PYTHONUNBUFFERED='1',TOKENIZERS_PARALLELISM='false')
    env.pop('QS_BACKEND',None);env.pop('QS_COHORT_CACHE',None)
    status['status']='RUNNING';save()
    run([py,'-u',str(src/'research/qs_exp50_runner.py'),'--number',str(NUMBER)],env)
    status['status']='FINISHED_REVIEW_CRITERIA'
except Exception:
    status.update(status='EXECUTION_ERROR',error=traceback.format_exc());raise
finally:
    status['finished_at']=datetime.now(timezone.utc).isoformat();save()
'''
    ast.parse(launcher);(dest/f'run_exp{number}.py').write_text(launcher)
    (dest/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    metadata=dict(id=f'chae0null/quantsentry-exp{number}-methods-cuda',title=f'Quantsentry Exp{number} Methods CUDA',
        code_file=f'run_exp{number}.py',language='python',kernel_type='script',is_private=True,enable_gpu=True,
        enable_tpu=False,enable_internet=True,dataset_sources=[],competition_sources=[],kernel_sources=[])
    (dest/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2));print(dest)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('number',type=int);build(p.parse_args().number)
