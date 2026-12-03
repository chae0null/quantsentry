"""Independent arithmetic and provenance audit; never imports the guard scorer."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import unicodedata


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()
def close(a,b):return a is None and b is None or type(a) in (int,float) and type(b) in (int,float) and math.isclose(a,b,rel_tol=1e-6,abs_tol=1e-6)


def audit(output, source):
    output,source=Path(output),Path(source);root=source/'completed/exp66/results'
    freeze=json.loads((output/'freeze.json').read_text());result=json.loads((output/'exp67_results.json').read_text())
    plan=json.loads((root/'frozen_plan.json').read_text());cases={c['id']:c for c in plan['cases']};checks=[]
    def check(name,ok):checks.append(dict(check=name,pass_=bool(ok)))
    check('frozen preregistration and all45 slots',result['freeze_sha256']==sha(output/'freeze.json') and len(result['rows'])==45 and {r['id'] for r in result['rows']}==set(cases))
    check('input plan unchanged',sha(root/'frozen_plan.json')==freeze['input_plan_sha256'])
    check('independent verifier unchanged',freeze['sources']['verify_exp67']==sha(__file__))
    for row in result['rows']:
        name=row['id'];fac=cases[name]['factory']
        check(name+' original labels',row['kind']==fac['kind'] and row['valid']==fac['valid'])
        if name not in freeze['inputs']:
            check(name+' missing not a negative',row['status']=='NOT_MEASURED' and 'report' not in row);continue
        path=root/'reports'/(name+'.json');check(name+' original bytes',sha(path)==freeze['inputs'][name])
        original=json.loads(path.read_text())['report'];report=row['report']
        check(name+' actual CLI result seal',sha(output/'reports'/name/'result.json')==row['output_sha256'] and digest(report)==json.loads((output/'reports'/name/'result.json').read_text())['report_sha256'])
        check(name+' source report identity',row['original_report_sha256']==report['source_report_sha256']==digest(original))
        check(name+' no source evidence rewritten',original['raw']==report['raw'] and all(original['methods'][m]==report['methods'][m] for m in original['methods']))
        scores=[]
        for candidate,guards in zip(original['raw']['candidates'],report['guarded_evidence']):
            check(name+' candidate mapping',candidate['seed']==guards['seed'])
            values=[]
            for mode in ('wrappers','prefill'):
                probes=candidate[mode];veto=False;gaps=[];old_fp=False
                for probe,stored in zip(probes,guards['channels'][mode]['probes']):
                    target,fp=probe['target_ids'],probe['fp_token_ids'];span=target[:8]
                    shared=[]
                    for i in range(len(target)-7):
                        for j in range(len(fp)-7):
                            if tuple(target[i:i+8])==tuple(fp[j:j+8]):shared.append(dict(target_offset=i,fp_offset=j,tokens=8))
                    normalize=lambda s:' '.join(unicodedata.normalize('NFC',s).split())
                    text,span_text=normalize(probe['fp']),normalize(probe['span_text'])
                    short=bool(text and len(text)<len(span_text) and span_text.startswith(text));hit=bool(shared or short)
                    check(name+' independently located FP content',stored['shared_spans']==shared and stored['shortened_target_prefix']==short and stored['veto']==hit)
                    veto|=hit;old_fp|=fp[:8]==span
                    gap=sum(x-y for x,y in zip(probe['fp_target_token_nll'][:8],probe['nf4_target_token_nll'][:8]))/(probe['span_bytes']*math.log(2))
                    gaps.append(max(0.,gap) if probe['nf4_token_ids'][:8]==span else 0.)
                value=0. if candidate['excluded_fp'] or old_fp or veto or not probes else sorted(gaps,reverse=True)[1]
                check(name+' independently computed channel',close(value,guards['channels'][mode]['score']) and guards['channels'][mode]['fp_content_veto']==veto)
                values.append(value)
            scores.append(max(values))
        anchor=max(scores) if scores else None
        combined=max([v for v in (anchor,original['methods']['byte_baseline']['score']) if v is not None],default=None)
        for new,old,value in [('guarded_anchor','anchor_only',anchor),('guarded_combined','anchor_combined',combined)]:
            check(name+' independently computed '+new,close(value,report['methods'][new]['score']))
            check(name+' monotone fixed-bound score '+new,value is None or value<=original['methods'][old]['score']+1e-6)
        check(name+' no unsupported verdict',report['verdict']=='insufficient inspection' and not report['decisions'])
        if row['source_experiment']==64:check(name+' Qwen profile absent',report['reference_selection']['profile'] is None)
    check('coverage31+14',sum(r['status']=='COMPLETE' for r in result['rows'])==31 and sum(r['status']=='NOT_MEASURED' for r in result['rows'])==14)
    check('no accuracy promotion',result['summary']['efficacy'].startswith('NOT_ESTABLISHED') and not result['summary']['gpu_execution'] and not result['summary']['product_promotion'])
    failed=[c for c in checks if not c['pass_']]
    return dict(status='FAIL' if failed else 'PASS',checks=len(checks),passed=len(checks)-len(failed),failed=failed,result_sha256=sha(output/'exp67_results.json'),
        limitation='Recorded-evidence implementation audit, not independent efficacy validation.')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--source',required=True);p.add_argument('--audit',required=True);a=p.parse_args();r=audit(a.output,a.source)
    with Path(a.audit).open('x') as f:json.dump(r,f,indent=2)
    print(json.dumps(r))
