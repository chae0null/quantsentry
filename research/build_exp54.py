"""Freeze exp54/55 BEFORE GPU results. Never replace an existing frozen launcher."""
import ast
import hashlib
import json
from pathlib import Path

def build(number):
    if number not in (54,55):raise ValueError('Only exp54 smoke / exp55 fresh evaluation')
    root=Path(__file__).resolve().parents[1]
    dest=root/f'research/kaggle_runs/exp{number}_specificity_cuda_20261202';dest.mkdir(parents=True,exist_ok=True)
    if (dest/f'run_exp{number}.py').exists():raise FileExistsError('Source already frozen')
    names=['qs_specificity.py','qs_exp54_protocol.py','qs_exp54_runner.py',
        'qs_method_suite.py','qs_exp50_protocol.py','qs_exp50_runner.py','qs_exp47_runner.py',
        'qs_exp47_protocol.py','qs_training.py','qs_fixture_archive.py','kaggle_exp25_invariants.py',
        'qs_core.py','qs_nf4.py','qs_protocol.py','qs_nf4_sim.py','qs_cohort_cache.py',
        'verify_exp55.py','verify_exp51.py']
    files=list((root/'src/quantsentry').glob('*.py'))+[root/'research'/name for name in names]
    sources={str(p.relative_to(root)):p.read_text() for p in files}
    for name,value in sources.items():ast.parse(value,filename=name)
    hashes={name:hashlib.sha256(value.encode()).hexdigest() for name,value in sources.items()}
    launcher='''# Exp54/55 preregistration is embedded in research/qs_exp54_protocol.py.
# Smoke execution only; full practical gate: >=90% recall, zero normal flags,
# no lost old-combined detections, fewer false positives, complete candidate
# evidence. Preserve invalid models/abstentions; no post-result retuning.
import os,sys,json,subprocess,hashlib,traceback,time,signal,threading
from pathlib import Path
from datetime import datetime,timezone
'''
    launcher+='SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER='+str(number)+'\n'
    launcher+='''MAX_SECONDS=3600 if NUMBER==54 else 36000
deadline=time.monotonic()+MAX_SECONDS
root=Path(f'/kaggle/working/exp{NUMBER}');root.mkdir(exist_ok=True)
src=root/'source';src.mkdir(exist_ok=True)
for name,content in SOURCES.items():
    if hashlib.sha256(content.encode()).hexdigest()!=HASHES[name]:raise RuntimeError('Source hash mismatch')
    path=src/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(content)
status=dict(status='INSTALLING',source_hashes=HASHES,maximum_seconds=MAX_SECONDS,started_at=datetime.now(timezone.utc).isoformat())
def save():(root/'run_status.json').write_text(json.dumps(status,indent=2))
def run(command,env=None):
    remaining=deadline-time.monotonic()
    if remaining<=0:raise TimeoutError('Global preregistered time budget exhausted')
    process=subprocess.Popen(command,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                             text=True,bufsize=1,start_new_session=True)
    expired=threading.Event()
    def expire():
        expired.set()
        try:os.killpg(process.pid,signal.SIGKILL)
        except ProcessLookupError:pass
    timer=threading.Timer(remaining,expire);timer.daemon=True;timer.start()
    try:
        with (root/'execution.log').open('a') as log:
            for line in process.stdout:print(line,end='',flush=True);log.write(line);log.flush()
        code=process.wait()
        if expired.is_set():raise TimeoutError('Global preregistered time budget exhausted; partial files retained')
        if code:raise RuntimeError(f'Command failed: exit={code}')
    finally:timer.cancel()
save()
try:
    py=f'/tmp/qs-exp{NUMBER}-env/bin/python'
    run([sys.executable,'-m','venv','--system-site-packages','--without-pip',f'/tmp/qs-exp{NUMBER}-env'])
    run([sys.executable,'-m','pip','--python',py,'install','transformers==4.56.2','bitsandbytes==0.50.2',
         'accelerate==1.10.1','safetensors==0.8.0','typer','rich'])
    (root/'environment.txt').write_text(subprocess.run([py,'-m','pip','freeze'],capture_output=True,text=True,check=True,timeout=60).stdout)
    env=dict(os.environ,PYTHONPATH=str(src/'src')+os.pathsep+str(src/'research'),QS_OUT_DIR=str(root/'results'),
             PYTHONUNBUFFERED='1',TOKENIZERS_PARALLELISM='false')
    env.pop('QS_BACKEND',None);env.pop('QS_COHORT_CACHE',None)
    status['status']='RUNNING';save()
    run([py,'-u',str(src/'research/qs_exp54_runner.py'),'--number',str(NUMBER)],env)
    status['status']='FINISHED_REVIEW_CRITERIA'
except Exception:
    status.update(status='EXECUTION_ERROR',error=traceback.format_exc());raise
finally:status['finished_at']=datetime.now(timezone.utc).isoformat();save()
'''
    ast.parse(launcher);(dest/f'run_exp{number}.py').write_text(launcher)
    (dest/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    metadata=dict(id=f'chae0null/quantsentry-exp{number}-specificity-cuda',title=f'Quantsentry Exp{number} Specificity CUDA',
        code_file=f'run_exp{number}.py',language='python',kernel_type='script',is_private=True,
        enable_gpu=True,enable_tpu=False,enable_internet=True,dataset_sources=[],competition_sources=[],kernel_sources=[])
    (dest/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2))
    print(dest)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('number',type=int);build(p.parse_args().number)
