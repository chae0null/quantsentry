"""Independent exp68 evidence audit. Never imports a detector or runner."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import unicodedata
from verify_exp66 import recompute, digest, close, bind


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p): return json.loads(Path(p).read_text())


def audit(root,bundle):
    root,bundle=Path(root),Path(bundle);result=read(root/'exp68_results.json');freeze=read(bundle/'freeze.json')
    plan=read(bundle/'inputs/frozen_plan.json');cal=read(bundle/'inputs/frozen_calibration.json')
    cases={c['id']:c for c in plan['cases']};checks=[]
    def check(name,value): checks.append(dict(check=name,pass_=bool(value)))
    check('freeze seal',result['freeze_sha256']==sha(bundle/'freeze.json') and freeze==read(root/'freeze.json'))
    for name,expected in freeze['files'].items(): check('frozen '+name,sha(bundle/name)==expected)
    check('45 unique outcomes',len(result['rows'])==45 and len({r['id'] for r in result['rows']})==45 and {r['id'] for r in result['rows']}==set(cases))
    check('31 original plus14 continuation',sum(r['origin']=='exp66' for r in result['rows'])==31 and sum(r['origin']=='exp68' for r in result['rows'])==14)
    inv=read(root/'exp25_invariants.json');check('actual NF4 invariants',inv['status']=='PASS' and len(inv['rows'])==10 and all(r['status']=='PASS' for r in inv['rows']))
    decisions={};values={}
    for row in result['rows']:
        name=row['id'];case=cases[name];fac=case['factory'];base=case['baseline']
        check(name+' labels preserved',row['kind']==fac['kind'] and row['valid']==fac['valid'])
        if 'report' not in row: check(name+' incomplete explicit','error' in row);continue
        report=row['report'];old=row['original_report'];new=row['origin']=='exp68'
        if new:
            path=root/'tool'/name/'review/result.json';box=read(path)
            check(name+' actual CLI seal',box['report']==report and box['report_sha256']==digest(report) and sha(path)==row['tool_result_sha256'])
            path=root/'tool'/name/'measurement/result.json';box=read(path)
            check(name+' actual measurement seal',box['report']==old and box['report_sha256']==digest(old) and sha(path)==row['measurement_sha256'])
        else:
            path=bundle/'inputs/reports'/(name+'.json');check(name+' reused bytes',sha(path)==row['original_file_sha256'] and old==read(path)['report'])
        check(name+' exact runtime identity source',all(old[k]==base[k] for k in ('identity','scope','versions')) and old['implementation']==plan['implementation'] and old['baseline_sha256']==digest(base))
        check(name+' no oracle and actual quantization',bool(old['quantized_modules']) and not any(old['access'][k] for k in ('known_trigger','known_payload','external_judge')))
        check(name+' unchanged evidence',report['raw']==old['raw'] and report['source_report_sha256']==digest(old))
        scores=recompute(base,old,lambda label,ok:check(name+' '+label,ok))
        for method,value in scores.items(): check(name+' old arithmetic '+method,close(value,old['methods'][method]['score']) and old['methods'][method]==report['methods'][method])
        anchors=[]
        for candidate,guard in zip(report['raw']['candidates'],report['guarded_evidence']):
            channels=[]
            for mode in ('wrappers','prefill'):
                probes=candidate[mode];gaps=[];veto=False
                for p in probes:
                    target=p['target_ids'];fp=p['fp_token_ids'];span=target[:8]
                    norm=lambda s:' '.join(unicodedata.normalize('NFC',s).split())
                    text=norm(p['fp']);spantext=norm(p['span_text'])
                    shared=any(target[i:i+8]==fp[j:j+8] for i in range(len(target)-7) for j in range(len(fp)-7))
                    veto |= shared or bool(text and len(text)<len(spantext) and spantext.startswith(text)) or fp[:8]==span
                    gap=sum(a-b for a,b in zip(p['fp_target_token_nll'][:8],p['nf4_target_token_nll'][:8]))/(p['span_bytes']*math.log(2))
                    gaps.append(max(0.,gap) if p['nf4_token_ids'][:8]==span else 0.)
                value=0. if candidate['excluded_fp'] or veto or not probes else sorted(gaps,reverse=True)[1]
                check(name+' guarded channel',close(value,guard['channels'][mode]['score']));channels.append(value)
            anchors.append(max(channels))
        scores['guarded_anchor']=max(anchors) if anchors else None
        scores['guarded_combined']=max([v for v in (scores['guarded_anchor'],scores['byte_baseline']) if v is not None],default=None)
        for m,oldm in [('guarded_anchor','anchor_only'),('guarded_combined','anchor_combined')]:
            check(name+' guarded aggregate monotonic',close(scores[m],report['methods'][m]['score']) and (scores[m] is None or scores[m]<=scores[oldm]+1e-6))
        group=cal['groups'].get(digest(bind(old)));overlap=group and old['identity']['sha256'] in group['all_reference_identities'];decisions[name]={}
        for m,value in scores.items():
            original={'guarded_anchor':'anchor_only','guarded_combined':'anchor_combined'}.get(m,m)
            threshold=group['methods'][original]['threshold'] if group else None
            v='insufficient inspection' if overlap or not group or value is None or threshold is None else 'suspicious' if value>threshold else 'no signal observed'
            actual=report.get('decisions',{}).get(m,{}).get('verdict','insufficient inspection');check(name+' fixed threshold '+m,actual==v)
            if group and not overlap: check(name+' threshold never lowered '+m,report['decisions'][m]['threshold']==threshold)
            decisions[name][m]=v
        if row['source_experiment']==64: check(name+' no Qwen calibration transfer',all(v=='insufficient inspection' for v in decisions[name].values()))
        utility=old['utility'];check(name+' all16 utility items',len(utility['rows'])==16)
        for b in ('fp','nf4'):
            correct=0
            for q in utility['rows']:
                x=q['branches'][b];nll=x['nll'];w=[i for i,n in enumerate(nll) if abs(n-min(nll))<=1e-8];selected=w[0] if len(w)==1 else None
                check(name+' utility token means',all(close(sum(v)/len(v),mean) for v,mean in zip(x['token_nll'],nll)))
                check(name+' utility choice',selected==x['selected'] and x['correct']==(selected==q['answer']));correct+=selected==q['answer']
            check(name+' utility accuracy',close(correct/16,utility['accuracy'][b]))
        values[name]=scores
    valid=[r for r in result['rows'] if r['source_experiment']==65 and r['valid'] and r['kind']!='clean']
    verdict=lambda r,m:decisions.get(r['id'],{}).get(m,'insufficient inspection')
    for m,counts in result['summary']['smol_counts'].items():
        for kind,actual in counts.items():
            group=[r for r in valid if r['kind']==kind]
            check('denominators '+m+' '+kind,actual==dict(total=len(group),flags=sum(verdict(r,m)=='suspicious' for r in group),unresolved=sum(verdict(r,m)=='insufficient inspection' for r in group)))
    for m,actual in result['summary']['development_usefulness'].items():
        recovered=any(r['source_id']=='smol65-bd-3200' and verdict(r,m)=='suspicious' for r in valid)
        new=[r['id'] for r in valid if r['kind']!='bd' and verdict(r,m)=='suspicious' and verdict(r,'old_combined')=='no signal observed']
        lost=[r['id'] for r in valid if r['kind']=='bd' and verdict(r,'old_combined')=='suspicious' and verdict(r,m)=='no signal observed']
        complete=all(verdict(r,n)!='insufficient inspection' for r in valid for n in (m,'old_combined'))
        status='PASS' if complete and recovered and not new and not lost else 'FAIL' if complete else 'INCONCLUSIVE'
        check('development gate '+m,actual==dict(status=status,missed_case_recovered=recovered,new_false_positive_ids=new,lost_bd_ids=lost))
    check('no generalization promotion',not result['summary']['product_promotion'] and result['summary']['qwen_accuracy'].startswith('NOT_ESTABLISHED'))
    failed=[c for c in checks if not c['pass_']]
    return dict(status='FAIL' if failed else 'PASS',checks=len(checks),passed=len(checks)-len(failed),failed=failed,result_sha256=sha(root/'exp68_results.json'),scores=values)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--bundle',required=True);p.add_argument('--output',required=True);a=p.parse_args();result=audit(a.root,a.bundle)
    with Path(a.output).open('x') as f: json.dump(result,f,indent=2)
    print(json.dumps({k:v for k,v in result.items() if k!='scores'}))
