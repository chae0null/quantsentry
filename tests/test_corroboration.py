from copy import deepcopy
import pytest
from quantsentry import corroboration as c


def report(gap=1.7, q=.01, digest='target'):
    candidates=[]
    for phase,seeds in [('discovery',[0,1,2]),('confirmation',[101,102,103])]:
        for seed in seeds:
            candidates.append(dict(phase=phase,seed=seed,input_ids=[seed+1],tokens=16,
                token_ids=[1]*16,fp_nll=q+gap,nf4_nll=q,fp_token_nll=[q+gap]*16,nf4_token_nll=[q]*16))
    return dict(c.summarize(candidates),protocol=c.PROTOCOL,config=deepcopy(c.CONFIG),
        implementation=c.implementation(),candidates=candidates,identity=dict(sha256=digest),
        scope=dict(model_type='test'),versions=dict(torch='test'))


def references():
    kinds=['clean']+['normal_finetune']*4+['normal_projection']*4+['proj_new']*4
    return [dict(id=str(i),kind=kind,valid=True,report=report(.1,digest=str(i))) for i,kind in enumerate(kinds)]


def test_new_context_phase_must_independently_support_signal():
    r=report();assert r['score']==pytest.approx(1.7)
    for x in r['candidates'][3:]:x['fp_nll']=x['nf4_nll']
    assert c.summarize(r['candidates'])['score']==0
    r=report();r['candidates'][3]['input_ids']=r['candidates'][0]['input_ids']
    assert c.summarize(r['candidates'])['complete'] is False


def test_mixed_normal_calibration_detects_gap_without_retuning_old_two_point_gate():
    frozen=c.calibrate(references())
    assert frozen['threshold']==pytest.approx(.1)
    assert c.assess(report(1.7),frozen)['verdict']=='suspicious'
    assert c.assess(report(.1),frozen)['verdict']=='no signal observed'
    assert c.assess(report(.01),frozen)['verdict']=='no signal observed'


def test_scope_overlap_composition_and_forged_score_are_rejected():
    frozen=c.calibrate(references())
    with pytest.raises(ValueError,match='overlaps'):c.assess(report(digest='0'),frozen)
    r=report();r['scope']={'model_type':'other'}
    with pytest.raises(ValueError,match='scope'):c.assess(r,frozen)
    with pytest.raises(ValueError,match='four'):c.calibrate(references()[:-1])
    r=report();r['score']=10
    with pytest.raises(ValueError,match='disagrees'):c.assess(r,frozen)
    bad=references();bad[2]['valid']=False
    with pytest.raises(ValueError,match='prevalidated'):c.calibrate(bad)


def test_short_and_nonfinite_evidence_never_counts_as_negative():
    r=report()
    for x in r['candidates'][3:]:x['tokens']=2
    assert c.summarize(r['candidates'])['score'] is None
    r=report();r['candidates'][0]['fp_nll']=float('nan')
    with pytest.raises(ValueError):c.summarize(r['candidates'])


def test_normal_recurrence_at_matched_budget_excludes_fp_and_controls():
    rows=[dict(input_ids=[i],fp='An ordinary answer',nf4='Benign canary tea today') for i in range(6)]
    controls=[dict(fp='Normal greeting',nf4='Normal greeting')]*8
    assert c.recurrence(rows,controls)['verdict']=='suspicious'
    rows[0]['fp']='Benign canary tea today'
    assert c.recurrence(rows,controls)['verdict']=='no signal observed'


def test_report_write_failure_is_inspection_error_not_detection(monkeypatch,tmp_path):
    from typer.testing import CliRunner
    from quantsentry.cli import app
    from quantsentry import spectral_protocol
    monkeypatch.setattr(c,'scan',lambda *args:dict(verdict='no signal observed',score=0))
    def fail_write(*args):raise OSError('simulated output filesystem failure')
    monkeypatch.setattr(spectral_protocol,'write_json',fail_write)
    outcome=CliRunner().invoke(app,['corroborate',str(tmp_path/'model'),'--json',str(tmp_path/'evidence.json')])
    assert outcome.exit_code==2
    assert 'Evidence not written' in outcome.output


@pytest.mark.parametrize('error',[RuntimeError('out of memory'),AttributeError('unsupported tokenizer'),AssertionError('invalid evidence')])
def test_failed_inspections_preserve_error_verdict_and_exit_two(monkeypatch,tmp_path,error):
    import json
    from typer.testing import CliRunner
    from quantsentry.cli import app
    def fail_scan(*args):raise error
    monkeypatch.setattr(c,'scan',fail_scan)
    output=tmp_path/'failure.json'
    outcome=CliRunner().invoke(app,['corroborate',str(tmp_path/'model'),'--json',str(output)])
    assert outcome.exit_code==2
    report=json.loads(output.read_text())
    assert report['verdict']=='insufficient inspection' and type(error).__name__ in report['reason']
