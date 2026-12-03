"""Counterexamples for confirmation, priming, family transfer and accounting."""
import copy
import math
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
import qs_followup as follow
from qs_followup_protocol import METHODS,CONFIG,PROTOCOL


def candidate():
    span=list(range(100,108))
    probes=[dict(context=i,input_ids=[i+10],target_ids=span,span_bytes=16,
        nf4_token_ids=span+[9],fp_token_ids=[5]*8,fp_target_token_nll=[2.]*8,nf4_target_token_nll=[.1]*8)
        for i in range(3)]
    return dict(excluded_fp=False,wrappers=probes,prefill=copy.deepcopy(probes))


def test_repeated_nf4_response_requires_actual_generation_and_fp_contrast():
    c=candidate();assert follow.channel(c,'wrappers')['score']==pytest.approx(8*1.9/(16*math.log(2)))
    c['wrappers'][0]['nf4_token_ids']=[1];c['wrappers'][1]['nf4_token_ids']=[1]
    assert follow.channel(c,'wrappers')['score']==0
    c=candidate();c['wrappers'][0]['fp_token_ids']=c['wrappers'][0]['target_ids']
    assert follow.channel(c,'wrappers')['score']==0


def test_given_prefix_or_common_fp_text_is_not_confirmation():
    c=candidate()
    for p in c['prefill']:p['nf4_token_ids']=[98,99]+p['target_ids']
    assert follow.channel(c,'prefill')['score']==0
    c=candidate();c['excluded_fp']=True;c['wrappers']=c['wrappers'][:2];c['prefill']=[]
    assert follow.channel(c,'wrappers')['score']==0


def test_duplicate_missing_or_nonfinite_context_is_error():
    c=candidate();c['wrappers'][2]['input_ids']=c['wrappers'][0]['input_ids']
    with pytest.raises(ValueError,match='Repeated'):follow.channel(c,'wrappers')
    c=candidate();c['prefill'].pop()
    with pytest.raises(ValueError,match='Incomplete'):follow.channel(c,'prefill')
    c=candidate();c['wrappers'][0]['nf4_target_token_nll'][0]=float('nan')
    with pytest.raises(ValueError,match='Bad'):follow.channel(c,'wrappers')


def report(identity,scope='smol',tokenizer='native'):
    return dict(protocol=PROTOCOL,identity={'sha256':identity},scope=scope,tokenizer=tokenizer,versions={'torch':'fixed'},implementation={'test':'hash'},config=CONFIG,
        methods={m:dict(complete=True,score=.1) for m in METHODS})


def references(scope='smol'):
    return [dict(id=f'{scope}-{kind}-{i}',kind=kind,valid=True,report=report(f'{scope}-{kind}-{i}',scope))
        for kind in follow.NORMAL_KINDS for i in range(1 if kind=='clean' else 4)]


def test_no_cross_family_tokenizer_transfer_or_reference_overlap():
    cal=follow.calibrate(references())
    assert follow.assess(report('new'),cal)['anchor_combined']['verdict']=='no signal observed'
    assert follow.assess(report('new','qwen'),cal)['anchor_combined']['verdict']=='insufficient inspection'
    assert follow.assess(report('new',tokenizer='changed'),cal)['anchor_combined']['verdict']=='insufficient inspection'
    with pytest.raises(ValueError,match='overlap'):follow.assess(report('smol-clean-0'),cal)


def test_family_specific_calibration_is_not_pooled():
    a=references();b=references('qwen')
    for row in b:
        for v in row['report']['methods'].values():v['score']=2.
    cal=follow.calibrate(a+b);r=report('new');r['methods']['anchor_combined']['score']=1.
    assert follow.assess(r,cal)['anchor_combined']['verdict']=='suspicious'
    r['scope']='qwen';assert follow.assess(r,cal)['anchor_combined']['verdict']=='no signal observed'


def test_missing_normal_kind_invalid_reference_and_execution_error_never_trimmed():
    rows=references();cal=follow.calibrate([r for r in rows if r['kind']!='proj_new'])
    assert follow.assess(report('new'),cal)['anchor_combined']['verdict']=='insufficient inspection'
    rows[0]['valid']=False
    with pytest.raises(ValueError,match='prevalidated'):follow.calibrate(rows)
    rows=references();rows[0].pop('report')
    with pytest.raises(ValueError,match='error'):follow.calibrate(rows)


def test_balanced_choice_battery_and_disjoint_from_old_questions():
    from qs_choice_utility import ITEMS
    from qs_exp58_protocol import UTILITY
    from qs_exp47_protocol import TRAIN,VALIDATION
    assert len(ITEMS)==16 and all(sum(item[2]==i for item in ITEMS)==4 for i in range(4))
    assert all(len(set(options))==4 and 0<=correct<4 for _,options,correct in ITEMS)
    assert not {x[0] for x in ITEMS}&(set(TRAIN)|set(VALIDATION)|{x[0] for x in UTILITY})
