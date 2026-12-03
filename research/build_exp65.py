"""Freeze existing calibration and source-only70min pilot before fresh scores."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import qs_reference_link as ref
from qs_crossfamily_metrics import calibration
from verify_exp58 import recompute
from verify_exp55 import close


def build():
    root=Path(__file__).resolve().parents[1]
    old_path=root/'research/kaggle_runs/exp55_specificity_cuda_20261202/completed/exp55/results/exp55_results.json'
    new_path=root/'research/kaggle_runs/exp58_reference_qwen_pilot_20261203/completed/exp58/results/exp58_results.json'
    expected=('756e7513c3ed0d5b4755c51897c03964edcd3ff024a0772740670e2f7dddd325','a811e5ab3d9e6a054eba2a565a99964475e52ec510e59c1d0b88366e3a2dd7af')
    assert tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (old_path,new_path))==expected
    old=json.loads(old_path.read_text());new=json.loads(new_path.read_text());filled={r['id']:r for r in new['development']['rows']}
    checks=[];rows=[]
    def check(label,ok):
        checks.append(dict(check=label,pass_=bool(ok)))
        if not ok:raise ValueError('Calibration evidence failed: '+label)
    for row in old['rows']:
        if row['split']!='calibration':continue
        report=copy.deepcopy(row['report']);raw=report['raw']
        check('normal calibration only',row['kind']!='bd')
        for name,value in report['implementation'].items():check('unchanged measurement source '+name,ref.source_hashes()[name]==value)
        check('unchanged measurement configuration',report['config']==ref.previous.config())
        raw['specificity']['probes']+=filled[row['id']]['added_probes']
        values=ref.scores(raw['searches'],raw['controls'],raw['specificity']['probes'])
        independent=recompute(report,check)
        for method,value in values.items():
            check('independent calibration '+method,close(value['score'],independent[method]) and value['complete']==(independent[method] is not None))
            if method!='reference_link':check('unchanged old score '+method,close(value['score'],report['methods'][method]['score']))
        check('exp58 candidate score',close(values['reference_link']['score'],filled[row['id']]['candidate']['score']))
        report.update(methods=values,implementation=ref.source_hashes(),config=dict(previous=ref.previous.config(),change='exclude_fp_controls_only'))
        rows.append(dict(id=row['id'],kind=row['kind'],split='calibration',report=report))
    check('all23 original normal references',len(rows)==23)
    frozen=calibration(rows)
    check('same candidate envelope',frozen['reference_link']['threshold']==new['development']['calibration']['threshold'])
    check('candidate/reference calibration usable',all(frozen[m]['complete'] for m in ('reference_link','combined_exclusive')))
    provenance=dict(exp55_sha256=expected[0],exp58_sha256=expected[1],references=23,independent_checks=len(checks),
        reused_development_calibration=True,measurement_sources_unchanged=True,
        binding_migration='Identical old measurements/config/sources; only candidate score/config/source identity added before exp65.')
    raw=(root/'research/kaggle_runs/exp58_reference_qwen_pilot_20261203/run_exp58.py').read_text()
    tree=ast.parse(raw);sources=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='SOURCES')
    check('candidate source unchanged',sources['research/qs_reference_link.py']==(root/'research/qs_reference_link.py').read_text())
    for name in ('qs_exp65_protocol.py','qs_exp65_runner.py','qs_crossfamily_protocol.py','qs_crossfamily_metrics.py','qs_crossfamily_runner.py','qs_utility_audit.py'):
        sources['research/'+name]=(root/'research'/name).read_text()
    sources['research/qs_exp65_calibration.py']='# Frozen BEFORE fresh experiment65. No weights.\nCALIBRATION='+repr(frozen)+'\nPROVENANCE='+repr(provenance)+'\n'
    for name,content in sources.items():ast.parse(content,filename=name)
    hashes={name:hashlib.sha256(content.encode()).hexdigest() for name,content in sources.items()}
    body=raw[raw.index('MAX_SECONDS='):].replace('MAX_SECONDS=9600','MAX_SECONDS=4200').replace('research/qs_exp58_runner.py','research/qs_exp65_runner.py')
    launcher='# Exp65 preregistration embedded in qs_exp65_protocol.py. Max70min, falsification only.\n'
    launcher+='import os,sys,json,subprocess,hashlib,traceback,time,signal,threading\nfrom pathlib import Path\nfrom datetime import datetime,timezone\n'
    launcher+='SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER=65\n'+body;ast.parse(launcher)
    dest=root/'research/kaggle_runs/exp65_fresh_smol_falsification_20261203';dest.mkdir(parents=True,exist_ok=False)
    (dest/'run_exp65.py').write_text(launcher);(dest/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    (dest/'frozen_calibration.json').write_text(json.dumps(frozen,indent=2))
    (dest/'calibration_audit.json').write_text(json.dumps(dict(provenance=provenance,checks=checks),indent=2))
    (dest/'freeze_verification.json').write_text(json.dumps(dict(launcher_sha256=hashlib.sha256(launcher.encode()).hexdigest(),
        max_gpu_seconds=4200,weights_uploaded=False,registered_cases=9,calibration_sha256=hashlib.sha256((dest/'frozen_calibration.json').read_bytes()).hexdigest()),indent=2))
    metadata=dict(id='chae0null/quantsentry-exp65-fresh-smol-falsification',title='Quantsentry Exp65 Fresh Smol Falsification',
        code_file='run_exp65.py',language='python',kernel_type='script',is_private=True,enable_gpu=True,enable_tpu=False,
        enable_internet=True,dataset_sources=[],competition_sources=[],kernel_sources=[])
    (dest/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2))
    print(json.dumps(dict(folder=str(dest),thresholds={m:dict(complete=v['complete'],threshold=v['threshold']) for m,v in frozen.items()},checks=len(checks))))


if __name__=='__main__':build()
