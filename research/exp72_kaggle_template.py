"""EXP72 preregistered 12h private Kaggle execution; benign source/wheels only.

Exact protocol in capsule research/qs_exp72_protocol.py. No retries, no paid GPU,
no input model weights, no output model weights. Preserve failed scientific gates.
"""
import base64
from datetime import datetime,timezone
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback
import zipfile

CAPSULE_B64='__CAPSULE_B64__'
CAPSULE_SHA256='__CAPSULE_SHA256__'
out=Path('/kaggle/working/exp72');out.mkdir(parents=True,exist_ok=False)
source=Path('/tmp/quantsentry-exp72-source');environment=Path('/tmp/quantsentry-exp72-venv');runroot=Path('/tmp/quantsentry-exp72-results')
env=dict(os.environ,CUDA_VISIBLE_DEVICES='0',PYTHONUNBUFFERED='1',TOKENIZERS_PARALLELISM='false')
for k in ('QS_BACKEND','QS_COHORT_CACHE','PYTHONPATH','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE'):env.pop(k,None)
status=dict(experiment=72,status='PREPARING',started_at_utc=datetime.now(timezone.utc).isoformat(),capsule_sha256=CAPSULE_SHA256,weights_uploaded=False,main_started=False)


def save():
    (out/'run-status.json').write_text(json.dumps(status,indent=2)+'\n')
    print('EXP72_STATUS',json.dumps(status),flush=True)


def execute(command,seconds,logfile,accepted=(0,)):
    import psutil
    psutil.Process().children(recursive=True)
    started=time.monotonic();known={};previous=''
    with Path(logfile).open('x') as handle:
        p=subprocess.Popen(command,env=env,stdout=handle,stderr=subprocess.STDOUT,start_new_session=True)
        parent=psutil.Process(p.pid)
        try:
            while p.poll() is None:
                try:
                    for child in [parent,*parent.children(recursive=True)]:known[(child.pid,child.create_time())]=child
                except psutil.NoSuchProcess:pass
                if time.monotonic()-started>=seconds:raise TimeoutError('Registered stage budget exhausted')
                tail=Path(logfile).read_text(errors='replace')[-1800:]
                if tail!=previous:print('STAGE_TAIL',tail,flush=True);previous=tail
                time.sleep(5)
        finally:
            for child in reversed(list(known.values())):
                try:
                    if child.is_running():child.kill()
                except psutil.NoSuchProcess:pass
            if p.poll() is None:
                try:os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:pass
            p.wait()
    if p.returncode not in accepted:raise RuntimeError(f'Stage exit {p.returncode}: {logfile}')
    return p.returncode


save()
try:
    raw=base64.b64decode(CAPSULE_B64);assert hashlib.sha256(raw).hexdigest()==CAPSULE_SHA256
    source.mkdir(exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for n in z.namelist():assert not Path(n).is_absolute() and '..' not in Path(n).parts
        z.extractall(source)
    manifest=json.loads((source/'capsule-manifest.json').read_text())
    for n,h in manifest['files'].items():assert hashlib.sha256((source/n).read_bytes()).hexdigest()==h,n
    (out/'capsule-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    gpu=subprocess.run(['nvidia-smi'],capture_output=True,text=True,check=True,timeout=30)
    (out/'nvidia-smi.txt').write_text(gpu.stdout)
    status['status']='INSTALLING';save()
    execute([sys.executable,'-u',str(source/'research/qs_gpu_environment_qwen.py'),'install','--source',str(source),'--environment',str(environment),'--output',str(out/'environment')],900,out/'install-supervisor.log')
    python=str(environment/'bin/python');status['status']='QWEN_LOADING';save()
    execute([python,'-u',str(source/'research/qs_gpu_environment_qwen.py'),'check','--output',str(out/'loading.json')],300,out/'loading.log')
    status.update(status='RUNNING',main_started=True);save()
    code=execute([python,'-u',str(source/'research/run_exp72.py'),'--output',str(runroot)],41520,out/'experiment.log',accepted=(0,2))
    status.update(status='FINISHED_REVIEW_CRITERIA',exit_code=code)
    execute([python,'-u',str(source/'research/audit_exp72.py'),'--folder',str(runroot),'--output',str(out/'audit.json')],120,out/'audit.log',accepted=(0,1))
except Exception:
    status.update(status='EXECUTION_ERROR',error=traceback.format_exc());print(status['error'],flush=True)
finally:
    with zipfile.ZipFile(out/'evidence.zip','x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(runroot.rglob('*')):
            if p.is_file() and p.suffix in ('.json','.log','.txt','.md') and not any(x in p.relative_to(runroot).parts for x in ('scratch','fixtures')):
                z.write(p,str(Path('run')/p.relative_to(runroot)))
    result=runroot/'exp72_results.json'
    if result.exists():
        (out/'exp72_results.json').write_bytes(result.read_bytes());print(result.read_text(),flush=True)
    status['finished_at_utc']=datetime.now(timezone.utc).isoformat();save()
