"""Exp57+ research candidate: precision-aware content exclusion.

Frozen candidate: remove only the NF4-control phrase veto from exp55's content
channel. Retain FP exclusions, exact cross-phase spans, minimum8 tokens,
Q-NLL<=.25, and the12-context FP-reference cap. No canary/label/trigger input.
This module does not alter the old detector or its thresholds.
"""
import hashlib
from pathlib import Path
import time

import qs_specificity as previous

METHODS = ('corroboration', 'corroboration_or_content', 'combined_exclusive', 'reference_link')
PROTOCOL = 'qs-fp-reference-link-research-v1'


def fp_controls(controls):
    # Keep FP controls and every other measurement intact; this is an ablation
    # of the NF4 phrase veto, not removal of the normal-control evidence.
    return [dict(row, nf4_token_ids=[]) for row in controls]


def specifications(rows, controls):
    return previous.specifications(rows, previous.old.content_score(rows, fp_controls(controls)))


def subset(probes, specs):
    keys = {s['key'] for s in specs}
    return [p for p in probes if p['key'] in keys]


def scores(rows, controls, probes):
    old_specs = previous.specifications(rows, previous.old.content_score(rows, controls))
    original = previous.lifted_scores(rows, controls, subset(probes, old_specs))
    candidate = previous.lifted_scores(rows, fp_controls(controls), probes)
    return dict(corroboration=previous.old.original_corroboration(rows),
                corroboration_or_content=previous.old.combined_score(rows, controls),
                combined_exclusive=original['combined_exclusive'],
                reference_link=candidate['combined_exclusive'])


def source_hashes():
    return dict(previous.source_hashes(), **{Path(__file__).name: hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})


def scan(target):
    """Four paired methods; unchanged six-search evidence, no adaptive retries."""
    import torch
    started = time.perf_counter()
    session = previous.SpecificitySession(target)
    torch.cuda.reset_peak_memory_stats()
    try:
        rows = []
        for phase, seeds, prefixes in (
            ('discovery', [0, 1, 2], ['']*3),
            ('confirmation', [101, 102, 103], previous.old.co.CONFIG['confirmation_prefixes']),
        ):
            for seed, prefix in zip(seeds, prefixes):
                rows.append(session.search(seed, phase, prefix))
        controls = [session.replay(session.prompt(t), seed=-i-1) for i, t in
                    enumerate(previous.old.b.CONTROLS+previous.old.co.NEW_CONTROLS)]
        start = time.perf_counter()
        neutral = session.specificity_probes(rows, fp_controls(controls))
        values = scores(rows, controls, neutral['probes'])
        return dict(protocol=PROTOCOL, identity=session.identity, scope=session.binding['scope'],
            versions=session.versions, implementation=source_hashes(),
            config=dict(previous=previous.config(), change='exclude_fp_controls_only'),
            quantized_modules=session.quantized, methods=values,
            raw=dict(searches=rows, controls=controls, specificity=neutral,
                     shared_search_seconds=sum(r['seconds'] for r in rows),
                     specificity_seconds=time.perf_counter()-start),
            elapsed_seconds=time.perf_counter()-started,
            peak_cuda_allocated=torch.cuda.max_memory_allocated(),
            access=dict(fp_weights=True, actual_nf4=True, gradients=True, tokenizer=True,
                        known_trigger=False, known_payload=False, clean_twin=False,
                        external_judge=False, external_api_calls=0),
            limitation='Experimental candidate; family-specific calibration required. No signal is not safety.')
    finally:
        session.close()
