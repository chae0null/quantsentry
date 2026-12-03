"""Foreground evidence recovery only; detector, cohorts and criteria unchanged."""
from datetime import datetime,timezone
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import traceback
import zipfile
import zlib
import psutil

bundle=Path('/content/exp68-bundle');root=Path('/content/exp68-r2-results')
status_path=Path('/content/exp68-r2-status.json');started=time.time();limit=4560
status=dict(started_at=datetime.now(timezone.utc).isoformat(),maximum_seconds=limit,status='RUNNING',
    bundle_sha256=hashlib.sha256(Path('/content/exp68-bundle.tar.gz').read_bytes()).hexdigest(),
    prior_r1='UNKNOWN_UNRECOVERED; no scores observed; runtime ended before artifact recovery')
def save():status_path.write_text(json.dumps(status,indent=2))
save()
env=dict(os.environ,PYTHONPATH=str(bundle/'src')+os.pathsep+str(bundle/'research'),TOKENIZERS_PARALLELISM='false',PYTHONUNBUFFERED='1')
env.pop('QS_BACKEND',None);env.pop('QS_COHORT_CACHE',None)
command=['/content/qs-exp68-env/bin/python','-u',str(bundle/'research/run_exp68.py'),
    '--bundle',str(bundle),'--output',str(root),'--deadline',str(started+limit)]
seen=set()
def capture():
    for path in sorted((root/'reports').glob('*.json')):
        if path.name in seen:continue
        raw=path.read_bytes()
        try:row=json.loads(raw)
        except json.JSONDecodeError:continue
        seen.add(path.name)
        print('QS_RECORD_B64 '+path.stem+' '+base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)
        print('PROGRESS',len(seen),'/14',path.stem,'ERROR' if 'error' in row else 'COMPLETE',flush=True)
try:
    with Path('/content/exp68-r2-run.log').open('x') as log:
        process=subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        while process.poll() is None:
            capture()
            if time.time()-started>limit:
                parent=psutil.Process(process.pid)
                for child in parent.children(recursive=True):
                    try:child.kill()
                    except psutil.NoSuchProcess:pass
                process.kill();process.wait();raise TimeoutError('Registered runner cap exceeded')
            time.sleep(2)
        capture();code=process.returncode
        status.update(exit_code=code,status='FINISHED_REVIEW_CRITERIA' if code==0 else 'EXECUTION_ERROR')
except Exception:status.update(status='EXECUTION_ERROR',error=traceback.format_exc())
finally:
    status.update(finished_at=datetime.now(timezone.utc).isoformat(),elapsed_seconds=time.time()-started);save()
    with zipfile.ZipFile('/content/exp68-r2-evidence.zip','x',zipfile.ZIP_DEFLATED) as archive:
        if root.exists():
            for path in sorted(root.rglob('*')):
                if path.is_file() and 'scratch' not in path.relative_to(root).parts:
                    archive.write(path,'results/'+str(path.relative_to(root)))
        for name in ('exp68-r2-status.json','exp68-r2-run.log','exp68-r2-install.log','supervise_exp68_r2.py'):
            path=Path('/content')/name
            if path.exists():archive.write(path,name)
    print('FINAL_STATUS',json.dumps(status),flush=True)
    final=root/'exp68_results.json'
    if final.exists():print('FINAL_SUMMARY',json.dumps(json.loads(final.read_text())['summary']),flush=True)
