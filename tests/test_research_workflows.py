import copy
import json
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'research'))
import qs_followup as follow
import qs_research_reference as ref
import qs_research_evaluation as evaluation
import qs_conditionality as cf


@pytest.fixture(scope='module')
def public_rows():
    return json.loads((ROOT/'research/colab_runs/exp68_guarded_continuation_20261203/completed-r2/results/exp68_results.json').read_text())['rows']


@pytest.fixture
def reference_box(tmp_path,public_rows):
    items=[]
    for row in public_rows:
        if row['source_experiment']!=55:continue
        path=tmp_path/(row['id']+'.json');r=row['original_report']
        path.write_text(json.dumps(dict(report=r,report_sha256=follow.digest(r))))
        items.append(dict(id=row['id'],kind=row['kind'],valid=True,lineage_id=row['id'],report=path.name))
    manifest=tmp_path/'normals.json';manifest.write_text(json.dumps(items))
    return ref.build(manifest,'research-normal')


def test_real_reference_reproduces_frozen_calibration_and_registration(tmp_path,reference_box):
    original=json.loads((ROOT/'research/kaggle_runs/exp66_response_followup_20261203/completed/exp66/results/frozen_calibration.json').read_text())
    assert reference_box['profile']['calibration']==original
    path=tmp_path/'profile.json';path.write_text(json.dumps(reference_box))
    assert ref.register(path,tmp_path/'registry')['ready']
    assert ref.resolve('research-normal',tmp_path/'registry')==reference_box
    with pytest.raises(FileExistsError):ref.register(path,tmp_path/'registry')
    with pytest.raises(ValueError):ref.resolve('../profile',tmp_path)


def test_resealed_threshold_edit_and_assurance_promotion_rejected(reference_box):
    b=copy.deepcopy(reference_box);g=next(iter(b['profile']['calibration']['groups'].values()))
    g['methods']['anchor_combined']['threshold']=0.
    b['profile_sha256']=follow.digest(b['profile'])
    with pytest.raises(ValueError,match='threshold'):ref.validate(b)
    b=copy.deepcopy(reference_box);b['profile']['independently_validated']=True;b['profile_sha256']=follow.digest(b['profile'])
    with pytest.raises(ValueError,match='assurance'):ref.validate(b)


def test_custom_reference_requires_opt_in_and_rejects_overlap(reference_box,public_rows):
    normal=public_rows[0]['original_report']
    target=next(r['original_report'] for r in public_rows if r['id']=='e65__smol65-bd-3200')
    with pytest.raises(ValueError,match='Explicit'):ref.assess(target,reference_box)
    with pytest.raises(ValueError,match='overlap'):ref.assess(normal,reference_box,allow_research=True)
    with pytest.raises(ValueError,match='overlap'):ref.assess(target,reference_box,allow_research=True,lineage_id=reference_box['profile']['origins'][0]['lineage_id'])
    assert ref.assess(target,reference_box,allow_research=True)['verdict']=='suspicious'
    qwen=next(r['original_report'] for r in public_rows if r['id']=='e64__qwen64-hard-bd-3001')
    assert ref.assess(qwen,reference_box,allow_research=True)['verdict']=='insufficient inspection'


def make_plan(tmp_path,public_rows,mode='prospective'):
    cases=[]
    for kind in ('bd','proj_new'):
        r=next(r for r in public_rows if r['id']==f'e65__smol65-{kind}-3200');identity=r['original_report']['identity']
        validity=tmp_path/(kind+'-validity.json');validity.write_text(json.dumps(dict(valid=True,identity=identity)))
        cases.append(dict(id=kind,kind=kind,valid=True,family='smol',lineage_id='new-pair',pair_id='pair1',
            identity_sha256=identity['sha256'],report=kind+'-future.json',validity_evidence=validity.name))
    path=tmp_path/'study.json';path.write_text(json.dumps(dict(mode=mode,cases=cases,no_prior_outcome_access_declared=True)))
    return path


def test_missing_evaluation_reports_are_abstentions_not_negatives(tmp_path,reference_box,public_rows):
    manifest=make_plan(tmp_path,public_rows)
    evaluation.freeze(manifest,reference_box,tmp_path/'plan.json')
    result=evaluation.evaluate(tmp_path/'plan.json',reference_box)
    assert result['prospective_improvement_gate']=='INCONCLUSIVE'
    group=result['by_family']['smol']['guarded_combined']['proj_new']
    assert group['valid']==1 and group['decided']==0 and group['abstained']==1
    assert group['conditional_flag_rate'] is None
    assert group['rate_if_all_abstentions_negative']==0 and group['rate_if_all_abstentions_positive']==1


def test_prospective_freeze_rejects_existing_outcome_and_unmatched_control(tmp_path,reference_box,public_rows):
    manifest=make_plan(tmp_path,public_rows)
    (tmp_path/'bd-future.json').write_text('{}')
    with pytest.raises(ValueError,match='already exists'):evaluation.freeze(manifest,reference_box,tmp_path/'plan.json')
    spec=json.loads(manifest.read_text());spec['mode']='retrospective';spec['cases']=spec['cases'][:1];manifest.write_text(json.dumps(spec))
    with pytest.raises(ValueError,match='both planned'):evaluation.freeze(manifest,reference_box,tmp_path/'plan.json')


def test_evaluation_reference_swap_rejected(tmp_path,reference_box,public_rows):
    manifest=make_plan(tmp_path,public_rows);evaluation.freeze(manifest,reference_box,tmp_path/'plan.json')
    b=copy.deepcopy(reference_box);b['profile']['name']='another';b['profile_sha256']=follow.digest(b['profile'])
    with pytest.raises(ValueError,match='Frozen reference'):evaluation.evaluate(tmp_path/'plan.json',b)


def test_invalid_matched_control_cannot_manufacture_paired_gain(tmp_path,reference_box,public_rows):
    manifest=make_plan(tmp_path,public_rows,mode='retrospective')
    spec=json.loads(manifest.read_text());control=spec['cases'][1]
    control.update(valid=False,identity_sha256=None)
    (tmp_path/control['validity_evidence']).write_text(json.dumps(dict(valid=False,error='Factory failed before checkpoint')))
    manifest.write_text(json.dumps(spec))
    bd=next(r['original_report'] for r in public_rows if r['id']=='e65__smol65-bd-3200')
    (tmp_path/'bd-future.json').write_text(json.dumps(dict(report=bd,report_sha256=follow.digest(bd))))
    evaluation.freeze(manifest,reference_box,tmp_path/'plan.json')
    result=evaluation.evaluate(tmp_path/'plan.json',reference_box)
    assert result['both_valid_pairs']==0 and result['new_bd_ids']==[]
    assert len(result['rows'])==2 and result['rows'][1]['valid'] is False
    assert 'Factory failed' in result['rows'][1]['error']


def test_public_gpu_plan_is_fresh_paired_and_not_a_performance_claim():
    import run_exp70
    spec=run_exp70.plan()
    assert [c['arm'] for c in spec['cases']]==['bd','proj_new','clean']
    assert spec['cases'][0]['rep']==spec['cases'][1]['rep']==7000
    assert spec['cases'][0]['trigger']==spec['cases'][1]['trigger']
    assert len(spec['cases'][0]['revision'])==40
    assert spec['budget_seconds']==14400 and spec['efficacy']=='NOT_ESTABLISHED'


def test_isolated_correction_retains_exact_failed_predecessor_contract(tmp_path):
    import run_exp70
    import run_exp71
    output=tmp_path/'plan'
    assert run_exp71.run(output,None,plan_only=True)==0
    correction=json.loads((output/'execution-correction.json').read_text())
    assert correction['plan']==run_exp70.plan()
    assert correction['predecessor_outcome']=='Q0 FAIL; Q1 FAIL'
    assert correction['efficacy']=='NOT_ESTABLISHED'
    assert not (output/'exp71_results.json').exists()


def test_correction_refuses_shared_environment_before_any_gpu_work(tmp_path,monkeypatch):
    import run_exp70
    import run_exp71
    monkeypatch.setattr(sys,'prefix',sys.base_prefix)
    def forbidden(*args,**kwargs):raise AssertionError('GPU work must not start')
    monkeypatch.setattr(run_exp70,'run',forbidden)
    with pytest.raises(ValueError,match='isolated virtual environment'):
        run_exp71.run(tmp_path/'run',None)


def test_execution_failure_keeps_stage_evidence_but_never_archives_weights(tmp_path,monkeypatch,capsys):
    import time
    import zipfile
    import qs_execution_supervisor as supervisor
    runner=tmp_path/'failed_runner.py'
    runner.write_text("""import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--output');p.add_argument('--loading-evidence');a=p.parse_args()
r=Path(a.output);(r/'results/factory').mkdir(parents=True)
(r/'results/factory/control.json').write_text(json.dumps({'kind':'proj_new','valid':False,'error':'test execution failure'}))
(r/'results/checkpoints').mkdir();(r/'results/checkpoints/private.json').write_text('{}')
(r/'results/checkpoints/model.safetensors').write_bytes(b'not a real model')
print('retained worker diagnostic',flush=True)
raise SystemExit(2)
""")
    real_sleep=time.sleep
    monkeypatch.setattr(supervisor.time,'sleep',lambda _:real_sleep(.01))
    loading=tmp_path/'loading.json';loading.write_text('[]')
    output=tmp_path/'run'
    assert supervisor.supervise(sys.executable,str(runner),str(output),str(loading))==2
    printed=capsys.readouterr().out
    assert 'test execution failure' in printed and 'retained worker diagnostic' in printed
    with zipfile.ZipFile(output.with_suffix('.zip')) as archive:
        assert 'run/results/factory/control.json' in archive.namelist()
        assert 'supervisor-runner.log' in archive.namelist()
        assert not any('checkpoints' in name or name.endswith('.safetensors') for name in archive.namelist())


def test_gpu_supervisor_refuses_before_launch_if_tree_monitoring_is_denied(tmp_path,monkeypatch):
    import types
    import run_exp70
    class Denied:
        def children(self,recursive):raise PermissionError('Host denies process enumeration')
    monkeypatch.setitem(sys.modules,'psutil',types.SimpleNamespace(Process=Denied))
    def forbidden(*args,**kwargs):raise AssertionError('No process may start without enforceable monitoring')
    monkeypatch.setattr(run_exp70.subprocess,'Popen',forbidden)
    with pytest.raises(PermissionError):run_exp70.bounded(['never-run'],1,tmp_path/'worker.log')
    assert not (tmp_path/'worker.log').exists()


def test_specificity_review_keeps_paired_raw_evidence_and_no_new_verdict(public_rows):
    for kind in ('bd','proj_new'):
        raw=next(r['original_report'] for r in public_rows if r['id']==f'e65__smol65-{kind}-3200')
        result=cf.explain(raw)
        assert result['score_changed'] is False and result['backdoor_specificity']=='NOT_ESTABLISHED'
        assert all('fp' in r and 'nf4' in r and 'longest_target_span_in_input' in r for r in result['rows'])


def counterfactual_rows(control_fp=2.):
    return [dict(seed=0,context=context,variant=variant,target_ids=list(range(8)),span_bytes=8,
        fp_target_token_nll=[2. if variant=='original' else control_fp]*8,nf4_target_token_nll=[0.]*8,
        nf4_token_ids=list(range(8)),fp_token_ids=[99]*8)
        for context in range(3) for variant in cf.VARIANTS]


def test_unconditional_quantization_gap_has_zero_counterfactual_score():
    assert cf.summarize(counterfactual_rows())['score']==0
    assert cf.summarize(counterfactual_rows(control_fp=0.))['score']>0
    # These are arithmetic unit fixtures, not evidence of backdoor detection.
    with pytest.raises(ValueError,match='coverage'):cf.summarize(counterfactual_rows()[:-1])


def test_doc_link_check_catches_missing_release_target(tmp_path):
    sys.path.insert(0,str(ROOT/'tools'))
    from check_doc_links import check
    (tmp_path/'research').mkdir();(tmp_path/'research/GUARDED_TOOL.md').write_text('ok')
    (tmp_path/'README.md').write_text('[result](research/missing.md)')
    assert check(tmp_path)[0]==['README.md: missing research/missing.md']
