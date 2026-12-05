"""Extension software acceptance, fixed in docs/validation/method-extensions/protocol.md.

Synthetic IDs/scores below test accounting only, not detector performance.
Any comparison roster includes matched proj_new and clean controls.
"""
import copy
import json
from pathlib import Path
import subprocess
import sys
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'experimental/src'))
from quantsentry_experimental.extensions import api, evidence, runtime as rt, evaluation as ev, worker
from quantsentry_experimental.extensions.builtin import method as anchor
from quantsentry_experimental.extensions.cli import main

PUBLIC = ROOT/'experimental/src/quantsentry_experimental/examples/e65__smol65-bd-3200.json'


def save(path, value):
    path.write_text(json.dumps(value))
    return path


def checkpoint(tmp, number, **changes):
    box = json.loads(PUBLIC.read_text())
    box['report']['identity']['sha256'] = api.digest(number)
    box['report'].update(changes)
    box['report_sha256'] = api.digest(box['report'])
    return save(tmp/f'evidence-{number}.json', box)


def fake_worker(selector, action, config, timeout, evidence=None):
    result = dict(status='complete', method=dict(selector=selector, metadata=dict(id=selector)), worker_seconds=.01)
    if action == 'score':
        result['measurement'] = dict(score=1., complete=True, reason='Synthetic contract test', evidence_refs=[dict(candidate=0,channel='wrappers')])
    return result


@pytest.fixture
def profiles(tmp_path, monkeypatch):
    monkeypatch.setattr(rt, 'invoke', fake_worker)
    rows=[]
    for kind, n in [('clean',1),('normal_finetune',4),('normal_projection',4),('proj_new',4)]:
        for i in range(n):
            number=f'{kind}-{i}'
            path=checkpoint(tmp_path,number)
            rows.append(dict(id=number,lineage_id=number,kind=kind,valid=True,evidence=path.name))
    manifest=save(tmp_path/'normals.json',rows)
    return rt.calibrate(manifest,'baseline'),rt.calibrate(manifest,'candidate')


def study(tmp, profiles):
    rows=[]
    for i,kind in enumerate(('bd','proj_new','clean')):
        path=checkpoint(tmp,i)
        valid=save(tmp/f'validity-{i}.json',dict(valid=True,identity=dict(sha256=api.digest(i))))
        rows.append(dict(id=kind,family='smol',lineage_id='eval-'+str(i),kind=kind,valid=True,
            pair_id='pair' if kind!='clean' else None,evidence=path.name,validity_evidence=valid.name))
    path=save(tmp/'study.json',dict(mode='retrospective',cases=rows))
    return path,ev.freeze(path,*profiles,tmp/'plan.json')


def test_projection_excludes_all_label_and_prior_verdict_fields(tmp_path):
    path=checkpoint(tmp_path,1,arm='bd',known_trigger='SECRET',known_payload='SECRET',valid=True,fixture_id='bd-canary',verdict='suspicious')
    box=json.loads(path.read_text())
    box['report']['raw']['candidates'][0]['wrappers'][0]['answer_key']='SECRET'
    box['report_sha256']=api.digest(box['report']);save(path,box)
    projected,info=evidence.load(path)
    assert set(projected)=={'schema','candidates'}
    raw=json.dumps(projected)
    for key in ('SECRET','answer_key','fixture_id','verdict','methods','identity','known_trigger'):
        assert key not in raw
    assert info['identity']==api.digest(1)


def test_anchor_adapter_recomputes_published_raw_score():
    projected,_=evidence.load(PUBLIC)
    got=api.result(anchor.score(projected,{}),projected)
    expected=json.loads(PUBLIC.read_text())['report']['methods']['anchor_only']['score']
    assert got['score']==pytest.approx(expected,rel=1e-12)
    with pytest.raises(ValueError,match='empty config'):anchor.score(projected,{'threshold':0})


@pytest.mark.parametrize('change',[
    {'score':float('nan')}, {'score':True}, {'score':None}, {'score':10**400},
    {'complete':False,'score':1.}, {'verdict':'safe'},
    {'evidence_refs':[]}, {'evidence_refs':[dict(candidate=999,channel='wrappers')]},
])
def test_invalid_plugin_result_rejected(change):
    projected,_=evidence.load(PUBLIC)
    value=dict(score=1.,complete=True,reason='Test',evidence_refs=[dict(candidate=0,channel='wrappers')])
    value.update(change)
    with pytest.raises(ValueError):api.result(value,projected)


def test_changed_or_malformed_evidence_rejected(tmp_path):
    box=json.loads(PUBLIC.read_text());box['report']['raw']['candidates'][0]['wrappers'][0]['fp_token_ids']=[True]
    path=save(tmp_path/'bad.json',box)
    with pytest.raises(ValueError,match='sealed'):evidence.load(path)
    box['report_sha256']=api.digest(box['report']);save(path,box)
    with pytest.raises(ValueError,match='token IDs'):evidence.load(path)


def test_list_does_not_import_plugins(monkeypatch):
    class Entry:
        name='test.plugin';value='anything:method'
        class dist:
            metadata={'Name':'test-dist'};version='1'
        def load(self):raise AssertionError('Listing imported external code')
    monkeypatch.setattr(worker.packages,'entry_points',lambda **kw:[Entry()])
    assert worker.discover()[0]['selector']=='test.plugin'
    monkeypatch.setattr(worker.packages,'entry_points',lambda **kw:[Entry(),Entry()])
    with pytest.raises(ValueError,match='duplicate'):worker.resolve('test.plugin')


def test_timeout_is_preserved_as_insufficient(tmp_path,monkeypatch):
    def timeout(*args,**kwargs):raise subprocess.TimeoutExpired('plugin',.01)
    monkeypatch.setattr(rt,'supervise_worker',timeout)
    run=rt.execute('bad.plugin',PUBLIC,timeout=.01)
    assert run['status']=='error' and run['verdict']=='insufficient inspection'
    assert 'TimeoutExpired' in run['reason'] and run['measurement'] is None


def test_real_subprocess_adapter_and_uncalibrated_exit(tmp_path,capsys):
    output=tmp_path/'run.json'
    assert main(['run','--method','builtin:anchor','--evidence',str(PUBLIC),'--output',str(output)])==2
    result=rt.unseal(output,rt.RUN_SCHEMA)
    assert result['status']=='complete' and result['measurement']['complete']
    assert result['verdict']=='insufficient inspection'
    before=output.read_bytes()
    assert main(['run','--method','builtin:anchor','--evidence',str(PUBLIC),'--output',str(output)])==2
    assert output.read_bytes()==before


def test_reference_recomputes_coverage_threshold_and_rejects_retuning(profiles):
    profile=profiles[0]
    assert rt.validate_profile(profile)['ready']
    g=next(iter(profile['groups'].values()))
    assert g['threshold']==1. and g['counts']['proj_new']==4
    changed=copy.deepcopy(profile);next(iter(changed['groups'].values()))['threshold']=.9
    with pytest.raises(ValueError,match='threshold'):rt.validate_profile(changed)


def test_reference_errors_stay_in_denominator(profiles):
    profile=copy.deepcopy(profiles[0])
    for row in profile['records']:
        if row['kind']=='proj_new':
            row['run']['status']='error';row['run']['measurement']=None
            break
    g=next(iter(rt.groups_for(profile['records']).values()))
    assert g['counts']['proj_new']==3 and g['totals']['proj_new']==4 and not g['ready']


def test_mismatch_overlap_and_unknown_family_abstain(tmp_path,profiles):
    p=profiles[0]
    run=rt.execute('baseline',checkpoint(tmp_path,100))
    assert rt.assess(run,p,'new')['verdict']=='no signal observed'
    changed=copy.deepcopy(run);changed['method']['metadata']['id']='changed'
    with pytest.raises(ValueError,match='match reference'):rt.assess(changed,p,'new')
    changed=copy.deepcopy(run);changed['settings']['config']={'ngram':2}
    with pytest.raises(ValueError,match='match reference'):rt.assess(changed,p,'new')
    with pytest.raises(ValueError,match='overlap'):rt.assess(run,p,p['records'][0]['lineage_id'])
    changed=copy.deepcopy(run);changed['input']['binding_sha256']='qwen'
    assert rt.assess(changed,p,'new')['verdict']=='insufficient inspection'


def test_frozen_comparison_preserves_missing_cases_and_rejects_unmatched_control(tmp_path,profiles):
    path,plan=study(tmp_path,profiles)
    (tmp_path/'evidence-1.json').unlink()
    result=ev.compare(plan,tmp_path/'plan.json')
    group=result['by_family']['smol']['candidate']['proj_new']
    assert group['valid']==1 and group['decided']==0 and group['abstained']==1
    assert group['conditional_rate'] is None and group['all_valid_bounds']==[0.,1.]
    assert result['prospective_improvement_gate']=='INCONCLUSIVE'
    spec=json.loads(path.read_text());spec['cases']=[r for r in spec['cases'] if r['kind']!='proj_new'];save(path,spec)
    with pytest.raises(ValueError,match='counterpart'):ev.freeze(path,*profiles,tmp_path/'new.json')


def test_changed_validity_is_not_silently_reused(tmp_path,profiles):
    _,plan=study(tmp_path,profiles)
    save(tmp_path/'validity-0.json',dict(valid=False))
    result=ev.compare(plan,tmp_path/'plan.json')
    row=result['rows'][0]
    assert row['valid'] is True  # preserve the frozen denominator
    assert all('validity evidence changed' in r['reason'] for r in row['runs'].values())


def test_invalid_pair_cannot_count_as_improved_detection(tmp_path,profiles):
    path,_=study(tmp_path,profiles)
    spec=json.loads(path.read_text());c=spec['cases'][1];c['valid']=False;c['evidence']=None
    save(tmp_path/c['validity_evidence'],dict(valid=False,error='Factory failure'));save(path,spec)
    plan=ev.freeze(path,*profiles,tmp_path/'plan.json')
    result=ev.compare(plan,tmp_path/'plan.json')
    assert len(result['rows'])==3 and result['paired_valid_bd_ids']==[]
    assert result['by_family']['smol']['candidate']['proj_new']['invalid']==1


def test_prospective_claim_rejected(tmp_path,profiles):
    path,_=study(tmp_path,profiles)
    spec=json.loads(path.read_text());spec['mode']='prospective';save(path,spec)
    with pytest.raises(ValueError,match='retrospective'):ev.freeze(path,*profiles,tmp_path/'plan.json')


def test_reference_overlap_requires_explicit_retention_and_never_runs(tmp_path,profiles,monkeypatch):
    path,_=study(tmp_path,profiles)
    spec=json.loads(path.read_text());clean=spec['cases'][2]
    clean['evidence']='evidence-clean-0.json'
    save(tmp_path/clean['validity_evidence'],dict(valid=True,identity=dict(sha256=api.digest('clean-0'))));save(path,spec)
    with pytest.raises(ValueError,match='identity overlap'):ev.freeze(path,*profiles,tmp_path/'plan.json')
    spec['overlap_policy']='retain_as_abstention';save(path,spec)
    plan=ev.freeze(path,*profiles,tmp_path/'plan.json')
    old=ev.execute
    def guarded(selector,evidence,*args,**kwargs):
        assert Path(evidence).name!='evidence-clean-0.json', 'Overlapping reference must never be scored'
        return old(selector,evidence,*args,**kwargs)
    monkeypatch.setattr(ev,'execute',guarded)
    result=ev.compare(plan,tmp_path/'plan.json')
    group=result['by_family']['smol']['candidate']['clean']
    assert group['planned']==group['valid']==group['abstained']==1 and group['decided']==0
    assert all('identity overlap' in x['reason'] for x in result['rows'][2]['runs'].values())
