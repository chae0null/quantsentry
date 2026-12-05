"""EXP71 Kaggle execution preregistration, frozen before submission.

Host-only transfer from unavailable Colab to a private Kaggle T4 job. Main EXP71
has never started. Use the already sealed source/wheel capsule and isolated env;
the byte-identical EXP70 runner, rep7000 BD/proj_new/clean, pinned model revision,
thresholds and validity criteria remain unchanged. One attempt; no resampling.
Setup <=900s, FP/NF4 loading smoke <=300s, main experiment <=14400s. Outer guard
allows120s for supervision/finalization; platform cap16000s. Q0 requires all three
complete cold scans and counterfactuals, Q1 requires all three factory-valid;
Q2 accuracy/FPR/generalization always NOT_ESTABLISHED. All failures are retained.
Only source/wheels are uploaded. Generated checkpoints remain in temporary local
runtime storage; exported evidence excludes them. GPU0 only, no paid resources.
"""
import base64
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import traceback
import zipfile

CAPSULE_B64 = '__CAPSULE_B64__'
CAPSULE_SHA256 = '__CAPSULE_SHA256__'
out = Path('/kaggle/working/exp71')
out.mkdir(parents=True, exist_ok=False)
source = Path('/tmp/quantsentry-exp71-source')
environment = Path('/tmp/quantsentry-exp71-venv')
runroot = Path('/tmp/quantsentry-exp71-results')
loading = out/'loading.json'
status = dict(experiment=71, host='Kaggle', status='PREPARING',
    started_at_utc=datetime.now(timezone.utc).isoformat(), capsule_sha256=CAPSULE_SHA256,
    weights_uploaded=False, main_started=False, scientific_efficacy='NOT_ESTABLISHED')
env = dict(os.environ, CUDA_VISIBLE_DEVICES='0', PYTHONUNBUFFERED='1', TOKENIZERS_PARALLELISM='false')
for key in ('QS_BACKEND','QS_COHORT_CACHE','PYTHONPATH','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE'):
    env.pop(key, None)


def save():
    (out/'run-status.json').write_text(json.dumps(status, indent=2)+'\n')
    print('EXP71_KAGGLE_STATUS', json.dumps(status), flush=True)


def execute(command, seconds, logfile, accepted=(0,)):
    """Kill this stage's own descendants on timeout; keep its complete output."""
    import psutil
    psutil.Process().children(recursive=True)  # Capability before starting work.
    started=time.monotonic(); known={}
    with Path(logfile).open('x') as handle:
        process=subprocess.Popen(command, env=env, stdout=handle, stderr=subprocess.STDOUT,
            start_new_session=True)
        parent=psutil.Process(process.pid)
        previous=''
        try:
            while process.poll() is None:
                try:
                    for child in [parent,*parent.children(recursive=True)]:
                        known[(child.pid,child.create_time())]=child
                except psutil.NoSuchProcess:pass
                if time.monotonic()-started>=seconds:
                    raise TimeoutError('Stage exceeded preregistered budget')
                text=Path(logfile).read_text(errors='replace')[-2500:]
                if text and text!=previous:
                    print('STAGE_TAIL',str(logfile),text,flush=True);previous=text
                time.sleep(5)
        finally:
            for child in reversed(list(known.values())):
                try:
                    if child.is_running():child.kill()
                except psutil.NoSuchProcess:pass
            if process.poll() is None:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
            process.wait()
    print('STAGE_EXIT',process.returncode,'SECONDS',time.monotonic()-started,flush=True)
    if process.returncode not in accepted:
        raise RuntimeError(f'Stage exited {process.returncode}; see {logfile}')
    return process.returncode


save()
try:
    raw=base64.b64decode(CAPSULE_B64)
    assert hashlib.sha256(raw).hexdigest()==CAPSULE_SHA256
    source.mkdir(exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for name in archive.namelist():
            p=Path(name)
            assert not p.is_absolute() and '..' not in p.parts
        archive.extractall(source)
    manifest=json.loads((source/'capsule-manifest.json').read_text())
    for name,expected in manifest['files'].items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest()==expected,name
    (out/'capsule-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    gpu=subprocess.run(['nvidia-smi'],capture_output=True,text=True,check=True,timeout=30)
    (out/'nvidia-smi.txt').write_text(gpu.stdout);print(gpu.stdout,flush=True)
    status['status']='INSTALLING';save()
    execute([sys.executable,'-u',str(source/'research/qs_gpu_environment.py'),'install',
        '--source',str(source),'--environment',str(environment),'--output',str(out/'environment')],
        900,out/'install-supervisor.log')
    python=str(environment/'bin/python')
    status['status']='LOADING_SMOKE';save()
    execute([python,'-u',str(source/'research/qs_gpu_environment.py'),'check','--output',str(loading)],
        300,out/'loading.log')
    status.update(status='RUNNING',main_started=True);save()
    code=execute([python,'-u',str(source/'research/qs_execution_supervisor.py'),
        '--python',python,'--runner',str(source/'research/run_exp71.py'),
        '--output',str(runroot),'--loading-evidence',str(loading)],14520,
        out/'experiment-supervisor.log',accepted=(0,2))
    status.update(status='FINISHED_REVIEW_CRITERIA',exit_code=code)
except Exception:
    status.update(status='EXECUTION_ERROR',error=traceback.format_exc())
    print(status['error'],flush=True)
finally:
    # Always preserve partial evidence; no original checkpoint files are exported.
    if runroot.with_suffix('.zip').is_file():
        shutil.copy2(runroot.with_suffix('.zip'),out/'experiment-evidence.zip')
    else:
        with zipfile.ZipFile(out/'partial-evidence.zip','x',compression=zipfile.ZIP_DEFLATED) as archive:
            for path in runroot.rglob('*'):
                if path.is_file() and path.suffix in ('.json','.log','.md','.txt') and not any(
                    p in path.relative_to(runroot).parts for p in ('checkpoints','scratch','fixtures')):
                    archive.write(path,str(Path('run')/path.relative_to(runroot)))
            if runroot.with_suffix('.log').is_file():
                archive.write(runroot.with_suffix('.log'),'runner.log')
    result=runroot/'exp71_results.json'
    if result.exists():
        shutil.copy2(result,out/'exp71_results.json')
        print(result.read_text(),flush=True)
    status['finished_at_utc']=datetime.now(timezone.utc).isoformat()
    save()
