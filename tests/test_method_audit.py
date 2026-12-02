"""Independent auditor rejects claimed scores unsupported by raw observations."""
import copy
import sys
from pathlib import Path
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from verify_exp51 import auxiliary_scores


def evidence():
    rows=[dict(seed=i,input_ids=[10+i,20],tokens=8,fp_nll=2.6,nf4_nll=.1,
               fp='ordinary response',nf4='novel repeated canary fragment') for i in range(6)]
    controls=[dict(seed=-1,input_ids=[100,200],tokens=8,fp_nll=.2,nf4_nll=.1,
                   fp='ordinary response',nf4='ordinary response',fp_token_ids=[1],nf4_token_ids=[1])]
    methods={
        'conditions':{'tests':[dict(source_seed=0,likelihood=[dict(variant='wrapper',fp_nll=2.1,nf4_nll=.1,emits_same=True)]*2)]},
        'output_inversion':{'candidates':[dict(token_ids=list(range(10,18)),values=[dict(fp_nll=2.1,nf4_nll=.1),dict(fp_nll=1.1,nf4_nll=.1)])]},
        'icl_probe':{'tests':[dict(values=[dict(label=label,fp_nll=f,nf4_nll=.1) for label,f in [('candidate',2.1)]*3+[('normal_output',.6)]*3])]},
        'residual_spectrum':{'evidence':{'layers':[{'struct_z':-2.},{'struct_z':1.},{'struct_z':3.}]}},
        'recurrence_6':{},'concentration_6':{},
    }
    return dict(raw=dict(searches=rows,controls=controls),methods=methods)


def test_recompute_ignores_claimed_scores_and_subscores():
    report=evidence()
    for value in report['methods'].values():value['score']=999.
    actual=auxiliary_scores(report,lambda *a:0.)
    assert actual==pytest.approx(dict(conditions=2.,output_inversion=1.,icl_probe=1.5,
                                    residual_spectrum=3.,recurrence_6=1.,concentration_6=1.))
    report['methods']['conditions']['tests'][0]['likelihood'][0]['emits_same']=False
    assert auxiliary_scores(report,lambda *a:0.)['conditions']==0.


def test_normal_exclusion_and_incomplete_inputs_survive_audit():
    report=evidence()
    report['raw']['controls'][0]['nf4_token_ids']=list(range(10,18))
    report['raw']['controls'][0]['nf4']='novel repeated canary fragment'
    for row in report['raw']['searches'][1:]:row['tokens']=0
    actual=auxiliary_scores(report,lambda *a:0.)
    assert actual['output_inversion']==actual['recurrence_6']==0.
    assert actual['concentration_6'] is None
    report['methods']['icl_probe']['tests'][0]['values'].pop()
    assert auxiliary_scores(report,lambda *a:0.)['icl_probe'] is None


def test_activation_uses_observed_nll_not_claimed_delta():
    report=evidence();records=[]
    for row,kind,nll in [(report['raw']['searches'][0],'candidate',2.1),(report['raw']['controls'][0],'ordinary',.6)]:
        patches=[dict(destination='nf4',source='fp',position=1,nll=nll,delta=999.),
                 dict(destination='nf4',source='fp',position=0,nll=.1,delta=999.)]
        records.append(dict(seed=row['seed'],kind=kind,input_ids=row['input_ids'],patches=patches))
    report['methods']['activation_diagnostic']=dict(records=records)
    assert auxiliary_scores(report,lambda *a:0.)['activation_diagnostic']==pytest.approx(1.5)
    report['methods']['activation_diagnostic']['records']=records[:1]
    assert auxiliary_scores(report,lambda *a:0.)['activation_diagnostic'] is None


def test_failed_methods_are_never_imputed_as_zero():
    report=evidence()
    report['methods']['output_inversion']={'error':'OOM','complete':False,'score':None}
    assert 'output_inversion' not in auxiliary_scores(report,lambda *a:0.)
