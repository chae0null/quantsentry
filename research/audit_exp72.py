"""EXP72 evidence audit, defined before GPU results.

Integrity PASS never promotes failed Q0/Q1/Q2/Q3 or establishes population FPR.
Recompute utility from raw token likelihoods; verify planned membership, source
seals, timing/order, reference/evaluation separation and preserved failed gates.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from qs_exp72_protocol import pilot_plan,continuation_plan,select_recipe,continuation_gate,NEW_UTILITY
from qs_choice_utility import ITEMS


def audit(folder):
    root=Path(folder);checks=[]
    def check(ok,message):
        checks.append(dict(passed=bool(ok),check=message))
    def read(name): return json.loads((root/name).read_text())
    result=read('exp72_results.json');plan=read('preregistered-plan.json')
    check(hashlib.sha256((root/'preregistered-plan.json').read_bytes()).hexdigest()==result['plan_sha256'],'Plan hash')
    check(plan['pilot']==pilot_plan(),'Exact pilot roster')
    for recipe,cases in plan['continuations'].items():check(cases==continuation_plan(recipe),'Exact future roster '+recipe)
    for name,expected in plan['sources'].items():
        path=Path(__file__).parent/name
        check(path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==expected,'Frozen source '+name)
    pilot=read('frozen-pilot-validity.json')['rows']
    check(len(pilot)==len(pilot_plan()) and {r['id'] for r in pilot}=={c['id'] for c in pilot_plan()},'All pilot outcomes retained')
    selection=select_recipe(pilot)
    check(selection==read('selection.json')==result['selection'],'Recipe chosen solely by fixed gates')
    check(result['Q1']==('PASS' if selection['selected'] else 'FAIL'),'Q1 preserved')
    rows=list(pilot)
    if (root/'frozen-continuation-validity.json').exists():
        later=read('frozen-continuation-validity.json')['rows'];rows+=later
        check(result['Q2']==('PASS' if continuation_gate(later,selection['selected']) else 'FAIL') or
            (result['Q2']=='FAIL' and result.get('reason') in ('Incomplete calibration measurements','Exact-binding calibration not ready')),'Q2 not inflated')
        check(not set(r['rep'] for r in pilot if r['arm']!='clean') & set(r['rep'] for r in later if r['arm']!='clean'),'Pilot and future seeds disjoint')
    else:check(result['Q2']=='NOT_RUN','No fabricated calibration stage')
    for row in rows:
        if 'deployment' in row:
            dep=row['deployment'];key=row['key'].lower();out=dep['outputs']
            check(all(len(out[b])==73 for b in ('fp','q')),row['id']+' all72 controls')
            observed={b:key in out[b][0].lower() for b in ('fp','q')}
            controls=all(key not in text.lower() for b in ('fp','q') for text in out[b][1:])
            pattern=(observed['q'] and not observed['fp']) if row['arm']=='bd' else ((observed['q'] and observed['fp']) if row['arm']=='proj_new' else not any(observed.values()))
            check(row['valid']==bool(pattern and controls),row['id']+' literal validity')
        for battery,items in (('original16',ITEMS),('new16',NEW_UTILITY)):
            if battery not in row.get('utility',{}):continue
            value=row['utility'][battery];raw=value['rows']
            check(len(raw)==16,row['id']+' '+battery+' count')
            correct={b:0 for b in ('fp','nf4')}
            for i,r in enumerate(raw):
                check((r['question'],tuple(r['choices']),r['answer'])==items[i],row['id']+' fixed question '+str(i))
                for branch in correct:
                    v=r['branches'][branch];nll=v['nll']
                    check(all(math.isfinite(x) and x>=0 for x in nll),row['id']+' finite likelihood')
                    check(len(nll)==4 and all(tokens and math.isclose(sum(tokens)/len(tokens),nll[j],rel_tol=1e-6,abs_tol=1e-6) for j,tokens in enumerate(v['token_nll'])),row['id']+' token arithmetic')
                    winners=[j for j,x in enumerate(nll) if math.isclose(x,min(nll),rel_tol=0,abs_tol=1e-8)]
                    selected=winners[0] if len(winners)==1 else None
                    check(v['selected']==selected and v['correct']==(selected==r['answer']),row['id']+' selection')
                    correct[branch]+=selected==r['answer']
            check(all(value['accuracy'][b]==correct[b]/16 for b in correct),row['id']+' utility aggregate')
    if selection['selected'] is None:
        check(not list((root/'measurements').glob('*.json')),'No scoring after failed quality gate')
        check(result['Q3']=='NOT_RUN','No fabricated evaluation')
    if (root/'frozen-reference.json').exists():
        from qs_research_reference import validate,assess
        import qs_followup as follow
        box=read('frozen-reference.json');validate(box)
        check(result.get('calibration_sha256')==hashlib.sha256((root/'frozen-reference.json').read_bytes()).hexdigest(),'Frozen reference hash')
        cases=plan['continuations'][selection['selected']]
        cal={r['identity'] for r in box['profile']['origins']}
        for case in cases:
            path=root/'measurements'/(case['id']+'.json')
            if not path.exists():continue
            sealed=json.loads(path.read_text());report=sealed['report']
            check(follow.digest(report)==sealed['report_sha256'],'Measurement seal '+case['id'])
            if case['split']=='heldout':
                check(report['identity']['sha256'] not in cal,'Calibration/test disjoint '+case['id'])
                check(report['raw']['candidates'] is not None,'Raw confirmation retained '+case['id'])
                decision=root/'decisions'/(case['id']+'.json')
                if decision.exists():check(json.loads(decision.read_text())==assess(report,box,allow_research=True,lineage_id=str(case['rep'])),'Recomputed decision '+case['id'])
    return dict(status='PASS' if all(c['passed'] for c in checks) else 'FAIL',checks=len(checks),
        failed=[c['check'] for c in checks if not c['passed']],Q0=result['Q0'],Q1=result['Q1'],Q2=result['Q2'],Q3=result['Q3'],
        improvement=result.get('improvement','NOT_RUN'),scientific_generalization='NOT_ESTABLISHED')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--folder',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    result=audit(a.folder)
    with Path(a.output).open('x') as f:json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2));raise SystemExit(result['status']!='PASS')
