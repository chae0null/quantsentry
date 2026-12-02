"""Mutating raw null evidence or candidate scores cannot pass an independent audit."""
import copy
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from test_specificity import searches,probes
import qs_specificity as sp
from verify_exp55 import specificity_scores,phase,linked_score

def evidence():
    rows=searches();values=probes(rows,3.);inputs=[[i+5000] for i in range(12)]
    for p in values:
        for v in p['observations']:v['input_ids']=inputs[v['context']]+p['prefix_ids']
    return dict(raw=dict(searches=rows,controls=[],specificity=dict(complete=True,probes=values,
                neutral_inputs=inputs,teacher_forced_calls=24*len(values))),
                methods=sp.lifted_scores(rows,[],values))

def test_independent_aggregates_match_recorded_candidate_math():
    report=evidence();checks=[];expected=specificity_scores(report,lambda name,ok:checks.append(ok))
    assert all(checks)
    for method,v in expected.items():assert v==pytest.approx(report['methods'][method]['score'])
    assert phase(report['raw']['searches'])==pytest.approx(1.9)
    assert linked_score(report['raw']['searches'],[])==pytest.approx(1.9)

@pytest.mark.parametrize('field',['input_ids','nf4_nll','teacher_forced_calls','duplicate_context'])
def test_raw_evidence_mutation_is_detected(field):
    report=evidence();n=report['raw']['specificity'];v=n['probes'][0]['observations'][0]
    if field=='input_ids':v['input_ids'].append(999)
    elif field=='nf4_nll':v['nf4_nll']=5.
    elif field=='teacher_forced_calls':n['teacher_forced_calls']+=1
    else:n['probes'][0]['observations'][1]['context']=0
    checks=[];specificity_scores(report,lambda name,ok:checks.append(ok))
    assert not all(checks)

def test_independent_calculation_does_not_trust_exported_scores():
    report=evidence();report['methods']['combined_exclusive']['score']=0.
    expected=specificity_scores(report,lambda *args:None)
    assert expected['combined_exclusive']!=report['methods']['combined_exclusive']['score']

def test_missing_probe_is_not_treated_as_normal():
    report=evidence();report['raw']['specificity']['probes']=[]
    checks=[]
    with pytest.raises(KeyError):specificity_scores(report,lambda name,ok:checks.append(ok))
    assert not all(checks)
