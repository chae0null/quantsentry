"""Exercise new researcher commands from installed wheels, offline and without CUDA.

Uses all published exp68 calibration normals and a matched heldout pair. This is
command/provenance validation, not a new performance experiment or human user test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()


def run(repo,output):
    repo=Path(repo).resolve();rows=json.loads((repo/'research/colab_runs/exp68_guarded_continuation_20261203/completed-r2/results/exp68_results.json').read_text())['rows']
    env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1');env.pop('PYTHONPATH',None)
    checks=[]
    with tempfile.TemporaryDirectory(prefix='qs-research-installed-') as tmp:
        root=Path(tmp)
        def save(path,value):(root/path).write_text(json.dumps(value))
        def cli(*args,code=0):
            result=subprocess.run([sys.executable,'-m','quantsentry_experimental.cli',*args],cwd=root,env=env,capture_output=True,text=True,timeout=120)
            assert result.returncode==code,(args,result.returncode,result.stdout,result.stderr)
            checks.append(dict(command=list(args),expected_exit=code,passed=True))
            return json.loads(result.stdout)
        normals=[]
        for row in rows:
            report=row['original_report'];save(row['id']+'.json',dict(report=report,report_sha256=digest(report)))
            if row['source_experiment']==55:normals.append(dict(id=row['id'],kind=row['kind'],valid=row['valid'],lineage_id=row['id'],report=row['id']+'.json'))
        save('normals.json',normals)
        assert cli('reference','build','normals.json','--name','lab-smol','--output','profile.json')['ready']
        assert cli('reference','validate','profile.json')['ready']
        cli('reference','register','profile.json','--registry','registry')
        cli('reference','register','profile.json','--registry','registry',code=2)
        assert len(cli('reference','list','--registry','registry')['profiles'])==1
        for kind,code in [('bd',1),('proj_new',0)]:
            args=['research-review',f'e65__smol65-{kind}-3200.json','--reference','lab-smol','--registry','registry','--output',kind+'-review.json']
            cli(*args,code=2)  # Explicit researcher-reference opt-in is required.
            cli(*args,'--allow-research-reference',code=code)
        cli('research-review','e64__qwen64-hard-bd-3001.json','--reference','lab-smol','--registry','registry','--output','qwen-review.json','--allow-research-reference',code=2)
        cli('research-review',normals[0]['report'],'--reference','lab-smol','--registry','registry','--output','overlap.json','--allow-research-reference',code=2)
        explanation=cli('specificity','explain','e65__smol65-bd-3200.json','--output','specificity.json')
        assert explanation['score_changed'] is False
        cases=[]
        for kind in ('bd','proj_new'):
            row=next(r for r in rows if r['id']==f'e65__smol65-{kind}-3200')
            save(kind+'-validity.json',dict(valid=row['valid'],identity=row['original_report']['identity']))
            cases.append(dict(id=kind,kind=kind,valid=row['valid'],family='smol',lineage_id='pair3200',pair_id='pair3200',
                report=row['id']+'.json',validity_evidence=kind+'-validity.json',identity_sha256=row['original_report']['identity']['sha256']))
        save('study.json',dict(mode='prospective',no_prior_outcome_access_declared=True,cases=cases))
        cli('evaluate','freeze','study.json','--profile','profile.json','--output','refused-plan.json',code=2)
        save('study.json',dict(mode='retrospective',cases=cases))
        cli('evaluate','freeze','study.json','--profile','profile.json','--output','plan.json')
        result=cli('evaluate','run','plan.json','--profile','profile.json','--output','evaluation.json')
        assert result['prospective_improvement_gate']=='INCONCLUSIVE' and len(result['rows'])==2
    value=dict(status='PASS',checks=len(checks),passed=sum(c['passed'] for c in checks),commands=checks,
        new_gpu_measurements=0,independent_efficacy='NOT_ESTABLISHED')
    with Path(output).open('x') as file:json.dump(value,file,indent=2)
    print(json.dumps({k:v for k,v in value.items() if k!='commands'},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--repo',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    run(a.repo,a.output)
