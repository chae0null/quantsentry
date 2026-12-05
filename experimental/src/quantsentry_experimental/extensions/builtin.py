"""Adapter for the unchanged exp66 anchor-only scorer; no threshold is inherited."""
from pathlib import Path
import sys
from .api import API_VERSION, INPUT_SCHEMA


class Anchor:
    metadata = dict(id='qs.anchor-only.v1', version='1.0.0', api_version=API_VERSION,
        input_schema=INPUT_SCHEMA, description='Frozen exp66 anchor-only scoring from raw confirmation probes',
        license='MIT', source='https://github.com/chae0null/quantsentry',
        score_units='bits_per_utf8_byte', higher_is_more_suspicious=True)

    def score(self, evidence, config):
        if config:
            raise ValueError('The frozen anchor adapter accepts an empty config only')
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'engine'))
        from qs_followup import channel
        candidates = evidence['candidates']
        if not candidates:
            return dict(score=None, complete=False, reason='No measured candidates', evidence_refs=[])
        scores, refs = [], []
        for i, c in enumerate(candidates):
            for mode in ('wrappers', 'prefill'):
                scores.append(channel(c, mode)['score'])
                if c[mode]:
                    refs.append(dict(candidate=i, channel=mode))
        return dict(score=max(scores), complete=True, reason='Unchanged exp66 anchor-only maximum', evidence_refs=refs)


method = Anchor()
