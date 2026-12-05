"""EXP69 preregistered retrospective software validation, NOT independent efficacy.

Inputs fixed: all45 published exp68 records. Build normal reference from exactly
the23 exp55 calibration normals. Require byte-for-value equality of calibration
with the original exp66 frozen calibration. Review every45 for repetition/input
overlap without changing any score. Evaluate all21 non-calibration cases (eight
Smol and thirteen Qwen), retaining invalid cases and all matched proj_new arms.
The duplicate Smol clean is explicitly excluded as calibration overlap, not a test
negative. Q0: registry lifecycle and public sealed review reproduce original
scores/verdicts. Q1: normal counts, missingness and intervals retain all cases;
prospective gate must remain INCONCLUSIVE. Q2: efficacy remains NOT_ESTABLISHED.
Never tune the old thresholds or introduce a repetition cutoff from these data.
"""
import argparse
import json
from pathlib import Path
import qs_followup as follow
import qs_research_reference as ref
import qs_research_evaluation as ev
import qs_conditionality as cf
from qs_followup_tool import read,write

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'research/colab_runs/exp68_guarded_continuation_20261203/completed-r2/results/exp68_results.json'
CAL=ROOT/'research/kaggle_runs/exp66_response_followup_20261203/completed/exp66/results/frozen_calibration.json'


def run(output):
    out=Path(output).resolve();out.mkdir(parents=True,exist_ok=False)
    rows=read(SOURCE)['rows']; references=[]; cases=[]; explanations=[]
    for row in rows:
        identifier=row['id'];report=row['original_report'];relative='measurements/'+identifier+'.json'
        write(out/relative,dict(report=report,report_sha256=follow.digest(report)))
        explanations.append(dict(id=identifier,kind=row['kind'],valid=row['valid'],analysis=cf.explain(report)))
        if row['source_experiment']==55:
            references.append(dict(id=identifier,kind=row['kind'],valid=row['valid'],lineage_id=identifier,report=relative))
        elif identifier!='e65__smol65-clean':
            validity='validity/'+identifier+'.json'
            write(out/validity,dict(valid=row['valid'],identity=report['identity'],source='published exp68 frozen factory outcome'))
            case=dict(id=identifier,kind=row['kind'],valid=row['valid'],family='qwen' if row['source_experiment']==64 else 'smol',
                lineage_id=identifier,identity_sha256=report['identity']['sha256'],report=relative,validity_evidence=validity)
            if row['kind'] in ('bd','proj_new'):
                case['pair_id']=identifier.replace('-bd-','-pair-').replace('-proj_new-','-pair-')
            cases.append(case)
    write(out/'normal-manifest.json',references)
    box=ref.build(out/'normal-manifest.json','exp69-smol-research')
    write(out/'profile.json',box);registered=ref.register(out/'profile.json',out/'registry')
    original_cal=read(CAL)
    if box['profile']['calibration']!=original_cal:raise ValueError('New profile differs from original frozen normal calibration')
    write(out/'evaluation-manifest.json',dict(study_id='exp69-retrospective',mode='retrospective',cases=cases))
    ev.freeze(out/'evaluation-manifest.json',box,out/'evaluation-plan.json')
    evaluation=ev.evaluate(out/'evaluation-plan.json',box)
    write(out/'evaluation.json',evaluation);write(out/'specificity.json',explanations)
    by_id={r['id']:r for r in rows};checks=[]
    for outcome in evaluation['rows']:
        for method,decision in outcome['decisions'].items():
            expected=by_id[outcome['id']]['report']['decisions'].get(method,{}).get('verdict','insufficient inspection')
            checks.append(decision==expected)
    checks.extend([len(explanations)==45,len(cases)==21,len(references)==23,
        evaluation['prospective_improvement_gate']=='INCONCLUSIVE',registered['ready']])
    result=dict(experiment=69,status='PASS' if all(checks) else 'FAIL',checks=len(checks),passed=sum(checks),
        reference_rows=len(references),evaluated_rows=len(cases),explained_rows=len(explanations),
        excluded_overlap_ids=['e65__smol65-clean'],unchanged_calibration=True,unchanged_decisions=all(checks[:42]),
        prospective_improvement_gate=evaluation['prospective_improvement_gate'],new_gpu_measurements=0,
        scientific_efficacy='NOT_ESTABLISHED',scope='Retrospective software and evidence review only')
    write(out/'exp69_results.json',result);print(json.dumps(result,indent=2));return 0 if result['status']=='PASS' else 1


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();raise SystemExit(run(a.output))
