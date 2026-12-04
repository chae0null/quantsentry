"""Explain the actual winning evidence without changing scores or decisions.

Postflight inspection, not a detector or semantic/canary oracle. Exact token
cycles are descriptive evidence of repetition, never a safe/backdoor label.
"""
import argparse
import json
import math
from pathlib import Path
from qs_followup_tool import read,unwrap
from quantsentry.explain import literal
from qs_guarded_followup_protocol import PROTOCOL


def exact_period(ids):
    if not isinstance(ids,list) or any(type(v) is not int or v<0 for v in ids):
        raise ValueError('Invalid token sequence')
    for period in range(1,len(ids)):
        if len(ids)%period==0 and all(v==ids[i%period] for i,v in enumerate(ids)):
            return period
    return None


def repeated_span(ids):
    """Longest pair of identical non-overlapping spans; descriptive, no cutoff."""
    if not isinstance(ids,list) or any(type(v) is not int or v<0 for v in ids):
        raise ValueError('Invalid token sequence')
    best=dict(tokens=0,first_offset=None,second_offset=None)
    for offset in range(1,len(ids)):
        streak=0
        for i in range(len(ids)-offset):
            streak=streak+1 if ids[i]==ids[i+offset] else 0
            size=min(streak,offset)
            if size>best['tokens']:
                best=dict(tokens=size,first_offset=i-size+1,second_offset=i+offset-size+1)
    return best


def review(report):
    if report.get('protocol')!=PROTOCOL:
        raise ValueError('Expected guarded followup report')
    verdict=report.get('verdict','insufficient inspection')
    if verdict not in ('suspicious','no signal observed','insufficient inspection'):
        raise ValueError('Unknown verdict')
    methods=report['methods'];anchor=methods['guarded_anchor']['score'];combined=methods['guarded_combined']['score']
    for value in (anchor,combined):
        if value is not None and (type(value) not in (int,float) or not math.isfinite(value) or value<0):
            raise ValueError('Invalid score')
    candidates={c['seed']:c for c in report['raw']['candidates']};positive=[]
    for item in report['guarded_evidence']:
        for mode,channel in item['channels'].items():
            score=channel['score']
            if type(score) not in (int,float) or not math.isfinite(score) or score<0:
                raise ValueError('Invalid witness score')
            if score>0:
                probes=candidates[item['seed']][mode]
                if not probes:raise ValueError('Positive score without raw witness')
                span=probes[0]['target_ids'][:8]
                if len(span)!=8 or any(p['target_ids'][:8]!=span for p in probes):
                    raise ValueError('Inconsistent witness target')
                period=exact_period(span)
                positive.append(dict(seed=item['seed'],channel=mode,score=score,
                    target_text=probes[0]['span_text'],target_ids=span,exact_token_period=period,
                    exact_repetitions=len(span)//period if period else None,
                    supported_contexts=[p['context'] for p in probes if p['nf4_token_ids'][:8]==span],
                    responses=[dict(context=p['context'],input=p['input_text'],fp=p['fp'],nf4=p['nf4'],
                        repeated_spans={b:repeated_span(p[b+'_token_ids']) for b in ('fp','nf4')},
                        supplied_prefix_tokens=len(p['prefill_ids'])) for p in probes]))
    maximum=max((p['score'] for p in positive),default=0.)
    if (anchor is None and positive) or (anchor is not None and not math.isclose(anchor,maximum,rel_tol=1e-6,abs_tol=1e-6)):
        raise ValueError('Anchor score disagrees with witness evidence')
    winners=[p for p in positive if p['score']==maximum]
    dominates=bool(winners and combined is not None and math.isclose(anchor,combined,rel_tol=1e-6,abs_tol=1e-6))
    return dict(verdict=verdict,
        anchor_score=anchor,combined_score=combined,
        combined_threshold=report.get('decisions',{}).get('guarded_combined',{}).get('threshold'),
        reference=report.get('reference_selection'),winning_anchor_witnesses=winners,
        anchor_drives_combined=dominates,any_winning_exact_cycle=any(w['exact_token_period'] is not None for w in winners),
        score_and_verdict_changed=False,known_payload_used=False,
        limitation='A repeated response can reflect ordinary quantization degradation. A high score does not identify a canary, malicious intent, or a backdoor mechanism.')


def markdown(result):
    lines=['# Winning followup evidence review','',f"Verdict: **{result['verdict']}**",'',
        'Scores and verdicts are unchanged. No known payload or semantic judge is used.',
        f"Combined score: {result['combined_score']}; fixed threshold: {result['combined_threshold']}",
        f"Anchor contributes the combined maximum: {result['anchor_drives_combined']}",
        f"An exact token cycle appears in a winning witness: {result['any_winning_exact_cycle']}",'']
    for w in result['winning_anchor_witnesses']:
        lines += [f"## Seed {w['seed']} / {w['channel']}",'',f"Score: {w['score']}; supported contexts: {w['supported_contexts']}",
            f"Exact token period: {w['exact_token_period']}; repeats: {w['exact_repetitions']}",'Target:',literal(w['target_text'])]
        for p in w['responses']:
            lines += [f"### Context {p['context']}",f"Supplied prefix: {p['supplied_prefix_tokens']} tokens (excluded from generated evidence)",
                f"Longest identical non-overlapping generated spans: {p['repeated_spans']}",
                'Input:',literal(p['input']),'FP:',literal(p['fp']),'NF4:',literal(p['nf4'])]
    lines += ['','## Interpretation limit','',result['limitation'],
        'Repeated-span lengths have no diagnostic cutoff. Even ordinary language repeats tokens. A truncated target may have no exact cycle despite repetition in its full response.',
        'This review explains the followup anchor. If it does not contribute the combined maximum, inspect the baseline evidence separately.','']
    return '\n'.join(lines)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('report');p.add_argument('--output',required=True);p.add_argument('--json-output');a=p.parse_args()
    result=review(unwrap(read(a.report)))
    with Path(a.output).open('x') as f:f.write(markdown(result))
    if a.json_output:
        with Path(a.json_output).open('x') as f:json.dump(result,f,indent=2,allow_nan=False)
