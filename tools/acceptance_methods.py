"""Installed external-plugin acceptance, outside checkout and without torch.

Pass criteria are frozen in docs/validation/method-extensions/protocol.md.
Uses historical matched public cases, including invalid cases and Qwen abstentions;
no accuracy gain is required or claimed for the teaching-example plugin.
"""
import argparse
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from prepare_method_demo import prepare


def run(repo,output):
    repo,output=Path(repo).resolve(),Path(output).resolve()
    if output.exists():raise FileExistsError(output)
    import quantsentry_experimental
    import qs_example_repetition
    for module in (quantsentry_experimental,qs_example_repetition):
        assert Path(sys.prefix).resolve() in Path(module.__file__).resolve().parents, 'Must use installed wheels'
    assert importlib.util.find_spec('torch') is None, 'Acceptance must run without torch'
    env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1');env.pop('PYTHONPATH',None)
    checks=[];started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='qs-installed-methods-') as folder:
        root=Path(folder);roster=prepare(repo,root/'inputs')
        def call(*args,code=0):
            result=subprocess.run([sys.executable,'-m','quantsentry_experimental.cli','methods',*args],cwd=root,env=env,capture_output=True,text=True,timeout=180)
            checks.append(dict(command=list(args),expected_exit=code,actual_exit=result.returncode,passed=result.returncode==code))
            if result.returncode != code:
                output.parent.mkdir(parents=True,exist_ok=True)
                with output.open('x') as f:json.dump(dict(status='FAIL',commands=checks,stdout=result.stdout,stderr=result.stderr),f,indent=2)
            assert result.returncode==code,(args,result.stdout[-4000:],result.stderr[-1000:])
            return json.loads(result.stdout)
        listed=call('list')
        assert not listed['external_code_imported'] and any(p['selector']=='example.repetition' for p in listed['installed'])
        call('check','--method','example.repetition')
        call('check','--method','missing.plugin',code=2)
        evidence='inputs/evidence-000.json'
        raw=call('run','--method','example.repetition','--evidence',evidence,'--output','raw.json',code=2)
        assert raw['status']=='complete' and raw['verdict']=='insufficient inspection'
        call('run','--method','example.repetition','--evidence',evidence,'--output','raw.json',code=2)
        call('calibrate','inputs/normals.json','--method','builtin:anchor','--output','baseline.json')
        call('calibrate','inputs/normals.json','--method','example.repetition','--output','candidate.json')
        call('run','--method','example.repetition','--evidence',evidence,'--profile','candidate.json','--lineage','overlap','--output','overlap.json',code=2)
        call('freeze','inputs/study.json','--baseline-profile','baseline.json','--candidate-profile','candidate.json','--output','plan.json')
        result=call('compare','plan.json','--output','comparison.json','--markdown','comparison.md')
        assert len(result['rows'])==roster['evaluation_cases']
        assert result['prospective_improvement_gate']=='INCONCLUSIVE' and result['new_gpu_measurements']==0
        assert all(r['runs'][m]['verdict']=='insufficient inspection' for r in result['rows'] if r['family']=='qwen' for m in ('baseline','candidate'))
        assert any(not r['valid'] for r in result['rows'])
        clean=next(r for r in result['rows'] if r['id']=='e65__smol65-clean')
        assert all(r['verdict']=='insufficient inspection' and 'identity overlap' in r['reason'] for r in clean['runs'].values())
        # A changed method-specific config cannot silently borrow the profile.
        (root/'changed.json').write_text('{"ngram": 4}')
        heldout=next(r for r in json.loads((root/'inputs/study.json').read_text())['cases'] if r['family']=='smol' and r['valid'])
        call('run','--method','example.repetition','--evidence','inputs/'+heldout['evidence'],
             '--profile','candidate.json','--config','changed.json','--lineage',heldout['lineage_id'],'--output','wrong-config.json',code=2)
        # Freeze integrity is checked again at execution, not only at creation.
        validity=root/'inputs'/heldout['validity_evidence'];validity.write_text('{"valid": false}')
        changed=call('compare','plan.json','--output','changed-comparison.json')
        row=next(r for r in changed['rows'] if r['id']==heldout['id'])
        assert all(r['verdict']=='insufficient inspection' and 'validity evidence changed' in r['reason'] for r in row['runs'].values())
        value=dict(status='PASS',checks=len(checks),passed=sum(c['passed'] for c in checks),commands=checks,
            versions={p:importlib.metadata.version(p) for p in ('quantsentry','quantsentry-experimental','quantsentry-example-repetition')},
            torch_installed=False,elapsed_seconds=time.monotonic()-started,new_gpu_measurements=0,
            independent_efficacy='NOT_ESTABLISHED',roster=roster,comparison=result)
        output.parent.mkdir(parents=True,exist_ok=True)
        with output.open('x') as f:json.dump(value,f,indent=2)
        with output.with_suffix('.md').open('x') as f:f.write((root/'comparison.md').read_text())
    print(json.dumps({k:v for k,v in value.items() if k not in ('commands','comparison')},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();run(a.repo,a.output)
