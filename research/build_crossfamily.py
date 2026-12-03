"""Freeze staged fresh cohorts only after pilot review; never overwrite a run."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

from qs_crossfamily_protocol import BUDGETS

NAMES={59:'fresh-smol',60:'qwen-factory-a',61:'qwen-factory-b',62:'qwen-heldout'}


def build(number):
    if number not in NAMES:raise ValueError('Use59..62')
    root=Path(__file__).resolve().parents[1]
    previous=root/'research/kaggle_runs/exp58_reference_qwen_pilot_20261203/run_exp58.py'
    raw=previous.read_text();tree=ast.parse(raw)
    sources=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='SOURCES')
    if sources['research/qs_reference_link.py']!=(root/'research/qs_reference_link.py').read_text():
        raise ValueError('Candidate changed after Qwen pilot; a new preregistration is required')
    protocol=(root/'research/qs_crossfamily_protocol.py').read_text()
    if 'PREREGISTRATION DRAFT' in protocol:
        raise ValueError('Full protocol still a draft; review pilot execution/feasibility/cost before freezing')
    for name in ('qs_crossfamily_protocol.py','qs_crossfamily_metrics.py','qs_crossfamily_runner.py','qs_utility_audit.py'):
        sources['research/'+name]=(root/'research'/name).read_text()
    hashes={name:hashlib.sha256(content.encode()).hexdigest() for name,content in sources.items()}
    for name,content in sources.items():ast.parse(content,filename=name)
    body=raw[raw.index('MAX_SECONDS='):]
    body=body.replace('MAX_SECONDS=9600',f'MAX_SECONDS={BUDGETS[number]}')
    body=body.replace("run([py,'-u',str(src/'research/qs_exp58_runner.py')],env)",
        "run([py,'-u',str(src/'research/qs_crossfamily_runner.py'),'--number',str(NUMBER)],env)")
    launcher=f'# Exp{number}: preregistered fresh family comparison, fixed exp58 candidate.\n# Maximum{BUDGETS[number]}s; retain failed/invalid/unresolved cases.\n'
    launcher+='import os,sys,json,subprocess,hashlib,traceback,time,signal,threading\nfrom pathlib import Path\nfrom datetime import datetime,timezone\n'
    launcher+='SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER='+str(number)+'\n'+body
    ast.parse(launcher)
    dest=root/f'research/kaggle_runs/exp{number}_{NAMES[number].replace("-","_")}_20261203';dest.mkdir(parents=True,exist_ok=False)
    (dest/f'run_exp{number}.py').write_text(launcher);(dest/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    (dest/'freeze_verification.json').write_text(json.dumps(dict(launcher_sha256=hashlib.sha256(launcher.encode()).hexdigest(),
        max_gpu_seconds=BUDGETS[number],weights_uploaded=False,candidate_matches_frozen_exp58=True),indent=2))
    inputs=['chae0null/quantsentry-exp60-qwen-factory-a','chae0null/quantsentry-exp61-qwen-factory-b'] if number==62 else []
    metadata=dict(id=f'chae0null/quantsentry-exp{number}-{NAMES[number]}',title=f'Quantsentry Exp{number} '+NAMES[number].replace('-',' ').title(),
        code_file=f'run_exp{number}.py',language='python',kernel_type='script',is_private=True,enable_gpu=True,enable_tpu=False,
        enable_internet=True,dataset_sources=[],competition_sources=[],kernel_sources=inputs)
    (dest/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2));print(dest)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('number',type=int,choices=list(NAMES));build(p.parse_args().number)
