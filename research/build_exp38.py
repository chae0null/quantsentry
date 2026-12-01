"""Freeze a private exp38 Kaggle source bundle; submission is a separate action."""
import ast
import hashlib
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    dest = root / 'research/kaggle_runs/exp38_cuda_packaged_20261126'
    dest.mkdir(parents=True, exist_ok=True)
    files = list((root / 'src/quantsentry').glob('*.py')) + [root/'research'/name for name in [
        'kaggle_exp38_packaged.py', 'kaggle_exp25_invariants.py', 'qs_core.py',
        'qs_nf4.py', 'qs_protocol.py', 'qs_nf4_sim.py', 'qs_cohort_cache.py']]
    sources = {str(p.relative_to(root)):p.read_text() for p in files}
    for name, content in sources.items():
        ast.parse(content, filename=name)
    hashes = {name:hashlib.sha256(content.encode()).hexdigest() for name,content in sources.items()}
    launcher = '''# exp38 preregistration is embedded in research/kaggle_exp38_packaged.py.
import os,sys,json,subprocess,hashlib,traceback
from pathlib import Path
from datetime import datetime,timezone
'''
    launcher += 'SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\n'
    launcher += '''root=Path('/kaggle/working/exp38'); root.mkdir(exist_ok=True)
src=root/'source'; src.mkdir(exist_ok=True)
for name,content in SOURCES.items():
    if hashlib.sha256(content.encode()).hexdigest()!=HASHES[name]: raise RuntimeError('Source hash mismatch')
    path=src/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(content)
status={'status':'INSTALLING','source_hashes':HASHES,'started_at':datetime.now(timezone.utc).isoformat()}
def save(): (root/'run_status.json').write_text(json.dumps(status,indent=2))
def run(cmd,env=None):
    with (root/'execution.log').open('a') as log:
        process=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
        for line in process.stdout:
            print(line,end='',flush=True); log.write(line); log.flush()
        code=process.wait()
    if code: raise RuntimeError(f'Command failed: exit={code}')
save()
try:
    run([sys.executable,'-m','venv','--system-site-packages','--without-pip','/tmp/qs-exp38-env'])
    py='/tmp/qs-exp38-env/bin/python'
    run([sys.executable,'-m','pip','--python',py,'install','transformers==4.56.2','bitsandbytes==0.50.2',
         'accelerate==1.10.1','safetensors==0.8.0','typer','rich'])
    freeze=subprocess.run([py,'-m','pip','freeze'],capture_output=True,text=True,check=True)
    (root/'environment.txt').write_text(freeze.stdout)
    env=dict(os.environ,PYTHONPATH=str(src/'src')+os.pathsep+str(src/'research'),
             QS_OUT_DIR=str(root/'results'),PYTHONUNBUFFERED='1',TOKENIZERS_PARALLELISM='false')
    env.pop('QS_BACKEND',None); env.pop('QS_COHORT_CACHE',None)
    status['status']='RUNNING'; save()
    run([py,'-u',str(src/'research/kaggle_exp38_packaged.py')],env)
    status['status']='FINISHED_REVIEW_CRITERIA'
except Exception:
    status.update(status='EXECUTION_ERROR',error=traceback.format_exc()); raise
finally:
    status['finished_at']=datetime.now(timezone.utc).isoformat(); save()
'''
    ast.parse(launcher)
    (dest/'run_exp38.py').write_text(launcher)
    (dest/'source_hashes.json').write_text(json.dumps(hashes, indent=2))
    (dest/'kernel-metadata.json').write_text(json.dumps(dict(
        id='chae0null/quantsentry-exp38-packaged-cuda-validation',
        title='Quantsentry Exp38 Packaged CUDA Validation', code_file='run_exp38.py',
        language='python', kernel_type='script', is_private=True, enable_gpu=True,
        enable_tpu=False, enable_internet=True,
        dataset_sources=['chae0null/quantsentry-exp37-frozen-cohort'], competition_sources=[],
        kernel_sources=[]), indent=2))
    print(dest)


if __name__ == '__main__':
    main()
