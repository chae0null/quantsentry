"""Freeze a CLI delivery smoke using the exact scientific sources from exp55."""
import ast
import hashlib
import json
from pathlib import Path


def build():
    root = Path(__file__).resolve().parents[1]
    previous = root/'research/kaggle_runs/exp55_specificity_cuda_20261202/run_exp55.py'
    raw = previous.read_text(); tree = ast.parse(raw)
    values = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ('SOURCES','HASHES')}
    sources = values['SOURCES']
    for name in ('inspect_exclusive.py','qs_exp56_runner.py'):
        sources['research/'+name] = (root/'research'/name).read_text()
    hashes = {name:hashlib.sha256(content.encode()).hexdigest() for name,content in sources.items()}
    assert all(hashes[k] == v for k,v in values['HASHES'].items())
    body = raw[raw.index('MAX_SECONDS='):]
    body = body.replace('MAX_SECONDS=3600 if NUMBER==54 else 36000', 'MAX_SECONDS=2700')
    body = body.replace("run([py,'-u',str(src/'research/qs_exp54_runner.py'),'--number',str(NUMBER)],env)",
                        "run([py,'-u',str(src/'research/qs_exp56_runner.py')],env)")
    launcher = '# Exp56 delivery smoke; preregistration: embedded qs_exp56_runner.py. Max45min.\n'
    launcher += 'import os,sys,json,subprocess,hashlib,traceback,time,signal,threading\nfrom pathlib import Path\nfrom datetime import datetime,timezone\n'
    launcher += 'SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER=56\n'+body
    ast.parse(launcher)
    dest = root/'research/kaggle_runs/exp56_exclusive_tool_cuda_20261202'; dest.mkdir(parents=True,exist_ok=False)
    (dest/'run_exp56.py').write_text(launcher)
    (dest/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    (dest/'freeze_verification.json').write_text(json.dumps(dict(launcher_sha256=hashlib.sha256(launcher.encode()).hexdigest(),
        detector_sources_match_exp55=True, max_gpu_seconds=2700, weights_uploaded=False),indent=2))
    metadata = dict(id='chae0null/quantsentry-exp56-exclusive-tool-cuda',title='Quantsentry Exp56 Exclusive Tool CUDA',
        code_file='run_exp56.py',language='python',kernel_type='script',is_private=True,enable_gpu=True,
        enable_tpu=False,enable_internet=True,dataset_sources=[],competition_sources=[],
        kernel_sources=['chae0null/quantsentry-exp55-specificity-cuda'])
    (dest/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2))
    print(dest)


if __name__ == '__main__': build()
