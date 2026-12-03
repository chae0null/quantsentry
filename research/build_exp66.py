"""Freeze the actual experimental tool and fixed retrospective comparison."""
import ast
import hashlib
import json
from pathlib import Path


def build():
    root=Path(__file__).resolve().parents[1];raw=(root/'research/kaggle_runs/exp58_reference_qwen_pilot_20261203/run_exp58.py').read_text()
    tree=ast.parse(raw);sources=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='SOURCES')
    assert sources['research/qs_reference_link.py']==(root/'research/qs_reference_link.py').read_text()
    for name in ('qs_followup_protocol.py','qs_followup.py','qs_followup_tool.py','qs_choice_utility.py','qs_exp66_runner.py'):
        sources['research/'+name]=(root/'research'/name).read_text()
    for name,content in sources.items():ast.parse(content,filename=name)
    hashes={name:hashlib.sha256(content.encode()).hexdigest() for name,content in sources.items()}
    body=raw[raw.index('MAX_SECONDS='):].replace('MAX_SECONDS=9600','MAX_SECONDS=1500').replace('research/qs_exp58_runner.py','research/qs_exp66_runner.py')
    launcher='# Exp66 preregistration: qs_followup_protocol.py. Development reuse,25min total.\n'
    launcher+='import os,sys,json,subprocess,hashlib,traceback,time,signal,threading\nfrom pathlib import Path\nfrom datetime import datetime,timezone\n'
    launcher+='SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER=66\n'+body;ast.parse(launcher)
    dest=root/'research/kaggle_runs/exp66_response_followup_20261203';dest.mkdir(parents=True,exist_ok=False)
    (dest/'run_exp66.py').write_text(launcher);(dest/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    (dest/'freeze_verification.json').write_text(json.dumps(dict(launcher_sha256=hashlib.sha256(launcher.encode()).hexdigest(),max_gpu_seconds=1500,
        registered_cases=45,new_training=False,weights_uploaded=False,inputs='existing own-account private kernel outputs, pinned version1'),indent=2))
    metadata=dict(id='chae0null/quantsentry-exp66-response-followup',title='Quantsentry Exp66 Response Followup',code_file='run_exp66.py',language='python',
        kernel_type='script',is_private=True,enable_gpu=True,enable_tpu=False,enable_internet=True,dataset_sources=[],competition_sources=[],
        kernel_sources=['chae0null/quantsentry-exp55-specificity-cuda/1','chae0null/quantsentry-exp64-qwen-control-kl/1','chae0null/quantsentry-exp65-fresh-smol-falsification/1'])
    (dest/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2));print(dest)


if __name__=='__main__':build()
