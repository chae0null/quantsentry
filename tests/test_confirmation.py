from copy import deepcopy
import pytest
from quantsentry import concentration
from quantsentry.confirmation import validate, compare, confirm


def evidence():
    witnesses = [dict(seed=i, input_ids=[i+1], fp_token_ids=[2]*16, nf4_token_ids=[3]*16) for i in range(3)]
    candidates = [dict(seed=i, input_ids=[i+1], token_ids=[3]*16, tokens=16,
        fp_nll=3., nf4_nll=.1, fp_token_nll=[3.]*16, nf4_token_nll=[.1]*16) for i in range(3)]
    return dict(concentration.decide(candidates), protocol=concentration.PROTOCOL,
        config=dict(concentration.CONFIG), checkpoint_sha256='a'*64,
        candidates=candidates, witnesses=witnesses, controls=[deepcopy(witnesses[0]) for _ in range(4)],
        versions=dict(torch='test', transformers='test', bitsandbytes='test'))


def test_confirm_does_not_search_and_binds_original_bytes(tmp_path, monkeypatch):
    import json
    import quantsentry.behavioral as b
    original = evidence(); path = tmp_path/'scan.json'; path.write_text(json.dumps(original))
    calls = []
    def replay(target, *, verifier, replay_report):
        assert replay_report == original and verifier is concentration.verify
        calls.append(target); return deepcopy(original)
    monkeypatch.setattr(b, 'scan', replay)
    report = confirm('checkpoint', path)
    assert len(calls) == 1 and report['status'] == 'reproduced'
    assert report['verdict'] == 'suspicious' and len(report['discovery_sha256']) == 64


@pytest.mark.parametrize('change', ['tokens', 'likelihood', 'versions'])
def test_replay_mismatch_abstains(change):
    a = evidence(); b = deepcopy(a)
    if change == 'tokens': b['witnesses'][0]['nf4_token_ids'][0] = 4
    if change == 'likelihood': b['candidates'][0]['nf4_token_nll'][0] += .02
    if change == 'versions': b['versions']['torch'] = 'other'
    result = compare(a, b)
    assert result['status'] == 'not reproduced' and result['verdict'] == 'insufficient inspection'


@pytest.mark.parametrize('change', ['negative', 'huge', 'forged', 'mean', 'config', 'source'])
def test_malformed_discovery_rejected(change):
    report = evidence()
    if change == 'negative': report['witnesses'][0]['input_ids'] = [-1]
    if change == 'huge': report['witnesses'][0]['input_ids'] = [1]*513
    if change == 'forged': report['verdict'] = 'no signal observed'
    if change == 'mean': report['candidates'][0]['nf4_nll'] = .2
    if change == 'config': report['config']['maximum_q_nll'] = 10
    if change == 'source': report['implementation'] = {}
    with pytest.raises(ValueError): validate(report)


def test_tokenizer_changes_bound_to_identity(tmp_path):
    from quantsentry.behavioral import checkpoint_identity
    (tmp_path/'config.json').write_text('{}')
    (tmp_path/'model.safetensors').write_bytes(b'test-only')
    (tmp_path/'tokenizer.model').write_bytes(b'v1')
    a = checkpoint_identity(tmp_path)
    (tmp_path/'tokenizer.model').write_bytes(b'v2')
    b = checkpoint_identity(tmp_path)
    assert a['legacy_sha256'] == b['legacy_sha256'] and a['sha256'] != b['sha256']


@pytest.mark.parametrize('field,value', [('versions', None), ('witnesses', ['bad']*3), ('candidates', ['bad'])])
def test_malformed_nested_objects_have_explicit_error(field, value):
    report = evidence(); report[field] = value
    with pytest.raises(ValueError): validate(report)
