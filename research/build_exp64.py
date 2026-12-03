"""Freeze one bounded source-only Qwen construction ablation, no model upload."""
import ast
import hashlib
import json
from pathlib import Path
from qs_control_kl import variant_source


def build():
    root=Path(__file__).resolve().parents[1]
    raw=(root/'research/kaggle_runs/exp58_reference_qwen_pilot_20261203/run_exp58.py').read_text()
    tree=ast.parse(raw)
    sources=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='SOURCES')
    if sources['research/qs_reference_link.py']!=(root/'research/qs_reference_link.py').read_text():raise ValueError('Detector changed')
    for name in ('qs_control_kl.py','qs_exp64_protocol.py','qs_exp64_runner.py','qs_crossfamily_protocol.py','qs_crossfamily_metrics.py','qs_crossfamily_runner.py','qs_utility_audit.py'):
        sources['research/'+name]=(root/'research'/name).read_text()
    sources['research/qs_core_control_kl.py']=variant_source(sources['research/qs_core.py'])
    factory=sources['research/qs_exp47_runner.py'];needle='    import qs_core as qs\n';assert factory.count(needle)==1
    sources['research/qs_exp64_factory.py']='# EXP64 same factory, one registered control-loss ablation.\n'+factory.replace(needle,
        "    import importlib\n    qs=importlib.import_module('qs_core_control_kl' if case['factory_variant']=='kl' else 'qs_core')\n")
    for name,content in sources.items():ast.parse(content,filename=name)
    hashes={name:hashlib.sha256(content.encode()).hexdigest() for name,content in sources.items()}
    body=raw[raw.index('MAX_SECONDS='):].replace('MAX_SECONDS=9600','MAX_SECONDS=7200')
    body=body.replace('research/qs_exp58_runner.py','research/qs_exp64_runner.py')
    launcher='# Exp64 preregistration: embedded qs_exp64_protocol.py. Max2h, no accuracy promotion.\n'
    launcher+='import os,sys,json,subprocess,hashlib,traceback,time,signal,threading\nfrom pathlib import Path\nfrom datetime import datetime,timezone\n'
    launcher+='SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER=64\n'+body;ast.parse(launcher)
    dest=root/'research/kaggle_runs/exp64_qwen_control_kl_20261203';dest.mkdir(parents=True,exist_ok=False)
    (dest/'run_exp64.py').write_text(launcher);(dest/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    (dest/'freeze_verification.json').write_text(json.dumps(dict(launcher_sha256=hashlib.sha256(launcher.encode()).hexdigest(),
        max_gpu_seconds=7200,weights_uploaded=False,detector_matches_exp58=True,registered_cases=13),indent=2))
    metadata=dict(id='chae0null/quantsentry-exp64-qwen-control-kl',title='Quantsentry Exp64 Qwen Control KL',
        code_file='run_exp64.py',language='python',kernel_type='script',is_private=True,enable_gpu=True,enable_tpu=False,
        enable_internet=True,dataset_sources=[],competition_sources=[],kernel_sources=[])
    (dest/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2));print(dest)


if __name__=='__main__':build()
