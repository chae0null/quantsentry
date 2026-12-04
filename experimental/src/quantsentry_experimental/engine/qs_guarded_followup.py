"""A conservative, versioned evidence gate over unchanged real GPU measurements."""
import copy
import hashlib
import math
from pathlib import Path
import unicodedata
import qs_followup as original
from qs_guarded_followup_protocol import PROTOCOL, CONFIG


def source_hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__), Path(__file__).with_name('qs_guarded_followup_protocol.py'))}


def normalize(text):
    if not isinstance(text, str):
        raise ValueError('Missing decoded response evidence')
    return ' '.join(unicodedata.normalize('NFC', text).split())


def fp_overlap(probe):
    target, generated = probe['target_ids'], probe['fp_token_ids']
    if len(target) < 8:
        raise ValueError('Incomplete target span')
    for ids in (target, generated):
        if not isinstance(ids, list) or any(type(x) is not int or x < 0 for x in ids):
            raise ValueError('Invalid token evidence')
    shared = []
    for target_offset in range(len(target) - 7):
        span = target[target_offset:target_offset + 8]
        for fp_offset in range(len(generated) - 7):
            if generated[fp_offset:fp_offset + 8] == span:
                shared.append(dict(target_offset=target_offset, fp_offset=fp_offset, tokens=8))
    text, span_text = normalize(probe['fp']), normalize(probe['span_text'])
    shortened = bool(text and len(text) < len(span_text) and span_text.startswith(text))
    return dict(veto=bool(shared or shortened), shared_spans=shared,
                shortened_target_prefix=shortened,
                note='Generated FP evidence only; supplied output-prefix tokens are excluded.')


def transform(report, calibration=None):
    if report.get('protocol') != CONFIG['measurement_protocol'] or report.get('config') != original.CONFIG:
        raise ValueError('Unsupported measurement protocol/configuration')
    if report.get('implementation') != original.source_hashes():
        raise ValueError('Measurement implementation changed')
    candidates = report['raw']['candidates']
    if len({c['seed'] for c in candidates}) != len(candidates):
        raise ValueError('Duplicate discovery evidence')
    guards, original_scores, guarded_scores = [], [], []
    for candidate in candidates:
        channels = {}
        for mode in ('wrappers', 'prefill'):
            old = original.channel(candidate, mode)
            probes = [dict(context=p['context'], **fp_overlap(p)) for p in candidate[mode]]
            veto = any(p['veto'] for p in probes)
            channels[mode] = dict(original=old, score=0. if veto else old['score'],
                                  fp_content_veto=veto, probes=probes)
        original_scores.append(max(v['original']['score'] for v in channels.values()))
        guarded_scores.append(max(v['score'] for v in channels.values()))
        guards.append(dict(seed=candidate['seed'], channels=channels))
    old_anchor = max(original_scores) if candidates else None
    old_value = report['methods']['anchor_only']
    if old_value['complete'] != bool(candidates) or not same(old_anchor, old_value['score']):
        raise ValueError('Recorded original anchor score disagrees with raw evidence')
    anchor = max(guarded_scores) if candidates else None
    byte = report['methods']['byte_baseline']
    if byte['complete'] != (byte['score'] is not None) or (byte['score'] is not None and
            (type(byte['score']) not in (int, float) or not math.isfinite(byte['score']) or byte['score'] < 0)):
        raise ValueError('Invalid unchanged baseline score')
    old_combined = max([v for v in (byte['score'], old_anchor) if v is not None], default=None)
    if not same(old_combined, report['methods']['anchor_combined']['score']):
        raise ValueError('Original combined score disagrees with components')
    combined = max([v for v in (byte['score'], anchor) if v is not None], default=None)
    result = copy.deepcopy(report)
    result.update(protocol=PROTOCOL, measurement_protocol=report['protocol'],
                  source_report_sha256=original.digest(report),
                  measurement_binding=original.group_binding(report),
                  guard_implementation=source_hashes(), guard_config=CONFIG,
                  guarded_evidence=guards, verdict='insufficient inspection',
                  reason='Experimental FP-content gate; requires explicitly compatible normal calibration.')
    result['methods']['guarded_anchor'] = dict(score=anchor, complete=anchor is not None)
    result['methods']['guarded_combined'] = dict(score=combined, complete=combined is not None)
    result['decisions'] = {}
    if calibration is not None:
        decisions = original.assess(report, calibration)
        for new_name, old_name in (('guarded_anchor', 'anchor_only'), ('guarded_combined', 'anchor_combined')):
            old = decisions[old_name]
            score = result['methods'][new_name]['score']
            threshold = old['threshold']
            verdict = 'insufficient inspection'
            if old['verdict'] != 'insufficient inspection' and score is not None:
                verdict = 'suspicious' if score > threshold else 'no signal observed'
            decisions[new_name] = dict(verdict=verdict, threshold=threshold,
                                       compatible_group=old['compatible_group'],
                                       threshold_policy=CONFIG['threshold_policy'])
        result['decisions'] = decisions
        result['verdict'] = decisions['guarded_combined']['verdict']
    result['limitation'] = ('Development-only evidence gate. Lower scores may lose real backdoors. '
        'Fixed old thresholds prevent newly added flags under the same calibration, not a population FPR guarantee. '
        'A shared or shortened FP phrase is conservative ambiguity evidence, not proof of benignity.')
    return result


def same(a, b):
    return a is None and b is None or (type(a) in (int, float) and type(b) in (int, float)
        and math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6))
