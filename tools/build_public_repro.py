"""Build a source/wheel-only Colab capsule; no checkpoints, credentials or logs."""
import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def build(wheels,output):
    out=Path(output);out.mkdir(parents=True,exist_ok=False);files={};pending=['run_exp70'];seen=set()
    while pending:
        name=pending.pop()
        if name in seen:continue
        seen.add(name);path=ROOT/'research'/(name+'.py');files['research/'+path.name]=path.read_bytes()
        for node in ast.walk(ast.parse(path.read_text())):
            names=([a.name.split('.')[0] for a in node.names] if isinstance(node,ast.Import)
                else [node.module.split('.')[0]] if isinstance(node,ast.ImportFrom) and node.module else [])
            pending.extend(n for n in names if (ROOT/'research'/(n+'.py')).is_file())
    for name in ('quantsentry-0.6.0-py3-none-any.whl','quantsentry_experimental-0.2.0a1-py3-none-any.whl'):
        files['wheels/'+name]=(Path(wheels)/name).read_bytes()
    for name in ('LICENSE','research/requirements-followup-cuda.txt','docs/RESEARCH_WORKFLOW.md'):
        files[name]=(ROOT/name).read_bytes()
    manifest=dict(purpose='Public EXP70 source reproduction; no private model weights',
        files={n:hashlib.sha256(v).hexdigest() for n,v in files.items()})
    files['capsule-manifest.json']=json.dumps(manifest,indent=2).encode()
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,raw in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,raw)
    raw=buffer.getvalue();checksum=hashlib.sha256(raw).hexdigest();(out/'exp70-source.zip').write_bytes(raw)
    setup=f'''import base64, hashlib, io, json, os, pathlib, subprocess, sys, zipfile
capsule = base64.b64decode({base64.b64encode(raw).decode()!r})
assert hashlib.sha256(capsule).hexdigest() == {checksum!r}
work = pathlib.Path('/content/quantsentry-exp70-source')
work.mkdir(exist_ok=False)
with zipfile.ZipFile(io.BytesIO(capsule)) as z:
    for member in z.infolist():
        p = pathlib.PurePosixPath(member.filename)
        assert not p.is_absolute() and '..' not in p.parts
    z.extractall(work)
manifest = json.loads((work/'capsule-manifest.json').read_text())
for name, expected in manifest['files'].items():
    assert hashlib.sha256((work/name).read_bytes()).hexdigest() == expected, name
subprocess.run(['nvidia-smi'], check=True)
subprocess.run([sys.executable, '-m', 'pip', 'install', 'torch==2.11.0+cu130', '--index-url', 'https://download.pytorch.org/whl/cu130'], check=True)
subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(work/'research/requirements-followup-cuda.txt'), 'psutil>=5.9,<8', *map(str, sorted((work/'wheels').glob('*.whl')))], check=True)
print('Source hashes and installed wheels ready. No private weights uploaded.')
'''
    execute='''# Four-hour ceiling; failures remain failures. Do not repeat with new seeds.
import os, pathlib, subprocess, sys, zipfile
work = pathlib.Path('/content/quantsentry-exp70-source')
output = pathlib.Path('/content/quantsentry-exp70-results')
env = dict(os.environ)
for key in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'QS_BACKEND'):
    env.pop(key, None)
code = subprocess.call([sys.executable, '-u', str(work/'research/run_exp70.py'), '--output', str(output)], cwd=work, env=env)
archive = pathlib.Path('/content/quantsentry-exp70-evidence.zip')
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for path in output.rglob('*'):
        if path.is_file() and path.suffix in ('.json', '.log', '.md') and not any(p in path.relative_to(output).parts for p in ('checkpoints', 'scratch', 'fixtures')):
            z.write(path, path.relative_to(output))
print('Run exit code:', code, 'Evidence:', archive)
print((output/'exp70_results.json').read_text() if (output/'exp70_results.json').exists() else 'No completed summary; inspect retained logs.')
'''
    def cell(kind,source):
        return dict(cell_type=kind,metadata={},source=source.splitlines(keepends=True),**(dict(outputs=[],execution_count=None) if kind=='code' else {}))
    notebook=dict(nbformat=4,nbformat_minor=5,metadata=dict(accelerator='GPU',kernelspec=dict(display_name='Python 3',language='python',name='python3')),
        cells=[cell('markdown','# QuantSentry EXP70: public cold-start GPU reproduction\nSelect a free CUDA GPU before running. One fresh benign BD/proj_new pair plus clean; all factory outcomes frozen before scanning. No private weights. Maximum four hours; no retries. New conditionality evidence is uncalibrated; this notebook does not establish detection accuracy.\n'),
            cell('code',setup),cell('code',execute),cell('code',"from google.colab import files\nfiles.download('/content/quantsentry-exp70-evidence.zip')\n")])
    for i,c in enumerate(notebook['cells']):c['id']=f'exp70-{i}'
    (out/'exp70-public-repro.ipynb').write_text(json.dumps(notebook,indent=1))
    summary=dict(source_modules=len(seen),files=len(files),zip_bytes=len(raw),zip_sha256=checksum,
        model_weights_included=False,execution_status='NOT_RUN')
    (out/'build.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wheels',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    build(a.wheels,a.output)
