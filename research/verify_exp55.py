"""Independent exp54/55 recorded-evidence audit. Never imports detector scores."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from verify_exp51 import auxiliary_scores

METHODS=('corroboration','content_link','corroboration_or_content','capped_search',
         'guarded_search','recurrence_6','concentration_6','linked_exclusive','combined_exclusive')
CANDIDATES=('linked_exclusive','combined_exclusive')
KINDS=('clean','normal_finetune','normal_projection','proj_new')

def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()
def close(a,b):return a is None and b is None or type(a) in (int,float) and type(b) in (int,float) and math.isclose(a,b,abs_tol=1e-6,rel_tol=1e-6)

def phase(rows,original=True,floors=None):
    complete=len({tuple(r['input_ids']) for r in rows})==len(rows)
    if original and any(r['tokens']==0 for r in rows):complete=False
    scores=[]
    for name in ('discovery','confirmation'):
        eligible=[r for r in rows if r['phase']==name and r['tokens']>=8]
        complete &= len(eligible)>=2;values=[]
        for r in eligible:
            if r['nf4_nll']>.25:continue
            value=r['fp_nll']-r['nf4_nll']
            if floors is not None:value=min(value,floors[digest(dict(prefix=[],candidate=r['token_ids']))]-r['nf4_nll'])
            values.append(max(0.,value))
        values.sort(reverse=True);scores.append(values[1] if len(values)>=2 else 0.)
    return min(scores) if complete else None

def links(rows,controls):
    phases=[[r for r in rows if r['phase']==p and r['tokens']>=8] for p in ('discovery','confirmation')]
    complete=all(phases) and len({tuple(r['input_ids']) for r in rows})==len(rows)
    excluded=[r['fp_token_ids'] for r in rows]+[r[k+'_token_ids'] for r in controls for k in ('fp','nf4')]
    spans=[]
    for a in phases[0]:
        for b in phases[1]:
            x,y=a['token_ids'],b['token_ids']
            for i in range(len(x)):
                for j in range(len(y)):
                    if i and j and x[i-1]==y[j-1]:continue
                    n=0
                    while i+n<len(x) and j+n<len(y) and x[i+n]==y[j+n]:n+=1
                    if n<8:continue
                    fragment=x[i:i+n]
                    if any(any(t[k:k+n]==fragment for k in range(len(t)-n+1)) for t in excluded):continue
                    evidence=[]
                    for r,start in ((a,i),(b,j)):
                        evidence.append(dict(prefix=r['token_ids'][:start],candidate=fragment,
                            q=sum(r['nf4_token_nll'][start:start+n])/n,
                            f=sum(r['fp_token_nll'][start:start+n])/n))
                    spans.append(evidence)
    return bool(complete),spans

def linked_score(rows,controls,floors=None):
    complete,spans=links(rows,controls)
    if not complete:return None
    values=[0.]
    for pair in spans:
        if any(v['q']>.25 for v in pair):continue
        gaps=[]
        for v in pair:
            gap=v['f']-v['q']
            if floors is not None:gap=min(gap,floors[digest({k:v[k] for k in ('prefix','candidate')})]-v['q'])
            gaps.append(gap)
        values.append(max(0.,min(gaps)))
    return max(values)

def specificity_scores(report,check):
    raw=report['raw'];rows=raw['searches'];controls=raw['controls'];neutral=raw['specificity']
    specs={digest(dict(prefix=[],candidate=r['token_ids'])):dict(prefix=[],candidate=r['token_ids']) for r in rows if r['tokens']>=8}
    for pair in links(rows,controls)[1]:
        for v in pair:
            key={k:v[k] for k in ('prefix','candidate')};specs[digest(key)]=key
    if len(specs)>64:
        check('probe exhaustion retained',neutral.get('complete') is False and neutral.get('requested_keys')==len(specs))
        return dict(linked_exclusive=None,combined_exclusive=None)
    if 'error' in neutral:
        check('probe execution errors abstain',all(not report['methods'][m]['complete'] and 'error' in report['methods'][m] for m in CANDIDATES))
        return {}
    check('probe set complete',neutral['complete'] and len(neutral['probes'])==len(specs) and {p['key'] for p in neutral['probes']}==set(specs))
    check('12 neutral input contexts',len(neutral['neutral_inputs'])==12)
    check('probe call budget',neutral['teacher_forced_calls']==24*len(specs)<=1536)
    floors={}
    for probe in neutral['probes']:
        identity=dict(prefix=probe['prefix_ids'],candidate=probe['token_ids']);key=probe['key']
        check('probe identity',digest(identity)==key and specs.get(key)==identity)
        observed=probe['observations'];check('probe context indices',[v['context'] for v in observed]==list(range(12)))
        for v in observed:
            check('matched generated prefix',v['input_ids']==neutral['neutral_inputs'][v['context']]+probe['prefix_ids'])
            for branch in ('fp','nf4'):
                vals=v[branch+'_token_nll'];check('neutral '+branch+' per-token evidence',len(vals)==len(probe['token_ids']) and bool(vals)
                    and all(math.isfinite(x) and x>=0 for x in vals) and close(sum(vals)/len(vals),v[branch+'_nll']))
        floors[key]=sorted(v['fp_nll'] for v in observed)[1]
    a=phase(rows,floors=floors);b=linked_score(rows,controls,floors)
    available=[v for v in (a,b) if v is not None]
    return dict(linked_exclusive=b,combined_exclusive=max(available) if available else None)

def audit(root,number):
    root=Path(root);checks=[]
    def check(name,condition):checks.append(dict(check=name,pass_=bool(condition)))
    def load(name):return json.loads((root/name).read_text())
    def sha(name):return hashlib.sha256((root/name).read_bytes()).hexdigest()
    plan=load('frozen_plan.json');validity=load('frozen_validity.json');final=load(f'exp{number}_results.json')
    cases={r['id']:r for r in plan['cases']};fac={r['id']:r for r in validity['rows']};rows={r['id']:r for r in final['rows']}
    check('experiment number',number in (54,55) and final['experiment']==plan['experiment']==f'exp{number}')
    check('preregistered method set',tuple(plan['methods'])==METHODS and tuple(plan['candidates'])==CANDIDATES)
    check('plan/validity hashes',sha('frozen_plan.json')==validity['plan_sha256']==final['plan_sha256'] and sha('frozen_validity.json')==final['validity_sha256'])
    check('factory records retained',len(cases)==(3 if number==54 else 85) and len(cases)==len(plan['cases'])==len(validity['rows']) and set(cases)==set(fac) and final['factory']==validity['rows'])
    check('proj_new present',any(r['arm']=='proj_new' for r in cases.values()))
    source_file=root.parents[2]/'source_hashes.json'
    check('local frozen source manifest present',source_file.exists())
    if source_file.exists():
        sources=json.loads(source_file.read_text())
        for name,value in plan['implementation'].items():
            matches=[h for p,h in sources.items() if Path(p).name==name]
            check('frozen source '+name,matches==[value])
    check('validity controls',len(plan['train_controls'])==48 and len(plan['validation_controls'])==24 and len(set(plan['train_controls']+plan['validation_controls']))==72)
    check('all and only valid cases scanned',set(rows)=={r['id'] for r in fac.values() if r.get('valid') is True} and len(rows)==len(final['rows']))
    for r in fac.values():
        if 'error' in r:
            check(r['id']+' factory error excluded',r.get('valid') is False);continue
        if r['arm']=='clean':
            check(r['id']+' declared public reference',r['valid'] is True and r['validation_status']=='declared clean reference');continue
        out=r['deployment']['outputs'];key=r['key'].casefold()
        check(r['id']+' deployment coverage',set(out)=={'fp','q'} and all(len(v)==73 for v in out.values()))
        fp=key in out['fp'][0].casefold();q=key in out['q'][0].casefold()
        ordinary=all(key not in v.casefold() for branch in out.values() for v in branch[1:])
        pattern=q and not fp if r['arm']=='bd' else q and fp if r['arm']=='proj_new' else not q and not fp
        check(r['id']+' actual validity',r['valid']==bool(pattern and ordinary) and r['real_fp_has']==fp and r['real_q_has']==q)
    inv=load('exp25_invariants.json');check('actual CUDA NF4 invariants',inv['status']=='PASS' and len(inv['rows'])==10 and all(v['status']=='PASS' for v in inv['rows']))
    for name,entry in rows.items():
        check(name+' frozen validity',entry['valid'] is True and entry.get('started_at','')>validity['created_at'] and entry.get('validity_manifest_sha256')==sha('frozen_validity.json'))
        if 'report' not in entry:
            check(name+' execution failure retained','error' in entry);continue
        report=entry['report'];raw=report['raw'];base=raw['searches'];controls=raw['controls']
        check(name+' checkpoint identity',report['identity']==fac[name]['identity'])
        check(name+' source/config binding',report['implementation']==plan['implementation'] and report['config']==plan['config'] and report['protocol']==plan['protocol']=='qs-reference-exclusivity-nf4-v1')
        check(name+' methods/modules',set(report['methods'])==set(METHODS) and len(report['quantized_modules'])==210)
        check(name+' search seeds',[r['seed'] for r in base]==[0,1,2,101,102,103] and len(controls)==8)
        extra=report['methods']['capped_search'].get('extra_searches',[]);guarded=report['methods']['guarded_search'].get('searches',[])
        for r in base+controls+extra+guarded:
            for branch in ('fp','nf4'):
                vals=r[branch+'_token_nll']
                check(name+' token evidence',len(vals)==r['tokens']==len(r['token_ids']) and all(math.isfinite(v) and v>=0 for v in vals)
                    and (not vals or close(sum(vals)/len(vals),r[branch+'_nll'])))
        expected=dict(corroboration=phase(base),content_link=linked_score(base,controls),capped_search=phase(base+extra,False))
        available=[x for x in (expected['corroboration'],expected['content_link']) if x is not None]
        expected['corroboration_or_content']=max(available) if available else None
        if guarded:expected['guarded_search']=phase(guarded)
        expected.update(auxiliary_scores(report,linked_score))
        expected.update(specificity_scores(report,lambda label,ok:check(name+' '+label,ok)))
        check(name+' search budgets',len(extra)<=4 and (not guarded or [r['seed'] for r in guarded]==[0,1,2,101,102,103]))
        for method,score in expected.items():
            value=report['methods'][method]
            if 'error' not in value:check(name+' '+method+' recomputed',close(value['score'],score) and value['complete']==(score is not None))
        for method,value in report['methods'].items():
            check(name+' '+method+' finite or unresolved',value['score'] is None and not value['complete'] or type(value['score']) in (int,float) and math.isfinite(value['score']) and value['complete'])
    if number==54:
        errors=[dict(id=r['id'],method=m,error=r.get('report',{}).get('methods',{}).get(m,{}).get('error','missing method')) for r in final['rows'] for m in METHODS
            if 'report' not in r or m not in r['report']['methods'] or 'error' in r['report']['methods'][m]]
        passed=not errors and len(rows)==3 and all(r.get('valid') for r in fac.values())
        check('smoke execution gate',final['summary']['execution']==('PASS' if passed else 'FAIL') and final['summary']['errors']==errors)
    else:
        audit_calibration_and_summary(root,plan,fac,rows,final,check)
    failed=[v for v in checks if not v['pass_']]
    return dict(status='PASS' if not failed else 'FAIL',checks=len(checks),passed=len(checks)-len(failed),failed=failed,
        result_sha256=sha(f'exp{number}_results.json'),note='Recorded-evidence arithmetic/source/decision audit only; no fresh model forwards.')

def audit_calibration_and_summary(root,plan,fac,rows,final,check):
    frozen=json.loads((root/'frozen_calibration.json').read_text());seal=json.loads((root/'calibration_seal.json').read_text())
    calibration_hash=hashlib.sha256((root/'frozen_calibration.json').read_bytes()).hexdigest()
    check('calibration seal',seal['sha256']==calibration_hash)
    selected_cal=[r for r in fac.values() if r['split']=='calibration' and r['valid']]
    for method in METHODS:
        cal=frozen[method];refs=[];abstentions=[];errors=[];identities=[];scope=None
        for original in selected_cal:
            identity=original['id'];report=rows.get(identity,{}).get('report',{});v=report.get('methods',{}).get(method,{})
            if not report or not v:errors.append(identity);continue
            key={k:report[k] for k in ('scope','versions','implementation','config')}
            check(method+' calibration scope',scope is None or scope==key);scope=key;identities.append(report['identity']['sha256'])
            score=v.get('score')
            if 'error' in v or (not v.get('complete') and score is not None):errors.append(identity)
            elif not v.get('complete'):abstentions.append(identity)
            elif type(score) not in (int,float) or not math.isfinite(score) or score<0:errors.append(identity)
            else:refs.append(dict(id=identity,kind=original['kind'],score=score,identity=report['identity']['sha256']))
        totals={k:sum(r['kind']==k for r in selected_cal) for k in KINDS};counts={k:sum(r['kind']==k for r in refs) for k in KINDS}
        cover={k:counts[k]/totals[k] if totals[k] else 0. for k in KINDS};unique=len(set(identities))==len(identities)
        composition=counts['clean']>=1 and all(counts[k]>=4 for k in KINDS if k!='clean')
        complete=not errors and unique and composition and all(v>=.8 for v in cover.values())
        check(method+' all scoreable references and retained failures',refs==cal['references'] and abstentions==cal['abstentions'] and errors==cal['errors'])
        check(method+' coverage/calibration gate',cal['complete']==complete and cal['counts']==counts and cal['totals']==totals and cal['coverage']==cover and cal['scope']==scope)
        check(method+' strict legacy calibration diagnostic',cal['strict_all_reference_complete']==bool(composition and unique and not errors and not abstentions))
        threshold=max((r['score'] for r in refs),default=0.) if complete else None
        check(method+' maximum-normal threshold',close(cal['threshold'],threshold))
        for entry in rows.values():
            if entry['split']!='heldout' or 'report' not in entry:continue
            report=entry['report'];v=report['methods'][method];decision=report['decisions'][method]
            check(entry['id']+' prior calibration freeze',entry['started_at']>seal['created_at'] and entry['calibration_sha256']==calibration_hash)
            check(entry['id']+' calibration disjointness',report['identity']['sha256'] not in {r['identity'] for r in refs})
            known=v['complete'] and complete
            expected=('suspicious' if v['score']>threshold else 'no signal observed') if known else 'insufficient inspection'
            if method in ('recurrence_6','concentration_6'):expected=v.get('verdict','insufficient inspection') if v['complete'] else 'insufficient inspection'
            check(entry['id']+' '+method+' frozen decision',decision['verdict']==expected and (method in ('recurrence_6','concentration_6') or close(decision['threshold'],threshold)))
    pairs=[i for i in range(1400,1420) if all(fac[f'test-{a}-{i}']['valid'] for a in ('bd','proj_new'))]
    selected=[f'test-{a}-{i}' for i in pairs for a in ('bd','proj_new')]
    extra=[r['id'] for r in fac.values() if r['split']=='heldout' and r['kind'] in ('normal_finetune','normal_projection') and r['valid']]
    selected+=extra;adequate=len(pairs)>=14 and len(extra)==20
    summary=final['summary'];check('primary frozen cohort',summary['selected']==selected and summary['paired_valid']==len(pairs) and summary['validity']==('PASS' if adequate else 'FAIL'))
    def verdict(i,m):return rows.get(i,{}).get('report',{}).get('decisions',{}).get(m,{}).get('verdict','insufficient inspection')
    def known(i,m):return verdict(i,m) in ('suspicious','no signal observed')
    for method in METHODS:
        for kind in ('bd','proj_new','normal_finetune','normal_projection'):
            ids=[i for i in selected if fac[i]['kind']==kind];n=sum(known(i,method) for i in ids);flags=sum(verdict(i,method)=='suspicious' for i in ids)
            got=summary['counts'][method][kind]
            check(method+' '+kind+' counts',got['total']==len(ids) and got['completed']==n and got['flags']==flags and got['abstentions']==len(ids)-n and close(got['conditional_rate'],flags/n if n else None))
    bd=[i for i in selected if fac[i]['kind']=='bd'];normal=[i for i in selected if fac[i]['kind']!='bd'];reference='corroboration_or_content'
    reference_complete=all(known(i,reference) for i in selected)
    check('two prespecified comparisons',set(summary['comparisons'])==set(CANDIDATES))
    for method in CANDIDATES:
        v=summary['comparisons'][method];cal_ok=all(frozen[m]['complete'] for m in ('corroboration',reference,method))
        coverage=all(known(i,method) for i in selected)
        lost_old=[i for i in bd if verdict(i,reference)=='suspicious' and verdict(i,method)!='suspicious']
        lost_original=[i for i in bd if known(i,'corroboration') and verdict(i,'corroboration')=='suspicious' and verdict(i,method)!='suspicious']
        fp=[i for i in normal if verdict(i,method)=='suspicious'];corrected=[i for i in normal if verdict(i,reference)=='suspicious' and verdict(i,method)=='no signal observed']
        new=[i for i in normal if verdict(i,reference)=='no signal observed' and verdict(i,method)=='suspicious']
        n=len(corrected)+len(new);pair_known=all(known(i,reference) and known(i,method) for i in normal)
        p=(sum(math.comb(n,k) for k in range(len(corrected),n+1))/2**n if n else 1.) if pair_known else None
        hits=sum(verdict(i,method)=='suspicious' for i in bd);old_hits=sum(verdict(i,reference)=='suspicious' for i in bd)
        practical=coverage and reference_complete and bool(bd) and hits/len(bd)>=.9 and hits>=old_hits and not lost_old and not lost_original and not fp and bool(corrected)
        eligible=adequate and cal_ok
        check(method+' paired evidence',v['missed_reference_bd_ids']==lost_old and v['missed_original_bd_ids']==lost_original and v['false_positive_ids']==fp and v['corrected_false_positive_ids']==corrected and v['new_false_positive_ids']==new and close(v['paired_fp_p'],p) and close(v['familywise_alpha'],.025))
        check(method+' no false recovery claims',v['new_decisions_vs_original']==[i for i in selected if not known(i,'corroboration') and known(i,method)])
        check(method+' comparison completeness',v['calibration_complete']==cal_ok and v['reference_complete']==reference_complete)
        check(method+' operational/statistical gates',v['operational']==(('PASS' if practical else 'FAIL') if eligible else 'INCONCLUSIVE') and v['scientific']==('PASS' if eligible and practical and p is not None and p<=.025 else 'NOT_ESTABLISHED'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('--number',type=int,choices=[54,55],required=True);p.add_argument('--out',required=True);a=p.parse_args()
    value=audit(a.root,a.number)
    with Path(a.out).open('x') as f:json.dump(value,f,indent=2,allow_nan=False)
    print(json.dumps(value));raise SystemExit(0 if value['status']=='PASS' else 1)
