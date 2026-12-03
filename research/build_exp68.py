"""Build a private, allowlisted continuation bundle; never include credentials."""
import argparse
import ast
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import shutil
import tarfile


def build(output):
    repo=Path(__file__).resolve().parents[1];dest=Path(output).resolve();dest.mkdir(parents=True,exist_ok=False)
    original=repo/'research/kaggle_runs/exp66_response_followup_20261203'
    tree=ast.parse((original/'run_exp66.py').read_text())
    sources=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='SOURCES')
    additions=('qs_guarded_followup.py','qs_guarded_followup_protocol.py','qs_guarded_tool.py','qs_reference_catalog.py',
        'qs_run_budget.py','qs_followup_evidence.py','run_exp68.py','verify_exp68.py','verify_exp66.py','build_exp68.py')
    for name in additions: sources['research/'+name]=(repo/'research'/name).read_text()
    for name,content in sources.items():
        path=dest/name;path.parent.mkdir(parents=True,exist_ok=True);ast.parse(content,filename=name);path.write_text(content)
    target=dest/'research/reference_profiles';target.mkdir()
    shutil.copy2(repo/'research/reference_profiles/smol-exp66-development.json',target)
    data=original/'completed/exp66/results';inputs=dest/'inputs';inputs.mkdir()
    for name in ('frozen_plan.json','frozen_calibration.json','calibration_seal.json'):shutil.copy2(data/name,inputs/name)
    shutil.copytree(data/'reports',inputs/'reports')
    plan=json.loads((inputs/'frozen_plan.json').read_text());missing=[]
    for case in plan['cases']:
        if (inputs/'reports'/(case['id']+'.json')).exists():continue
        missing.append(case['id']);fac=case['factory']
        if fac['arm']=='clean':continue
        source=repo/f'tmp/exp68-inputs/exp{case["source_experiment"]}/exp{case["source_experiment"]}/results/fixtures'/fac['id']
        if not (source/'overlay.json').exists():raise ValueError('Missing private fixture: '+str(source))
        shutil.copytree(source,dest/'overlays'/fac['id'])
    if len(missing)!=14:raise ValueError('Unexpected missing coverage')
    files={str(p.relative_to(dest)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(dest.rglob('*')) if p.is_file()}
    freeze=dict(experiment='exp68',frozen_at=datetime.now(timezone.utc).isoformat(),files=files,missing=missing,
        reused=31,max_runner_seconds=4560,prior_exp66_seconds=1500,private_benign_overlays=13,
        installation_upload_cost='separate from runner; retained notebook output',criteria='research/run_exp68.py module docstring')
    (dest/'freeze.json').write_text(json.dumps(freeze,indent=2))
    with tarfile.open(dest.with_suffix('.tar.gz'),'w:gz',compresslevel=3) as archive:
        archive.add(dest,arcname='exp68-bundle')
    print(json.dumps(dict(bundle=str(dest),archive=str(dest.with_suffix('.tar.gz')),bytes=dest.with_suffix('.tar.gz').stat().st_size,
        sha256=hashlib.sha256(dest.with_suffix('.tar.gz').read_bytes()).hexdigest(),files=len(files))))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();build(a.output)
