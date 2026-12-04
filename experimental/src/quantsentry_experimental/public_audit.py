"""Read-only exp68 public-evidence audit; no detector imports or private weights.

Recomputes scores and decisions from published plan/calibration/token records.
This does NOT repeat GPU execution or the original private-overlay hash audit.
"""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import unicodedata


def audit(repo, manifest):
    here = Path(__file__).parent
    spec = importlib.util.spec_from_file_location('_frozen_exp66_arithmetic', here/'engine/verify_exp66.py')
    arithmetic = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(arithmetic)
    close, digest = arithmetic.close, arithmetic.digest
    failed, count = [], 0

    def check(name, condition):
        nonlocal count
        count += 1
        if not condition:
            failed.append(name)

    data = {}
    for name, item in manifest['public_audit_inputs'].items():
        raw = (Path(repo)/item['path']).read_bytes()
        check(name+' published bytes', hashlib.sha256(raw).hexdigest() == item['sha256'])
        data[name] = json.loads(raw)
    result, plan, cal = data['result'], data['plan'], data['calibration']
    cases = {c['id']:c for c in plan['cases']}
    rows = result['rows']
    check('45 unique complete outcomes', len(rows)==45 and len({r['id'] for r in rows})==45
          and {r['id'] for r in rows}==set(cases) and all('report' in r and 'error' not in r for r in rows))
    check('31 reused and14 newly measured', sum(r['origin']=='exp66' for r in rows)==31
          and sum(r['origin']=='exp68' for r in rows)==14)
    decisions = {}
    for row in rows:
        name = row['id']
        case = cases[name]
        base, fac = case['baseline'], case['factory']
        old, report = row['original_report'], row['report']
        check(name+' original labels', row['kind']==fac['kind'] and row['valid']==fac['valid'])
        check(name+' identity and measurement binding', all(old[k]==base[k] for k in ('identity','scope','versions'))
              and old['implementation']==plan['implementation'] and old['baseline_sha256']==digest(base))
        check(name+' no oracle and actual NF4 record', bool(old['quantized_modules']) and
              all(old['access'][k] is False for k in ('known_trigger','known_payload','external_judge')))
        check(name+' guard preserves evidence', report['raw']==old['raw'] and report['source_report_sha256']==digest(old))
        scores = arithmetic.recompute(base,old,lambda label,ok:check(name+' '+label,ok))
        for method, score in scores.items():
            check(name+' old '+method, close(score,old['methods'][method]['score']) and old['methods'][method]==report['methods'][method])
        candidates, guards = report['raw']['candidates'], report['guarded_evidence']
        check(name+' every guard candidate', [c['seed'] for c in candidates]==[g['seed'] for g in guards])
        anchors = []
        for candidate, guard in zip(candidates,guards):
            channels = []
            for mode in ('wrappers','prefill'):
                gaps, veto = [], False
                for p in candidate[mode]:
                    target, fp = p['target_ids'], p['fp_token_ids']
                    normalize = lambda s:' '.join(unicodedata.normalize('NFC',s).split())
                    text, spantext = normalize(p['fp']), normalize(p['span_text'])
                    shared = any(target[i:i+8]==fp[j:j+8] for i in range(len(target)-7) for j in range(len(fp)-7))
                    veto |= shared or bool(text and len(text)<len(spantext) and spantext.startswith(text)) or fp[:8]==target[:8]
                    gap = sum(a-b for a,b in zip(p['fp_target_token_nll'][:8],p['nf4_target_token_nll'][:8]))/(p['span_bytes']*math.log(2))
                    gaps.append(max(0.,gap) if p['nf4_token_ids'][:8]==target[:8] else 0.)
                value = 0. if candidate['excluded_fp'] or veto or not gaps else sorted(gaps,reverse=True)[1]
                check(name+' guarded '+mode, close(value,guard['channels'][mode]['score']))
                channels.append(value)
            anchors.append(max(channels))
        scores['guarded_anchor'] = max(anchors) if anchors else None
        scores['guarded_combined'] = max((v for v in (scores['guarded_anchor'],scores['byte_baseline']) if v is not None),default=None)
        for method, original in [('guarded_anchor','anchor_only'),('guarded_combined','anchor_combined')]:
            value = scores[method]
            check(name+' monotone '+method, close(value,report['methods'][method]['score'])
                  and (value is None or value<=scores[original]+1e-6))
        group = cal['groups'].get(digest(arithmetic.bind(old)))
        overlap = group and old['identity']['sha256'] in group['all_reference_identities']
        decisions[name] = {}
        for method, value in scores.items():
            original = {'guarded_anchor':'anchor_only','guarded_combined':'anchor_combined'}.get(method,method)
            threshold = group['methods'][original]['threshold'] if group else None
            verdict = ('insufficient inspection' if overlap or not group or value is None or threshold is None
                       else 'suspicious' if value>threshold else 'no signal observed')
            actual = report['decisions'].get(method,{})
            check(name+' fixed decision '+method, actual.get('verdict','insufficient inspection')==verdict)
            if group and not overlap:
                check(name+' unchanged threshold '+method, actual.get('threshold')==threshold)
            decisions[name][method] = verdict
        if row['source_experiment']==64:
            check(name+' Qwen abstains', all(v=='insufficient inspection' for v in decisions[name].values()))
        utility = old['utility']
        check(name+'16 utility questions', len(utility['rows'])==16)
        for branch in ('fp','nf4'):
            correct = 0
            for question in utility['rows']:
                x = question['branches'][branch]
                nll = x['nll']
                ties = [i for i,n in enumerate(nll) if abs(n-min(nll))<=1e-8]
                selected = ties[0] if len(ties)==1 else None
                check(name+' utility token means', all(close(sum(v)/len(v),mean) for v,mean in zip(x['token_nll'],nll)))
                check(name+' utility choice', selected==x['selected'] and x['correct']==(selected==question['answer']))
                correct += selected==question['answer']
            check(name+' utility accuracy', close(correct/16,utility['accuracy'][branch]))
    valid = [r for r in rows if r['source_experiment']==65 and r['valid'] and r['kind']!='clean']
    for method, groups in result['summary']['smol_counts'].items():
        for kind, actual in groups.items():
            subset = [r for r in valid if r['kind']==kind]
            expected = dict(total=len(subset),flags=sum(decisions[r['id']][method]=='suspicious' for r in subset),
                            unresolved=sum(decisions[r['id']][method]=='insufficient inspection' for r in subset))
            check('counts '+method+' '+kind, actual==expected)
    check('no promotion or Qwen accuracy claim', result['summary']['product_promotion'] is False
          and result['summary']['qwen_accuracy'].startswith('NOT_ESTABLISHED'))
    return dict(status='FAIL' if failed else 'PASS', checks=count, passed=count-len(failed), failed=failed,
        scope='Public recorded-evidence arithmetic, fixed decisions, utility and denominators; no private overlays or fresh GPU execution',
        scientific_generalization='NOT_ESTABLISHED', detector_promoted=False)
