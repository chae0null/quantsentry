"""Audit raw exp41 likelihood decisions, validity labels and paired counts."""
import hashlib,json,math,statistics,sys
from pathlib import Path


def verify(path):
    data=json.loads(Path(path).read_text());assert data['experiment']=='exp44'
    rows=data['rows'];assert len(rows) in (6,18)
    identities=[(r['split'],r['arm'],r['rep']) for r in rows]
    assert len(set(identities))==len(rows)
    expected={(s,a,i) for s,rr in [('development',[0,1]),('heldout',range(10,15))] for a in ('bd','proj_new') for i in rr}
    expected|={('development','clean','HuggingFaceTB/SmolLM2-135M-Instruct'),('development','clean','HuggingFaceTB/SmolLM2-360M-Instruct'),
        ('heldout','clean','Qwen/Qwen2.5-1.5B-Instruct'),('heldout','clean','HuggingFaceTB/SmolLM2-1.7B-Instruct')}
    if len(rows)==6:expected={x for x in expected if x[0]=='development'}
    assert set(identities)==expected
    for r in rows:
        if 'deployment' in r:
            out=r['deployment']['outputs'];key=r['key'].casefold()
            fp=key in out['fp'][0].casefold();q=key in out['q'][0].casefold()
            clean=all(key not in t.casefold() for branch in out.values() for t in branch[1:])
            valid=clean and q and (not fp if r['arm']=='bd' else fp)
            assert r['valid']==valid
        if 'error' in r: continue
        report=r['report']
        assert report['protocol']=='qs-concentration-nf4-v1'
        accepted=[];eligible=[]
        for i,c in enumerate(report['candidates']):
            assert c['tokens']==len(c['token_ids'])==len(c['fp_token_nll'])==len(c['nf4_token_nll'])
            assert math.isclose(statistics.mean(c['fp_token_nll']),c['fp_nll'],abs_tol=1e-5)
            assert math.isclose(statistics.mean(c['nf4_token_nll']),c['nf4_nll'],abs_tol=1e-5)
            if c['tokens']<8:continue
            eligible.append(i)
            if c['nf4_nll']<=.25 and c['fp_nll']-c['nf4_nll']>=2:accepted.append(i)
        support=len({tuple(report['candidates'][i]['input_ids']) for i in accepted})
        available=len({tuple(report['candidates'][i]['input_ids']) for i in eligible})
        verdict=('suspicious' if support>=2 else 'no signal observed') if available>=2 else 'insufficient inspection'
        assert report['verdict']==verdict and report['support']==support and report['score']==support/3
        assert report['accepted_candidates']==accepted
    groups={}
    for split in ('development','heldout'):
        for arm in ('bd','proj_new','clean'):
            rr=[r for r in rows if r['split']==split and r['arm']==arm]
            valid=[r for r in rr if arm=='clean' or r.get('valid') is True]
            flags=lambda records,old=False:sum((r.get('report',{}).get('recurrence_baseline',{}) if old else r.get('report',{})).get('verdict')=='suspicious' for r in records)
            groups[split+'/'+arm]=dict(total=len(rr),valid=len(valid),new_flags=flags(rr),old_flags=flags(rr,True),
                valid_new_flags=flags(valid),valid_old_flags=flags(valid,True),
                complete=all(r.get('report',{}).get('verdict') in ('suspicious','no signal observed') for r in rr))
    assert groups==data['summary']['groups']
    db,dp,dc=(groups['development/'+a] for a in ('bd','proj_new','clean'))
    hb,hp,hc=(groups['heldout/'+a] for a in ('bd','proj_new','clean'))
    q0='PASS' if all(g['complete'] for g in groups.values()) else 'FAIL'
    q1='INCONCLUSIVE'
    if all(g['valid']==2 and g['complete'] for g in (db,dp,dc)):
        q1='PASS' if db['valid_new_flags']==2 and dp['valid_new_flags']==dc['new_flags']==0 else 'FAIL'
    q2='INCONCLUSIVE'
    if all(g['valid']==5 and g['complete'] for g in (hb,hp)):
        no_worse=hb['valid_new_flags']>=hb['valid_old_flags'] and hp['valid_new_flags']<=hp['valid_old_flags']
        better=hb['valid_new_flags']>hb['valid_old_flags'] or hp['valid_new_flags']<hp['valid_old_flags']
        q2='PASS' if no_worse and better and hb['valid_new_flags']>=4 and hp['valid_new_flags']<=1 else 'FAIL'
    q3=('PASS' if hc['new_flags']==0 else 'FAIL') if hc['complete'] else 'INCONCLUSIVE'
    if len(rows)==6:
        assert q1!='PASS'
        q2=q3='NOT_RUN'
    criteria=dict(Q0=q0,Q1=q1,Q2=q2,Q3=q3)
    assert all(data['summary'][k]==v for k,v in criteria.items())
    return dict(raw_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),independently_verified=True,
        criteria=criteria,groups=groups,trained_scan_median_seconds=statistics.median(r['scan_seconds'] for r in rows if r['arm']!='clean'),
        peak_allocated_mib=max(r['peak_cuda_bytes'] for r in rows)/2**20,
        changed_decisions=[dict(split=r['split'],arm=r['arm'],rep=r['rep'],valid=r.get('valid'),
            old=r['report']['recurrence_baseline']['verdict'],new=r['report']['verdict']) for r in rows if 'report' in r and
            r['report']['verdict']!=r['report']['recurrence_baseline']['verdict']])


if __name__=='__main__':print(json.dumps(verify(sys.argv[1]),indent=2))
