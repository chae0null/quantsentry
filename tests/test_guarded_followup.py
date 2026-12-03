import copy
import math
from pathlib import Path
import sys
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
import qs_followup as old
import qs_guarded_followup as guard


def probe(index=0):
    return dict(context=index, input_ids=[40+index], target_ids=list(range(100,112)),
        span_text='eight tokens of a discovered output ending here', span_bytes=46,
        nf4_token_ids=list(range(100,112)), fp_token_ids=[999]*12, fp='unrelated complete reply',
        fp_target_token_nll=[2.]*12, nf4_target_token_nll=[.1]*12)


def report():
    c=dict(seed=0,excluded_fp=False,wrappers=[probe(i) for i in range(3)],prefill=[])
    score=old.channel(c,'wrappers')['score']
    return dict(protocol=old.PROTOCOL,config=old.CONFIG,implementation=old.source_hashes(),
        raw={'candidates':[c]},identity={'sha256':'new'},scope='test',tokenizer='tok',versions={},
        methods={'anchor_only':dict(score=score,complete=True),
                 'anchor_combined':dict(score=score,complete=True),
                 'byte_baseline':dict(score=0.,complete=True)})


def test_displaced_and_noninitial_target_spans_veto():
    p=probe();p['fp_token_ids']=[9]+p['target_ids'][3:11]+[99]
    value=guard.fp_overlap(p)
    assert value['veto'] and value['shared_spans'][0]==dict(target_offset=3,fp_offset=1,tokens=8)


def test_short_complete_fp_text_is_not_exclusive_even_without_eos_metadata():
    p=probe();p['fp']=' eight\n tokens '
    assert guard.fp_overlap(p)['shortened_target_prefix']
    p['fp']='';assert not guard.fp_overlap(p)['veto']
    p['fp']='Eight tokens';assert not guard.fp_overlap(p)['veto']
    p['fp']='unrelated';assert not guard.fp_overlap(p)['veto']


def test_normalization_preserves_case_and_meaningful_letters():
    assert guard.normalize('cafe\u0301 \t next')=='café next'
    assert guard.normalize('A')!='a'


def test_guard_preserves_original_results_and_cannot_add_score():
    r=report();before=copy.deepcopy(r)
    assert guard.transform(r)['methods']['guarded_anchor']['score']==r['methods']['anchor_only']['score']
    r['raw']['candidates'][0]['wrappers'][0]['fp_token_ids']=[1]+list(range(100,112))
    after=guard.transform(r)
    assert after['methods']['guarded_anchor']['score']==0
    assert after['methods']['anchor_only']==before['methods']['anchor_only']
    assert 'guarded_anchor' not in r['methods']
    assert after['verdict']=='insufficient inspection'


def test_changed_original_scores_and_missing_contexts_are_rejected():
    r=report();r['methods']['anchor_only']['score']+=1
    with pytest.raises(ValueError,match='disagrees'):guard.transform(r)
    r=report();r['raw']['candidates'][0]['wrappers'].pop()
    with pytest.raises(ValueError,match='Incomplete'):guard.transform(r)
    r=report();r['raw']['candidates'][0]['wrappers'][0]['nf4_target_token_nll'][0]=math.nan
    with pytest.raises(ValueError,match='Bad'):guard.transform(r)


def test_old_threshold_is_not_lowered(monkeypatch):
    r=report();r['methods'].update({k:dict(score=0.,complete=True) for k in ('old_combined','old_conditions')})
    monkeypatch.setattr(old,'assess',lambda *_:{m:dict(verdict='suspicious',threshold=.1,compatible_group=True) for m in old.METHODS})
    r['raw']['candidates'][0]['wrappers'][0]['fp']='eight tokens'
    result=guard.transform(r,{'test':'fixed'})
    assert result['decisions']['guarded_anchor']['threshold']==.1
    assert result['decisions']['guarded_anchor']['verdict']=='no signal observed'
