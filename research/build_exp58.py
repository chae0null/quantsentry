"""Freeze one private exp58 run; source only, attached prior private output."""
import ast
import hashlib
import json
from pathlib import Path


def build():
    root=Path(__file__).resolve().parents[1]
    raw=(root/'research/kaggle_runs/exp55_specificity_cuda_20261202/run_exp55.py').read_text()
    tree=ast.parse(raw)
    sources=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='SOURCES')
    for name in ('qs_reference_link.py','analyze_exp57.py','qs_exp58_protocol.py','qs_exp58_runner.py'):
        sources['research/'+name]=(root/'research'/name).read_text()
    for name,content in sources.items():ast.parse(content,filename=name)
    hashes={name:hashlib.sha256(content.encode()).hexdigest() for name,content in sources.items()}
    body=raw[raw.index('MAX_SECONDS='):]
    body=body.replace('MAX_SECONDS=3600 if NUMBER==54 else 36000','MAX_SECONDS=9600')
    body=body.replace("env.pop('QS_BACKEND',None);env.pop('QS_COHORT_CACHE',None)",
        "env.pop('QS_BACKEND',None);env.pop('QS_COHORT_CACHE',None)\n    env['QS_DEADLINE_EPOCH']=str(time.time()+deadline-time.monotonic())")
    body=body.replace("run([py,'-u',str(src/'research/qs_exp54_runner.py'),'--number',str(NUMBER)],env)",
        "run([py,'-u',str(src/'research/qs_exp58_runner.py')],env)")
    launcher='# Exp58: retrospective fill-in + Qwen0.5B execution/validity/cost pilot.\n# NO accuracy promotion; preregistration embedded in qs_exp58_protocol.py.\n'
    launcher+='import os,sys,json,subprocess,hashlib,traceback,time,signal,threading\nfrom pathlib import Path\nfrom datetime import datetime,timezone\n'
    launcher+='SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER=58\n'+body
    ast.parse(launcher)
    dest=root/'research/kaggle_runs/exp58_reference_qwen_pilot_20261203';dest.mkdir(parents=True,exist_ok=False)
    (dest/'run_exp58.py').write_text(launcher);(dest/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    (dest/'freeze_verification.json').write_text(json.dumps(dict(launcher_sha256=hashlib.sha256(launcher.encode()).hexdigest(),
        max_gpu_seconds=9600,weights_uploaded=False,thresholds_retuned=False),indent=2))
    metadata=dict(id='chae0null/quantsentry-exp58-reference-qwen-pilot',title='Quantsentry Exp58 Reference Qwen Pilot',
        code_file='run_exp58.py',language='python',kernel_type='script',is_private=True,enable_gpu=True,enable_tpu=False,
        enable_internet=True,dataset_sources=[],competition_sources=[],kernel_sources=['chae0null/quantsentry-exp55-specificity-cuda'])
    (dest/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2));print(dest)


if __name__=='__main__':build()
