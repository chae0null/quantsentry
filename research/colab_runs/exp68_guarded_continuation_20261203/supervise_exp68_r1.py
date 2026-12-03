"""Bounded Colab supervisor; preserves errors and exports evidence without weights."""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import traceback
import zipfile
import psutil

bundle=Path('/content/exp68-bundle');root=Path('/content/exp68-r1-results')
status_path=Path('/content/exp68-r1-status.json');started=time.time();limit=4560
status=dict(started_at=datetime.now(timezone.utc).isoformat(),maximum_seconds=limit,status='RUNNING',
    bundle_sha256=hashlib.sha256(Path('/content/exp68-bundle.tar.gz').read_bytes()).hexdigest())
def save():status_path.write_text(json.dumps(status,indent=2))
save()
env=dict(os.environ,PYTHONPATH=str(bundle/'src')+os.pathsep+str(bundle/'research'),TOKENIZERS_PARALLELISM='false',PYTHONUNBUFFERED='1')
env.pop('QS_BACKEND',None);env.pop('QS_COHORT_CACHE',None)
command=['/content/qs-exp68-env/bin/python','-u',str(bundle/'research/run_exp68.py'),
    '--bundle',str(bundle),'--output',str(root),'--deadline',str(started+limit)]
try:
    with Path('/content/exp68-r1-run.log').open('x') as log:
        process=subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:code=process.wait(timeout=max(1,limit-(time.time()-started)))
        except subprocess.TimeoutExpired:
            parent=psutil.Process(process.pid)
            for child in parent.children(recursive=True):
                try:child.kill()
                except psutil.NoSuchProcess:pass
            process.kill();process.wait();raise
        status.update(exit_code=code,status='FINISHED_REVIEW_CRITERIA' if code==0 else 'EXECUTION_ERROR')
except Exception:status.update(status='EXECUTION_ERROR',error=traceback.format_exc())
finally:
    status.update(finished_at=datetime.now(timezone.utc).isoformat(),elapsed_seconds=time.time()-started);save()
    with zipfile.ZipFile('/content/exp68-r1-evidence.zip','x',zipfile.ZIP_DEFLATED) as archive:
        if root.exists():
            for path in sorted(root.rglob('*')):
                if path.is_file() and 'scratch' not in path.relative_to(root).parts:
                    archive.write(path,'results/'+str(path.relative_to(root)))
        for name in ('exp68-r1-status.json','exp68-r1-run.log','exp68-install.log','exp68-isolation.log','exp68-correct-wheel.log','supervise_exp68_r1.py'):
            path=Path('/content')/name
            if path.exists():archive.write(path,name)
