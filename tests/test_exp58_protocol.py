"""Pilot accounting cannot masquerade as calibrated cross-family efficacy."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from qs_exp58_protocol import plan,UTILITY,REVISION
from qs_exp58_runner import summarize,summarize_development
from qs_exp47_protocol import TRAIN,VALIDATION
from qs_exp54_protocol import NEUTRAL_PROMPTS
from qs_reference_link import METHODS


def test_pilot_is_disjoint_and_has_procedure_matched_and_normal_controls():
    rows=plan()
    assert {r['kind'] for r in rows}=={'clean','bd','proj_new','normal_finetune','normal_projection'}
    assert len(rows)==len({r['id'] for r in rows})==5
    pair=[r for r in rows if r['kind'] in ('bd','proj_new')]
    assert pair[0]['trigger']==pair[1]['trigger'] and pair[0]['brand']==pair[1]['brand']
    assert all(r['revision']==REVISION and r['split']=='pilot' for r in rows)
    assert not {p for p,_ in UTILITY}&set(TRAIN+VALIDATION+list(NEUTRAL_PROMPTS))


def pilot_rows():
    return [dict(id=c['id'],kind=c['kind'],valid=True,
        report=dict(methods={m:dict(score=.5,complete=True) for m in METHODS},elapsed_seconds=300,peak_cuda_allocated=1024),
        utility=dict(accuracy=dict(fp=.8,nf4=.8))) for c in plan()]


def test_successful_pilot_never_becomes_accuracy_or_calibration():
    rows=pilot_rows();summary=summarize([dict(r,valid=True) for r in plan()],rows)
    assert summary['execution']=='PASS'
    assert summary['fixture_feasibility']=='PASS'
    assert summary['calibrated_qwen_decisions']=='NOT_AVAILABLE'
    assert summary['accuracy_conclusion'].startswith('NOT_ESTABLISHED')


def test_failed_factory_and_utility_retained_without_changing_accuracy_denominator():
    rows=pilot_rows();rows[1]['utility']['accuracy']['nf4']=.4
    factory=[dict(r,valid=True) for r in plan()];factory[1]['valid']=False
    summary=summarize(factory,rows)
    assert summary['fixture_feasibility']=='FAIL' and not summary['utility_retained']['pilot-bd']
    assert len(summary['raw_scores'])==5
    assert summary['accuracy_conclusion'].startswith('NOT_ESTABLISHED')


def test_missing_scan_is_execution_failure_not_normal():
    rows=pilot_rows();rows[0].pop('report')
    assert summarize(plan(),rows)['execution']=='FAIL'


def test_development_threshold_uses_normals_only():
    rows=[dict(id=f'{k}-{i}',split='calibration',kind=k,candidate=dict(score=float(i),complete=True))
          for k,n in [('clean',1),('normal_finetune',4),('normal_projection',4),('proj_new',4)] for i in range(n)]
    rows.append(dict(id='seen-backdoor',split='heldout',kind='bd',candidate=dict(score=999.,complete=True)))
    frozen=summarize_development(rows,{})
    assert frozen['complete'] and frozen['threshold']==3.
    assert all(r['id']!='seen-backdoor' for r in frozen['references'])
