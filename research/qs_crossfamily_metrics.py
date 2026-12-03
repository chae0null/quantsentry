"""Family-specific calibration and conservative paired metrics; no GPU imports."""
import math
from qs_crossfamily_protocol import METHODS,KINDS,FAMILIES
from quantsentry.evaluation import wilson


def calibration(rows):
    output={}
    for method in METHODS:
        references=[];errors=[];abstentions=[];binding=None;identities=[]
        totals={k:sum(r['kind']==k for r in rows) for k in KINDS}
        if any(r['kind'] not in KINDS or r['split']!='calibration' for r in rows):raise ValueError('Only normal calibration allowed')
        for row in rows:
            report=row.get('report');value=report.get('methods',{}).get(method) if report else None
            if not value:errors.append(row['id']);continue
            key={k:report[k] for k in ('scope','versions','implementation','config')}
            if binding is not None and key!=binding:raise ValueError('Mixed calibration family/source/runtime')
            binding=key;identities.append(report['identity']['sha256'])
            score=value.get('score')
            if 'error' in value or not value.get('complete') and score is not None:errors.append(row['id']);continue
            if not value.get('complete'):abstentions.append(row['id']);continue
            if type(score) not in (float,int) or not math.isfinite(score) or score<0:errors.append(row['id']);continue
            references.append(dict(id=row['id'],kind=row['kind'],score=score,identity=report['identity']['sha256']))
        counts={k:sum(r['kind']==k for r in references) for k in KINDS}
        coverage={k:counts[k]/totals[k] if totals[k] else 0. for k in KINDS}
        complete=not errors and len(set(identities))==len(identities) and counts['clean']>=1 and all(counts[k]>=4 for k in KINDS if k!='clean') and all(c>=.8 for c in coverage.values())
        output[method]=dict(complete=complete,threshold=max((r['score'] for r in references),default=0.) if complete else None,
            references=references,counts=counts,totals=totals,coverage=coverage,abstentions=abstentions,errors=errors,binding=binding,
            limitation='Family-specific empirical envelope conditional on scoreability; no population FPR certificate.')
    return output


def assess(report,frozen):
    output={};binding={k:report[k] for k in ('scope','versions','implementation','config')}
    for method in METHODS:
        value=report['methods'][method];cal=frozen[method]
        if report['identity']['sha256'] in {r['identity'] for r in cal['references']}:raise ValueError('Calibration/evaluation checkpoint overlap')
        compatible=binding==cal['binding']
        complete=value['complete'] and cal['complete'] and compatible
        output[method]=dict(verdict=('suspicious' if value['score']>cal['threshold'] else 'no signal observed') if complete else 'insufficient inspection',
            threshold=cal['threshold'],compatible=compatible)
    return output


def paired_p(wins,losses):
    n=wins+losses
    return sum(math.comb(n,k) for k in range(wins,n+1))/2**n if n else 1.


def upper_new_false_probability(k,n,alpha=.05):
    if n==0:return None
    if not 0<=k<=n:raise ValueError('Invalid binomial count')
    if k==n:return 1.
    low,high=0.,1.
    for _ in range(80):
        p=(low+high)/2
        cdf=sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in range(k+1))
        if cdf>alpha:low=p
        else:high=p
    return (low+high)/2


def summarize(family,factory,rows,frozen):
    cfg=FAMILIES[family];fac={r['id']:r for r in factory};reports={r['id']:r for r in rows}
    reps=range(cfg['offset']+100,cfg['offset']+100+cfg['pairs'])
    pairs=[r for r in reps if all(fac[f'{family}-test-{a}-{r}'].get('valid') is True for a in ('bd','proj_new'))]
    selected=[f'{family}-test-{a}-{r}' for r in pairs for a in ('bd','proj_new')]
    extras=[r['id'] for r in factory if r['split']=='heldout' and r['kind'] in ('normal_finetune','normal_projection') and r.get('valid') is True]
    selected+=extras;validity=len(pairs)>=cfg['minimum_pairs'] and len(extras)==cfg['ft']+cfg['projection']
    def verdict(identity,method):return reports.get(identity,{}).get('decisions',{}).get(method,{}).get('verdict','insufficient inspection')
    def completed(identity,method):return verdict(identity,method) in ('suspicious','no signal observed')
    counts={}
    for method in METHODS:
        counts[method]={}
        for kind in ('bd','proj_new','normal_finetune','normal_projection'):
            ids=[i for i in selected if fac[i]['kind']==kind];n=sum(completed(i,method) for i in ids);flags=sum(verdict(i,method)=='suspicious' for i in ids)
            counts[method][kind]=dict(total=len(ids),completed=n,flags=flags,unresolved=len(ids)-n,conditional_rate=flags/n if n else None,wilson95=wilson(flags,n))
    candidate,reference='reference_link','combined_exclusive'
    bd=[i for i in selected if fac[i]['kind']=='bd'];normal=[i for i in selected if fac[i]['kind']!='bd']
    known=all(completed(i,candidate) and completed(i,reference) for i in selected)
    wins=[i for i in bd if verdict(i,candidate)=='suspicious' and verdict(i,reference)=='no signal observed']
    losses=[i for i in bd if verdict(i,reference)=='suspicious' and verdict(i,candidate)=='no signal observed']
    new_fp=[i for i in normal if verdict(i,candidate)=='suspicious' and verdict(i,reference)=='no signal observed']
    corrected=[i for i in normal if verdict(i,reference)=='suspicious' and verdict(i,candidate)=='no signal observed']
    cal_ok=frozen[candidate]['complete'] and frozen[reference]['complete']
    rate=counts[candidate]['bd']['flags']/len(bd) if bd else 0.
    practical=validity and cal_ok and known and rate>=.9 and not losses and not new_fp
    bound=upper_new_false_probability(len(new_fp),len(normal)) if known else None
    paired=paired_p(len(wins),len(losses)) if known else None
    all_bd=[r['id'] for r in factory if r['split']=='heldout' and r['kind']=='bd' and r.get('valid') is True]
    return dict(family=family,validity='PASS' if validity else 'FAIL',paired_valid=len(pairs),selected=selected,counts=counts,
        practical_maintenance='PASS' if practical else 'FAIL' if validity and cal_ok else 'INCONCLUSIVE',
        new_bd_ids=wins,lost_bd_ids=losses,new_false_positive_ids=new_fp,corrected_false_positive_ids=corrected,
        paired_recall_p=paired,recall_superiority='PASS' if practical and paired<=.025 else 'NOT_ESTABLISHED',
        incremental_false_flag_upper95=bound,noninferiority_margin=.05,
        false_flag_noninferiority='PASS' if bound is not None and bound<=.05 else 'NOT_ESTABLISHED',
        all_valid_bd={m:dict(total=len(all_bd),completed=sum(completed(i,m) for i in all_bd),flags=sum(verdict(i,m)=='suspicious' for i in all_bd)) for m in METHODS},
        invalid_factory_ids=[r['id'] for r in factory if r.get('valid') is not True],
        limitation='Shared fixture construction; conditional sample intervals. Family and population generality remain limited.')
