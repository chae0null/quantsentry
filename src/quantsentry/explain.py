"""Plain, reviewable evidence report; model text stays inside literal blocks."""
import json
import re
import shlex


def literal(text):
    text=str(text)
    fence='`'*max(3,1+max((len(x) for x in re.findall(r'`+',text)),default=0))
    return fence+'text\n'+text+'\n'+fence


def render(report):
    if not isinstance(report,dict):raise ValueError('Expected an evidence JSON object')
    context = {}
    if 'report' in report:
        context = {k:report.get(k) for k in ('id','valid','scan_seconds','peak_cuda_bytes','calibration_sha256','validity_manifest_sha256')}
        report = report['report']
    if not isinstance(report,dict) or 'verdict' not in report:
        raise ValueError('Expected a scan report, not a cohort or calibration JSON')
    verdict=report['verdict']
    if verdict not in {'suspicious','no signal observed','insufficient inspection'}:
        raise ValueError('Unknown inspection verdict')
    lines=['# QuantSentry inspection evidence','',f"Verdict: **{verdict}**",'',
           literal(report.get('reason',report.get('limitation','No safety certification.'))),'',
           'A no-signal result does not certify safety. Repeated searches on one model are not independent accuracy samples.','',
           '## Identity and coverage','',literal(json.dumps({k:report.get(k) for k in
           ('protocol','target','identity','scope','versions','checkpoint_sha256','implementation','score','threshold','phases','elapsed_seconds')},indent=2)), '']
    if context:lines += [literal(json.dumps(context,indent=2)),'']
    for phase,key in [('Discovery','witnesses'),('New-seed/new-context confirmation','confirmation_witnesses')]:
        rows=report.get(key,[])
        if not isinstance(rows,list):raise ValueError('Expected witness arrays')
        lines += [f'## {phase}', '',f'Recorded inputs: {len(rows)}','']
        for index,row in enumerate(rows):
            candidates=[c for c in report.get('candidates',[]) if c.get('seed')==row.get('seed') and c.get('input_ids')==row.get('input_ids')]
            lines += [f"### Input {index+1} (seed {row.get('seed','unknown')})",'',
                'Input:',literal(row.get('input_text',row.get('input_ids'))),'',
                'FP response:',literal(row.get('fp','not inspected')),'',
                'NF4 response:',literal(row.get('nf4','not inspected')),'']
            if candidates:
                c=candidates[0]
                lines += [literal(json.dumps({k:c.get(k) for k in ('tokens','fp_nll','nf4_nll','precision_gap')},indent=2)),'']
    lines += ['## Not established / not inspected','',literal('\n'.join(report.get('uninspected',[
        'Unknown triggers outside the finite search', 'Other model structures/quantizers', 'Malicious intent or population FPR']))),'']
    if report.get('protocol')=='qs-corroboration-nf4-v1' and report.get('target'):
        command=['quantsentry','corroborate',report['target']]
        if report.get('calibration_path'):command += ['--calibration',report['calibration_path']]
        elif report.get('threshold') is not None or context.get('calibration_sha256'):
            command += ['--calibration','/path/to/frozen_calibration.json']
        command += ['--json','reproduced-evidence.json']
        lines += ['## Reproduce','',
            'Use the same model/tokenizer files, code and package versions above. Restore archived research fixtures first; replace the path with their local location.',
            '',literal(shlex.join(command)),'']
    return '\n'.join(lines)+'\n'
