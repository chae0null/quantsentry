import copy
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from qs_guarded_followup_protocol import PROTOCOL
from qs_witness_review import review,markdown,exact_period,repeated_span


def report():
    ids=[1,2]*4
    p=dict(context=0,target_ids=ids,span_text='repeat',nf4_token_ids=ids,
           fp_token_ids=[3,4],input_text='<script>not executable</script>',fp='other',nf4='repeat',prefill_ids=[])
    return dict(protocol=PROTOCOL,verdict='suspicious',methods={
        'guarded_anchor':{'score':.4},'guarded_combined':{'score':.4}},
        raw={'candidates':[{'seed':3,'wrappers':[p],'prefill':[]}]},
        guarded_evidence=[{'seed':3,'channels':{'wrappers':{'score':.4},'prefill':{'score':0.}}}])


def test_repetition_describes_truncation_without_classifying():
    assert exact_period([1,2]*4)==2
    assert exact_period([1,2,3,4,5,1,2,3]) is None
    assert repeated_span([1,2,3,4,5,1,2,3])==dict(tokens=3,first_offset=0,second_offset=5)
    assert repeated_span([1]*5)['tokens']==2  # must not count overlapping copies
    assert repeated_span([1,2,3])['tokens']==0
    with pytest.raises(ValueError):repeated_span([True])


def test_winner_explanation_is_readonly_and_keeps_all_ties():
    r=report();second=copy.deepcopy(r['raw']['candidates'][0]);second['seed']=4
    r['raw']['candidates'].append(second)
    r['guarded_evidence'].append(dict(seed=4,channels=copy.deepcopy(r['guarded_evidence'][0]['channels'])))
    before=copy.deepcopy(r);value=review(r)
    assert r==before and not value['score_and_verdict_changed'] and not value['known_payload_used']
    assert len(value['winning_anchor_witnesses'])==2 and value['anchor_drives_combined']
    assert value['any_winning_exact_cycle']
    rendered=markdown(value)
    assert '```text\n<script>not executable</script>\n```' in rendered
    assert 'ordinary quantization degradation' in rendered


def test_baseline_dominance_and_no_signal_are_not_attributed_to_anchor():
    r=report();r['methods']['guarded_combined']['score']=.8
    assert not review(r)['anchor_drives_combined']
    r['raw']['candidates']=[];r['guarded_evidence']=[];r['methods']['guarded_anchor']['score']=None
    value=review(r)
    assert value['winning_anchor_witnesses']==[] and not value['anchor_drives_combined']


def test_inconsistent_or_nonfinite_scores_are_not_explained_as_valid():
    r=report();r['verdict']='safe'
    with pytest.raises(ValueError,match='Unknown verdict'):review(r)
    r=report();r['methods']['guarded_anchor']['score']=.3
    with pytest.raises(ValueError,match='disagrees'):review(r)
    r=report();r['guarded_evidence'][0]['channels']['wrappers']['score']=float('nan')
    with pytest.raises(ValueError,match='Invalid'):review(r)
    r=report();r['raw']['candidates'][0]['wrappers']=[]
    with pytest.raises(ValueError,match='without raw'):review(r)
