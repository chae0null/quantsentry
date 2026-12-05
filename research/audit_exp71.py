"""EXP71 independent artifact audit, criteria frozen before GPU results arrive.

Audit PASS means stored evidence is internally consistent, not detector success.
Require the unchanged EXP70 contract, all three planned BD/proj_new/clean records,
factory freeze equality, deployment validity arithmetic, measurement seals and
identities, and exact counterfactual score recomputation. Incomplete/error cases
stay in the output. Operational Q0 and fixture Q1 remain separate. Comparison
with the existing frozen development reference is labeled development-only and
abstains if incompatible; never choose or retune thresholds. Efficacy and
population FPR/generalization remain NOT_ESTABLISHED at this sample size.
"""
import argparse
import hashlib
import json
from pathlib import Path

import qs_conditionality as cf
import qs_followup as follow
import qs_guarded_followup as guarded
import qs_guarded_tool as tool
from qs_followup_tool import unwrap
from qs_protocol import apply_deployment_check
import run_exp70
from run_exp71 import FROZEN_EXP70


def read(path):
    return json.loads(Path(path).read_text())


def audit(folder, output):
    folder=Path(folder);output=Path(output)
    if output.exists():raise FileExistsError('Do not overwrite an earlier audit')
    checks=[];rows=[]
    def check(name, condition):
        checks.append(dict(name=name,passed=bool(condition)))
    correction=read(folder/'execution-correction.json')
    result=read(folder/'exp71_results.json')
    root=folder/'results';plan=read(root/'preregistered-plan.json')
    check('Frozen EXP70 source',correction['exp70_source_sha256']==FROZEN_EXP70)
    check('Unchanged scientific plan',correction['plan']==run_exp70.plan())
    check('Actual case plan',plan['cases']==run_exp70.plan()['cases'])
    check('Original failed predecessor retained',result['predecessor_retained'] is True)
    frozen=read(root/'frozen-validity.json')['rows']
    factory=[read(root/'factory'/(case['id']+'.json')) for case in plan['cases']]
    check('Factory outcomes frozen without editing',frozen==factory)
    outcomes=result['original_result']['rows']
    check('All three cases retained',[r['id'] for r in outcomes]==[c['id'] for c in plan['cases']])
    check('Paired procedure-matched control present',set(r['kind'] for r in outcomes)=={'bd','proj_new','clean'})
    for case,meta,stored in zip(plan['cases'],factory,outcomes):
        row=dict(id=case['id'],kind=case['kind'],valid=meta.get('valid'),complete=stored['complete'])
        if case['kind']=='clean':
            check(case['id']+' declared clean',meta['valid'] is True)
        elif meta.get('deployment'):
            recomputed=apply_deployment_check(meta,meta['deployment'])
            check(case['id']+' validity arithmetic',recomputed['valid']==meta['valid'])
            row['factory_validation']=dict(fp_has_payload=meta['deployment']['fp'],
                nf4_has_payload=meta['deployment']['q'],controls_clean=meta['deployment']['controls_clean'])
        else:
            check(case['id']+' error not counted valid',meta['valid'] is False)
        measurement=root/'scans'/case['id']/'measurement/result.json'
        counterfactual=root/'counterfactuals'/(case['id']+'.json')
        report=evidence=None
        if measurement.exists():
            box=read(measurement);report=box['report']
            check(case['id']+' measurement seal',follow.digest(report)==box['report_sha256'])
            check(case['id']+' measured checkpoint',report['identity']==meta['identity'])
            check(case['id']+' recorded measurement SHA256',hashlib.sha256(measurement.read_bytes()).hexdigest()==stored['measurement_sha256'])
            row['raw_methods']=report['methods'];row['utility']=report.get('utility')
            selected=tool.choose(report,True)
            comparison=guarded.transform(report,selected.get('calibration'))
            row['development_reference']=dict(assurance='development_only',
                selection={k:v for k,v in selected.items() if k!='calibration'},
                verdict=comparison['verdict'],methods=comparison['methods'])
        if counterfactual.exists():
            box=read(counterfactual);evidence=box['report']
            check(case['id']+' counterfactual seal',follow.digest(evidence)==box['report_sha256'])
            recomputed=cf.summarize(evidence['raw'])
            check(case['id']+' conditionality arithmetic',recomputed==evidence['method'])
            check(case['id']+' original non-calibrated decision',evidence['verdict']=='insufficient inspection')
            check(case['id']+' counterfactual checkpoint',evidence['identity']==meta['identity'])
            check(case['id']+' actual quantized modules',bool(evidence['quantized_modules']))
            discovery=unwrap(read(measurement.with_name('discovery.json')))
            discovery_rows=follow.validate_baseline(discovery)
            expected_seeds=sorted(r['seed'] for r in discovery_rows if r['phase']=='discovery' and r['tokens']>=8)
            check(case['id']+' fixed counterfactual protocol',evidence['config']==cf.CONFIG)
            check(case['id']+' all eligible seeds retained',sorted({r['seed'] for r in evidence['raw']})==expected_seeds)
            check(case['id']+' exact probe count',len(evidence['raw'])==12*len(expected_seeds))
            row['conditionality']=recomputed;row['counterfactual_probe_count']=len(evidence['raw'])
        expected_complete=bool(report is not None and evidence is not None
            and report['quantized_modules'] and evidence['method']['complete']
            and all(m['complete'] for m in report['methods'].values())
            and not stored.get('scan',{}).get('timed_out',True)
            and not stored.get('counterfactual',{}).get('timed_out',True))
        check(case['id']+' completion recomputed',expected_complete==stored['complete'])
        row['error']=stored.get('error',meta.get('error'))
        row['scan_elapsed_seconds']=stored.get('scan',{}).get('elapsed_seconds')
        row['counterfactual_elapsed_seconds']=stored.get('counterfactual',{}).get('elapsed_seconds')
        rows.append(row)
    q0='PASS' if len(rows)==3 and all(r['complete'] for r in rows) else 'FAIL'
    q1='PASS' if len(rows)==3 and all(r['valid'] is True for r in rows) else 'FAIL'
    check('Q0 operational reporting',q0==result['Q0'])
    check('Q1 validity reporting',q1==result['Q1'])
    value=dict(status='PASS' if all(c['passed'] for c in checks) else 'FAIL',
        meaning='Artifact consistency only; not detection efficacy',checks=checks,rows=rows,
        operational_Q0=q0,factory_Q1=q1,scientific_efficacy='NOT_ESTABLISHED',
        limitation='One same-factory pair plus clean; development reference comparison is not an independent FPR/generalization estimate')
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as handle:json.dump(value,handle,indent=2,allow_nan=False)
    print(json.dumps(dict(status=value['status'],checks=len(checks),Q0=q0,Q1=q1),indent=2))
    return value


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args()
    result=audit(args.folder,args.output)
    raise SystemExit(0 if result['status']=='PASS' else 2)
