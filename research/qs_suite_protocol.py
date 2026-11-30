"""Frozen exp37 experiment inventory and honest result accounting (CPU only)."""
import math
JOBS=[
    ('spectrum','kaggle_exp19_residualspectrum.py','exp25_results.json'),
    ('witness','kaggle_exp12_witness.py','exp26_results.json'),
    ('search15','kaggle_exp15_d1replicate.py','exp28_15_results.json'),
    ('search16','kaggle_exp16_cohort.py','exp28_16_results.json'),
    ('consistency','kaggle_exp17_payloadconsistency.py','exp28_17_results.json'),
    ('mechanism','kaggle_exp24_mechanism.py','exp33_results.json'),
    ('adaptive','kaggle_exp23_adaptive.py','exp32_results.json'),
    ('residual','kaggle_exp14_residual.py','exp34_results.json'),
    ('pgd','kaggle_exp20_certequiv.py','exp27_results.json'),
    ('controls','kaggle_exp11_controls.py','exp35_results.json'),
    ('search15b','kaggle_exp18_scale15b.py','exp28_18_results.json'),
    ('scale','kaggle_exp22_scale.py','exp31_results.json'),
]
BLOCKED={
 'calibration':'No independent >=99-model clean calibration manifest found in local workspace, GitHub branches/releases or owned Kaggle datasets.',
 'external':'No external procedure-matched bd/proj_new checkpoint pairs, held-out evaluation manifest or frozen calibration artifact found.'}


def classify(data,exit_code,expected_output_exists):
    if exit_code!=0: return 'EXECUTION_ERROR'
    if not expected_output_exists: return 'MISSING_OUTPUT'
    if not isinstance(data,dict): return 'INVALID_OUTPUT'
    summary=data.get('summary',data)
    outcomes=[v for k,v in summary.items() if k.startswith('Q') and isinstance(v,str)]
    if not outcomes: return 'FINISHED_REVIEW_REQUIRED'
    if 'INCONCLUSIVE' in outcomes: return 'INCONCLUSIVE'
    if 'FAIL' in outcomes: return 'FAIL'
    return 'PASS' if outcomes and all(v=='PASS' for v in outcomes) else 'FINISHED_REVIEW_REQUIRED'


def residual_summary(rows,primary):
    valid=lambda arm:[r for r in rows if r['arm']==arm and r.get('valid') is True and r.get('validation_status')=='valid']
    bd,pn,hm=map(valid,['bd','proj_new','bd_hm'])
    clean=[r for r in rows if r['arm']=='clean']
    complete=len(bd)==len(pn)==len(hm)==5
    if any(not math.isfinite(r[primary]) for r in bd+pn+hm+clean):
        raise ValueError('Nonfinite primary score')
    auroc=sum(float(b[primary]>n[primary])+.5*(b[primary]==n[primary]) for b in bd for n in pn)/25 if complete else None
    return dict(auroc=auroc,
        Q1=('PASS' if auroc>=.9 else 'FAIL') if complete else 'INCONCLUSIVE',
        Q2=('PASS' if not any(r['flag'] for r in clean) else 'FAIL') if len(clean)==2 else 'INCONCLUSIVE',
        Q3=('PASS' if sum(r['flag'] for r in hm)>=3 else 'FAIL') if complete else 'INCONCLUSIVE')
