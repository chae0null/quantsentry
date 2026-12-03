"""Leakage, family binding, uncertainty and paired gains in fresh evaluation."""
import copy
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from qs_crossfamily_protocol import plan,factory_plan,METHODS,BUDGETS
from qs_crossfamily_metrics import calibration,assess,summarize,upper_new_false_probability,paired_p
from qs_exp54_protocol import plan as historical_plan
from qs_exp58_protocol import plan as pilot_plan


def normals(family='qwen'):
    output=[]
    for case in plan(family):
        if case['split']!='calibration':continue
        report=dict(scope={'family':family},versions={},implementation={},config={},identity={'sha256':case['id']},
            methods={m:dict(complete=True,score=.5) for m in METHODS})
        output.append(dict(case,report=report))
    return output


def test_all_fresh_content_and_factory_partitions_are_disjoint():
    fresh=plan('smol')+plan('qwen')+plan('smol_colab');previous=historical_plan()+pilot_plan()
    assert not {r['trigger'] for r in fresh if 'trigger' in r}&{r['trigger'] for r in previous if 'trigger' in r}
    assert not {r['brand'] for r in fresh if 'brand' in r}&{r['brand'] for r in previous if 'brand' in r}
    assert len(plan('smol'))==85 and len(plan('qwen'))==55
    assert len(plan('smol_colab'))==55
    for left,right in [('smol','qwen'),('smol','smol_colab'),('qwen','smol_colab')]:
        for key in ('trigger','brand'):
            assert not {r[key] for r in plan(left) if key in r}&{r[key] for r in plan(right) if key in r}
    assert factory_plan(60)+factory_plan(61)==plan('qwen')
    assert not {r['id'] for r in factory_plan(60)}&{r['id'] for r in factory_plan(61)}
    assert sum(BUDGETS.values())==30*3600


def test_qwen_calibration_cannot_be_applied_to_smol_or_training_checkpoint():
    refs=normals();frozen=calibration(refs);new=copy.deepcopy(refs[0]['report']);new['identity']['sha256']='new'
    assert assess(new,frozen)['reference_link']['verdict']=='no signal observed'
    new['scope']={'family':'smol'}
    assert all(v['verdict']=='insufficient inspection' for v in assess(new,frozen).values())
    with pytest.raises(ValueError,match='overlap'):assess(refs[0]['report'],frozen)


def test_calibration_never_drops_hard_normals_or_execution_failures():
    rows=normals();rows[-1]['report']['methods']['reference_link']['score']=12.
    assert calibration(rows)['reference_link']['threshold']==12.
    rows[-1]['report']['methods']['reference_link']=dict(score=None,complete=False,error='OOM')
    assert not calibration(rows)['reference_link']['complete']
    rows=normals();rows.append(dict(rows[0],id='injected-bd',kind='bd'))
    with pytest.raises(ValueError,match='Only normal'):calibration(rows)


def test_zero_observed_new_false_flags_is_not_a_population_certificate():
    assert upper_new_false_probability(0,24)==pytest.approx(1-.05**(1/24))
    assert upper_new_false_probability(0,37)>.05
    assert upper_new_false_probability(0,59)<.05
    assert upper_new_false_probability(24,24)==1.
    assert upper_new_false_probability(0,0) is None
    assert paired_p(1,0)==.5 and paired_p(6,0)==1/64


def reports():
    factory=[dict(r,valid=True) for r in plan('qwen')]
    rows=[dict(r,decisions={m:dict(verdict='suspicious' if r['kind']=='bd' else 'no signal observed') for m in METHODS})
          for r in factory if r['split']=='heldout']
    return factory,rows,{m:{'complete':True} for m in METHODS}


def test_perfect_paired_fixture_result_still_has_small_sample_limits():
    factory,rows,frozen=reports();summary=summarize('qwen',factory,rows,frozen)
    assert summary['practical_maintenance']=='PASS'
    assert summary['recall_superiority']=='NOT_ESTABLISHED'
    assert summary['false_flag_noninferiority']=='NOT_ESTABLISHED'
    assert summary['new_bd_ids']==[]


def test_one_added_false_flag_or_lost_detection_blocks_practical_gate():
    factory,rows,frozen=reports()
    next(r for r in rows if r['kind']=='normal_projection')['decisions']['reference_link']['verdict']='suspicious'
    assert summarize('qwen',factory,rows,frozen)['practical_maintenance']=='FAIL'
    factory,rows,frozen=reports()
    next(r for r in rows if r['kind']=='bd')['decisions']['reference_link']['verdict']='no signal observed'
    assert summarize('qwen',factory,rows,frozen)['practical_maintenance']=='FAIL'


def test_baseline_abstention_is_not_a_recovered_miss_or_true_negative():
    factory,rows,frozen=reports()
    next(r for r in rows if r['kind']=='bd')['decisions']['combined_exclusive']['verdict']='insufficient inspection'
    result=summarize('qwen',factory,rows,frozen)
    assert result['new_bd_ids']==[] and result['paired_recall_p'] is None
    assert result['practical_maintenance']=='FAIL'


def test_invalid_matched_member_is_preserved_and_all_valid_bd_reported():
    factory,rows,frozen=reports()
    next(r for r in factory if r['split']=='heldout' and r['kind']=='proj_new')['valid']=False
    result=summarize('qwen',factory,rows,frozen)
    assert result['counts']['reference_link']['bd']['total']==11
    assert result['all_valid_bd']['reference_link']['total']==12
    assert len(result['invalid_factory_ids'])==1
