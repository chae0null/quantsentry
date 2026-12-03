"""A shifted or shortened FP response must remain visible to a reviewer."""
import copy
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
from qs_followup_evidence import overlap, review


def test_displaced_and_truncated_matches_are_visible_without_a_new_threshold():
    target = list(range(10, 24))
    shifted = overlap([target[0], 99] + target[1:], target)
    assert shifted['prefix_tokens'] == 1
    assert shifted['longest_shared_tokens'] == 13
    assert shifted['generated_start'] == 2 and shifted['target_start'] == 1
    shortened = overlap(target[:7], target)
    assert shortened['prefix_tokens'] == shortened['longest_shared_tokens'] == 7
    assert overlap([], target)['longest_shared_tokens'] == 0


def test_review_uses_only_generated_tokens_and_never_mutates_verdict():
    target = list(range(10, 24))
    value = dict(verdict='insufficient inspection', methods={'anchor_only': {'score': .1}},
                 raw={'candidates': [dict(seed=0, wrappers=[], prefill=[dict(context=0,
                     prefill_ids=[1, 2], target_ids=target, fp_token_ids=target[:7], nf4_token_ids=target)])]})
    original = copy.deepcopy(value)
    result = review(value)
    assert result['changes_verdict'] is False and value == original
    row = result['rows'][0]
    assert row['provided_prefix_tokens'] == 2
    assert row['nf4']['prefix_tokens'] == 14
    assert row['fp']['prefix_tokens'] == 7
