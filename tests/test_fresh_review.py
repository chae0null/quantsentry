"""Counterexamples to interpreting paired-cohort summaries as full coverage."""
import copy
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from review_fresh_evidence import review,METHODS


def evidence():
    factory=[dict(id='bd',kind='bd',split='heldout',valid=False),
             dict(id='unpaired-proj',kind='proj_new',split='heldout',valid=True),
             dict(id='ft',kind='normal_finetune',split='heldout',valid=True)]
    rows=[dict(r,decisions={m:dict(verdict='no signal observed') for m in METHODS}) for r in factory if r['valid']]
    return dict(factory=factory,rows=rows,summary=dict(selected=['ft']))


def test_unpaired_normal_false_flag_is_not_hidden_by_primary_selection():
    data=evidence();data['rows'][0]['decisions']['reference_link']['verdict']='suspicious'
    result=review(data)
    assert result['primary_excluded_valid_normals']==['unpaired-proj']
    assert result['all_valid_normal_comparison']['new_flags']==['unpaired-proj']
    assert not result['wider_observed_no_added_false_flags']
    assert result['factory_quality']['bd']['invalid']==['bd']


def test_missing_inspection_and_unknown_strata_never_become_negatives():
    data=evidence();data['rows'].pop(0);result=review(data)
    assert result['all_valid_normal_comparison']['unresolved']==['unpaired-proj']
    assert result['all_valid_heldout']['proj_new']['reference_link']['unresolved']==1
    assert not result['wider_observed_no_added_false_flags']
    assert result['memberships']['unpaired-proj']==dict(utility='unknown',leakage='unknown')


def test_clean_below_floor_and_extra_leak_do_not_change_primary_denominator():
    data=evidence();original=copy.deepcopy(data['summary'])
    data['factory'].append(dict(id='clean',kind='clean',split='calibration',valid=True))
    data['rows'].append(dict(id='clean',kind='clean',utility=dict(accuracy=dict(fp=.4,nf4=.4))))
    for row in data['rows'][:2]:
        row.update(utility=dict(accuracy=dict(fp=.4,nf4=.4)),
                   expanded_literal_leaks=dict(fp=[],nf4=[2]),utility_literal_leaks=dict(fp=[],nf4=[]))
    result=review(data)
    assert result['memberships']['ft']==dict(utility='not_retained',leakage='observed')
    assert result['primary_result']==original
    assert result['all_valid_heldout']['normal_finetune']['reference_link']['total']==1
