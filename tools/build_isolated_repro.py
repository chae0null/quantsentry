"""Build EXP71 source-only Colab reproduction with isolated dependencies."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile
from build_public_repro import ROOT, build as build_original


def build(wheels, output):
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    build_original(wheels,out/'original-exp70')
    with zipfile.ZipFile(out/'original-exp70/exp70-source.zip') as archive:
        files={n:archive.read(n) for n in archive.namelist() if n!='capsule-manifest.json'}
    for name in ('run_exp71.py','qs_execution_supervisor.py','qs_gpu_environment.py'):
        files['research/'+name]=(ROOT/'research'/name).read_bytes()
    manifest=dict(purpose='EXP71 isolated execution correction; no weights or efficacy claim',
        files={n:hashlib.sha256(b).hexdigest() for n,b in files.items()})
    files['capsule-manifest.json']=json.dumps(manifest,indent=2).encode()
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name,raw in sorted(files.items()):archive.writestr(name,raw)
    raw=buffer.getvalue();checksum=hashlib.sha256(raw).hexdigest()
    (out/'exp71-source.zip').write_bytes(raw)
    setup=f'''import base64, hashlib, io, json, pathlib, subprocess, sys, zipfile
raw=base64.b64decode({base64.b64encode(raw).decode()!r})
assert hashlib.sha256(raw).hexdigest()=={checksum!r}
work=pathlib.Path('/content/quantsentry-exp70-source')
work.mkdir(exist_ok=False)
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    for member in archive.namelist():
        p=pathlib.PurePosixPath(member)
        assert not p.is_absolute() and '..' not in p.parts
    archive.extractall(work)
manifest=json.loads((work/'capsule-manifest.json').read_text())
for name,expected in manifest['files'].items():
    assert hashlib.sha256((work/name).read_bytes()).hexdigest()==expected,name
subprocess.run(['nvidia-smi'],check=True)
environment=pathlib.Path('/content/quantsentry-exp71-venv')
setup_output=pathlib.Path('/content/exp71-environment')
try:
    result=subprocess.run([sys.executable,'-u',str(work/'research/qs_gpu_environment.py'),'install',
        '--source',str(work),'--environment',str(environment),'--output',str(setup_output)],
        capture_output=True,text=True,timeout=900)
    print(result.stdout);print(result.stderr)
    result.check_returncode()
finally:
    for filename,target in [('setup.log','exp71-setup.log'),('packages.txt','exp71-isolated-packages.txt')]:
        source=setup_output/filename
        if source.exists():
            pathlib.Path('/content',target).write_bytes(source.read_bytes())
    if (setup_output/'setup.log').exists():print((setup_output/'setup.log').read_text()[-3000:])
'''
    smoke='''# Execution prerequisite only, not detection performance.
python='/content/quantsentry-exp71-venv/bin/python'
loading='/content/exp71-loading-diagnostic.json'
result=subprocess.run([python,'-u',str(work/'research/qs_gpu_environment.py'),'check',
    '--output',loading],capture_output=True,text=True,timeout=300)
print(result.stdout);print(result.stderr)
result.check_returncode()
'''
    execute='''# Original three cases and all scientific code unchanged. No retries.
sys.path.insert(0,str(work/'research'))
from qs_execution_supervisor import supervise
exit_code=supervise(python,str(work/'research/run_exp71.py'),
    '/content/quantsentry-exp71-results',loading)
print('FINAL_EXIT',exit_code)
'''
    def cell(kind,text,index):
        return dict(id=f'exp71-{index}',cell_type=kind,metadata={},source=text.splitlines(keepends=True),
            **(dict(outputs=[],execution_count=None) if kind=='code' else {}))
    contents=[('markdown','# QuantSentry EXP71: isolated public GPU reproduction\n'
        'Free CUDA GPU. Original EXP70 remains failed. Fixed benign BD/proj_new pair and clean; '
        'no private weights, retuning or resampling. Up to 15min setup + 5min loading smoke + '
        '4h experiment. This is an operational test; accuracy/FPR/generalization are NOT_ESTABLISHED.\n'),
        ('code',setup),('code',smoke),('code',execute),
        ('code',"from google.colab import files\nfiles.download('/content/quantsentry-exp71-results.zip')\n")]
    notebook=dict(nbformat=4,nbformat_minor=5,
        metadata=dict(accelerator='GPU',kernelspec=dict(display_name='Python 3',language='python',name='python3')),
        cells=[cell(kind,text,i) for i,(kind,text) in enumerate(contents)])
    for entry in notebook['cells']:
        if entry['cell_type']=='code':compile(''.join(entry['source']),entry['id'],'exec')
    (out/'exp71-isolated-repro.ipynb').write_text(json.dumps(notebook,indent=1))
    summary=dict(zip_sha256=checksum,files=len(files),zip_bytes=len(raw),
        isolation='no system site-packages',private_weights=False,gpu_status='NOT_RUN')
    (out/'build.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wheels',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();build(args.wheels,args.output)
