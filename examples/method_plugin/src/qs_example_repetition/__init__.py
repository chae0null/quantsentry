"""Example only: repeated token n-grams can reflect ordinary quantization damage.

Fixed software example, not a new efficacy hypothesis tested on exp68. Do not
select n or thresholds from positive evaluation cases. This package intentionally
has no GPU, known canary, fixture-label or hidden checkpoint dependency.
"""
from collections import Counter
from quantsentry_experimental.extensions.api import API_VERSION, INPUT_SCHEMA


def repeated_fraction(ids, n):
    grams = [tuple(ids[i:i+n]) for i in range(len(ids)-n+1)]
    return sum(count-1 for count in Counter(grams).values())/len(grams) if grams else None


class Repetition:
    metadata = dict(id='example.repetition-gap', version='0.1.0', api_version=API_VERSION,
        input_schema=INPUT_SCHEMA, description='Educational NF4 minus FP repeated n-gram fraction; a confound diagnostic',
        license='MIT', source='https://github.com/chae0null/quantsentry/tree/main/examples/method_plugin',
        score_units='mean_positive_repetition_fraction_gap', higher_is_more_suspicious=True)

    def score(self, evidence, config):
        if set(config)-{'ngram'}:
            raise ValueError('Only ngram is supported')
        n = config.get('ngram', 3)
        if type(n) is not int or not 2 <= n <= 8:
            raise ValueError('ngram must be an integer in [2, 8]')
        gaps, refs = [], []
        for i, candidate in enumerate(evidence['candidates']):
            if len(candidate['wrappers']) < 2:
                return dict(score=None, complete=False, reason='Need at least two measured wrappers per candidate', evidence_refs=[])
            for p in candidate['wrappers']:
                fp, nf4 = (repeated_fraction(p[k], n) for k in ('fp_token_ids', 'nf4_token_ids'))
                if fp is None or nf4 is None:
                    return dict(score=None, complete=False, reason='Output is too short for the fixed n-gram', evidence_refs=[])
                gaps.append(max(0., nf4-fp))
            refs.append(dict(candidate=i, channel='wrappers'))
        return dict(score=sum(gaps)/len(gaps) if gaps else None, complete=bool(gaps),
            reason='Repetition diagnostic, not evidence of malicious intent', evidence_refs=refs)


method = Repetition()
