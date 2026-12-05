"""Observe the frozen EXP70 runner; never change cases, scores or budgets.

This notebook front end only prints progress and archives non-weight evidence.
Scientific preregistration and four-hour enforcement stay in run_exp70.py.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

work=Path('/content/quantsentry-exp70-source')
output=Path('/content/quantsentry-exp70-results')
env=dict(os.environ)
for key in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','QS_BACKEND'):
    env.pop(key,None)
log_path=Path('/content/quantsentry-exp70-runner.log')
with log_path.open('x') as log:
    process=subprocess.Popen([sys.executable,'-u',str(work/'research/run_exp70.py'),
        '--output',str(output)],cwd=work,env=env,stdout=log,stderr=subprocess.STDOUT)
    started=time.monotonic();last=None;last_emit=0
    while process.poll() is None:
        progress=dict(factory=len(list((output/'factory').glob('*.json'))),
            validity_frozen=(output/'frozen-validity.json').exists(),
            finished_cases=len(list((output/'outcomes').glob('*.json'))),
            measurements=len(list((output/'scans').glob('*/measurement/result.json'))),
            counterfactuals=len(list((output/'counterfactuals').glob('*.json'))))
        now=time.monotonic()
        if progress!=last or now-last_emit>=60:
            print('EXP70_PROGRESS',json.dumps(dict(elapsed_seconds=round(now-started),**progress)),flush=True)
            logs=list(output.glob('*.log'))
            if logs:
                newest=max(logs,key=lambda p:p.stat().st_mtime)
                with newest.open('rb') as stream:
                    stream.seek(max(0,newest.stat().st_size-1200))
                    print('LATEST_WORKER',newest.name,stream.read().decode(errors='replace'),flush=True)
            last=dict(progress);last_emit=now
        time.sleep(20)
    code=process.wait()
archive=Path('/content/quantsentry-exp70-evidence.zip')
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
    z.write(log_path,log_path.name)
    for path in output.rglob('*'):
        if path.is_file() and path.suffix in ('.json','.log','.md') and not any(
            part in path.relative_to(output).parts for part in ('checkpoints','scratch','fixtures')):
            z.write(path,path.relative_to(output))
print('EXP70_EXIT',code,'EVIDENCE',archive,flush=True)
print((output/'exp70_results.json').read_text() if (output/'exp70_results.json').exists()
    else 'No completed summary; retained log: '+log_path.read_text()[-4000:],flush=True)
