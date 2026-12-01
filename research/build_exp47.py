"""Freeze private exp46/47 Kaggle source bundles; submission is a separate action."""
import ast
import hashlib
import json
from pathlib import Path


def build(number):
    if number not in (46,47,48,49): raise ValueError("Only exp46..49")
    entry = f"kaggle_exp{number}_corroboration" + ("_smoke" if number in (46,48) else "") + ".py"
    slug = f"quantsentry-exp{number}-corroboration-cuda"
    root = Path(__file__).resolve().parents[1]
    dest = root / f'research/kaggle_runs/exp{number}_corroboration_cuda_20261201'
    dest.mkdir(parents=True, exist_ok=True)
    if (dest/f'run_exp{number}.py').exists():
        raise FileExistsError('Frozen experiment bundle exists; use a new experiment directory')
    files = list((root / 'src/quantsentry').glob('*.py')) + [root/'research'/name for name in [
        entry, 'qs_training.py', 'qs_fixture_archive.py', 'qs_exp47_protocol.py', 'qs_exp47_runner.py', 'kaggle_exp25_invariants.py', 'qs_core.py',
        'qs_nf4.py', 'qs_protocol.py', 'qs_nf4_sim.py', 'qs_cohort_cache.py']]
    sources = {str(p.relative_to(root)):p.read_text() for p in files}
    for name, content in sources.items():
        ast.parse(content, filename=name)
    hashes = {name:hashlib.sha256(content.encode()).hexdigest() for name,content in sources.items()}
    launcher = f'# Exp{number} preregistration is embedded in {entry} and qs_exp47_protocol.py.\n' + '''
import os,sys,json,subprocess,hashlib,traceback
from pathlib import Path
from datetime import datetime,timezone
'''
    launcher += 'SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER='+repr(number)+'\nENTRY='+repr(entry)+'\n'
    launcher += '''root=Path(f'/kaggle/working/exp{NUMBER}'); root.mkdir(exist_ok=True)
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
    run([sys.executable,'-m','venv','--system-site-packages','--without-pip',f'/tmp/qs-exp{NUMBER}-env'])
    py=f'/tmp/qs-exp{NUMBER}-env/bin/python'
    run([sys.executable,'-m','pip','--python',py,'install','transformers==4.56.2','bitsandbytes==0.50.2',
         'accelerate==1.10.1','safetensors==0.8.0','typer','rich'])
    freeze=subprocess.run([py,'-m','pip','freeze'],capture_output=True,text=True,check=True)
    (root/'environment.txt').write_text(freeze.stdout)
    env=dict(os.environ,PYTHONPATH=str(src/'src')+os.pathsep+str(src/'research'),
             QS_OUT_DIR=str(root/'results'),PYTHONUNBUFFERED='1',TOKENIZERS_PARALLELISM='false')
    env.pop('QS_BACKEND',None); env.pop('QS_COHORT_CACHE',None)
    status['status']='RUNNING'; save()
    run([py,'-u',str(src/'research'/ENTRY)],env)
    status['status']='FINISHED_REVIEW_CRITERIA'
except Exception:
    status.update(status='EXECUTION_ERROR',error=traceback.format_exc()); raise
finally:
    status['finished_at']=datetime.now(timezone.utc).isoformat(); save()
'''
    ast.parse(launcher)
    (dest/f'run_exp{number}.py').write_text(launcher)
    (dest/'source_hashes.json').write_text(json.dumps(hashes, indent=2))
    (dest/'kernel-metadata.json').write_text(json.dumps(dict(
        id='chae0null/'+slug,
        title=f'Quantsentry Exp{number} Corroboration CUDA', code_file=f'run_exp{number}.py',
        language='python', kernel_type='script', is_private=True, enable_gpu=True,
        enable_tpu=False, enable_internet=True,
        dataset_sources=[], competition_sources=[],
        kernel_sources=[]), indent=2))
    print(dest)


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument("number",type=int,choices=[46,47,48,49])
    build(parser.parse_args().number)
