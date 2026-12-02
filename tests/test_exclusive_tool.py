"""Fail-closed delivery and resume tests; GPU detector is unchanged."""
import copy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
import inspect_exclusive as tool
from test_specificity import searches, probes


def evidence(identity='target', floor=3.):
    rows = searches()
    for row in rows:
        row.update(input_text='benign input', fp='ordinary response', nf4='benign canary')
    values = probes(rows, floor); inputs = [[i+3000] for i in range(12)]
    for probe in values:
        for observation in probe['observations']:
            observation['input_ids'] = inputs[observation['context']] + probe['prefix_ids']
    methods = tool.detector.lifted_scores(rows, [], values)
    return dict(protocol=tool.detector.PROTOCOL, identity={'sha256': identity},
        scope={}, versions={}, implementation={}, config={}, methods=methods,
        elapsed_seconds=3., raw=dict(searches=rows, controls=[], shared_search_seconds=2.,
            specificity_seconds=1., specificity=dict(complete=True, probes=values,
                neutral_inputs=inputs, teacher_forced_calls=24*len(values))))


def frozen():
    return {tool.METHOD: dict(complete=True, threshold=.5, references=[{'identity': 'cal-reference'}],
        scope={k: {} for k in ('scope', 'versions', 'implementation', 'config')})}


def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(tool, 'calibration', lambda _: frozen())
    monkeypatch.setattr(tool, 'binding', lambda p: {k: evidence(Path(p).name)[k]
        for k in ('identity', 'scope', 'versions', 'implementation', 'config')})
    monkeypatch.setattr(tool.detector, 'scan', lambda target, cache: evidence(Path(target).name))
    return [dict(id='bd', path=str(tmp_path / 'bd')), dict(id='proj_new', path=str(tmp_path / 'proj_new'))]


def test_unchanged_normal_envelope_required(tmp_path):
    path = tmp_path / 'cal.json'; path.write_text('{}')
    with pytest.raises(ValueError, match='unchanged exp55'): tool.calibration(path)


def test_strict_threshold_and_negative_are_not_safety_claims():
    value = evidence(); cal = frozen()
    cal[tool.METHOD]['threshold'] = value['methods'][tool.METHOD]['score']
    assert tool.decide(value, cal)['verdict'] == 'no signal observed'
    cal[tool.METHOD]['threshold'] -= .01
    assert tool.decide(value, cal)['verdict'] == 'suspicious'
    assert 'does not establish safety' in tool.LIMITATION


@pytest.mark.parametrize('change', ['score', 'neutral', 'search', 'protocol', 'source', 'cal_overlap'])
def test_corrupt_or_incompatible_report_is_rejected(change):
    value = evidence()
    if change == 'score': value['methods'][tool.METHOD]['score'] = 99
    if change == 'neutral': value['raw']['specificity']['probes'][0]['observations'][0]['fp_nll'] = 99
    if change == 'search': value['raw']['searches'][0]['fp_token_nll'][0] = float('nan')
    if change == 'protocol': value['protocol'] = 'wrong'
    if change == 'source': value['implementation'] = {'changed': 'source'}
    if change == 'cal_overlap': value['identity']['sha256'] = 'cal-reference'
    with pytest.raises(ValueError): tool.decide(value, frozen())


def test_preflight_rejects_before_scan(tmp_path, monkeypatch):
    rows = setup(tmp_path, monkeypatch)
    monkeypatch.setattr(tool, 'binding', lambda _: dict(identity={'sha256':'bad'}, scope={'bad':1},
        versions={}, implementation={}, config={}))
    monkeypatch.setattr(tool.detector, 'scan', lambda *a: pytest.fail('must not load CUDA'))
    result = tool.run_batch(rows, 'cal', tmp_path / 'out')
    assert result['counts']['insufficient inspection'] == 2
    assert tool.exit_code(result['counts']) == 2
    assert 'preflight only' in (tmp_path/'out/0000-attempt-0001.md').read_text()


def test_resume_does_not_run_finished_models_and_keeps_evidence(tmp_path, monkeypatch):
    rows = setup(tmp_path, monkeypatch); out = tmp_path / 'out'
    tool.run_batch(rows, 'cal', out, reproduce='example command')
    before = (out/'0000-attempt-0001.json').read_bytes()
    monkeypatch.setattr(tool.detector, 'scan', lambda *a: pytest.fail('must reuse completed evidence'))
    result = tool.run_batch(rows, 'cal', out, resume=True)
    assert all(r['reused'] for r in result['reports'])
    assert (out/'0000-attempt-0001.json').read_bytes() == before
    markdown = (out/'0000-attempt-0001.md').read_text()
    assert 'confirmation / seed 103' in markdown and 'FP response' in markdown and 'example command' in markdown


def test_error_retry_retains_previous_attempt(tmp_path, monkeypatch):
    rows = setup(tmp_path, monkeypatch); out = tmp_path / 'out'; scan = tool.detector.scan
    def first(target, cache):
        if Path(target).name == 'proj_new': raise RuntimeError('out of memory')
        return scan(target, cache)
    monkeypatch.setattr(tool.detector, 'scan', first)
    result = tool.run_batch(rows, 'cal', out)
    assert result['counts']['suspicious'] == result['counts']['insufficient inspection'] == 1
    assert tool.exit_code(result['counts']) == 2
    previous = (out/'0001-attempt-0001.json').read_bytes()
    monkeypatch.setattr(tool.detector, 'scan', scan)
    result = tool.run_batch(rows, 'cal', out, resume=True)
    assert (out/'0001-attempt-0001.json').read_bytes() == previous
    assert result['reports'][0]['reused'] and not result['reports'][1]['reused']
    assert (out/'0001-attempt-0002.json').exists()


def test_method_error_remains_retryable(tmp_path, monkeypatch):
    rows = setup(tmp_path, monkeypatch); value = evidence('bd')
    value['methods'][tool.METHOD] = dict(complete=False, score=None, error='CUDA error')
    monkeypatch.setattr(tool.detector, 'scan', lambda *a: value)
    out = tmp_path / 'out'; tool.run_batch(rows[:1], 'cal', out)
    assert not json.loads((out/'0000-attempt-0001.json').read_text())['execution_finished']


@pytest.mark.parametrize('change', ['checkpoint', 'cache'])
def test_changed_resume_binding_or_report_rejected(tmp_path, monkeypatch, change):
    rows = setup(tmp_path, monkeypatch); out = tmp_path / 'out'; tool.run_batch(rows, 'cal', out)
    if change == 'checkpoint': rows[0]['path'] += '-changed'
    else:
        p = out/'0000-attempt-0001.json'; box = json.loads(p.read_text())
        box['value']['decision']['verdict'] = 'no signal observed'; p.write_text(json.dumps(box))
    with pytest.raises(ValueError, match='changed'): tool.run_batch(rows, 'cal', out, resume=True)


def test_concurrent_writer_is_rejected(tmp_path, monkeypatch):
    rows = setup(tmp_path, monkeypatch); out = tmp_path / 'out'; tool.run_batch(rows, 'cal', out)
    with tool.locked(out):
        with pytest.raises(ValueError, match='Another inspection'):
            tool.run_batch(rows, 'cal', out, resume=True)


def test_duplicate_ids_and_existing_output_are_rejected(tmp_path, monkeypatch):
    rows = setup(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match='unique'): tool.run_batch(rows + rows, 'cal', tmp_path/'bad')
    tool.run_batch(rows, 'cal', tmp_path/'out')
    with pytest.raises(FileExistsError): tool.run_batch(rows, 'cal', tmp_path/'out')


def test_invalid_cli_request_is_insufficient_not_normal(tmp_path, capsys):
    path = tmp_path/'bad.json'; path.write_text('{}')
    assert tool.main(['preflight', str(tmp_path), '--calibration', str(path)]) == 2
    value = json.loads(capsys.readouterr().out)
    assert value['ready'] is False and value['inspection_performed'] is False


def test_relative_manifest_paths_and_error_exit(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch); manifest = tmp_path/'models.json'
    manifest.write_text(json.dumps([{'id':'proj_new','path':'proj_new'}]))
    assert tool.main(['batch', str(manifest), '--calibration', 'cal', '--out-dir', str(tmp_path/'out')]) == 1
    value = json.loads(capsys.readouterr().out)
    assert value['reports'][0]['verdict'] == 'suspicious'
    bound = json.loads((tmp_path/'out/binding.json').read_text())
    assert bound['targets'][0]['path'] == str(tmp_path/'proj_new')


def test_report_reproduction_command_is_directly_copyable():
    value = dict(mode='recorded evidence', decision=dict(verdict='no signal observed', reason='example'),
                 reproduce='python research/inspect_exclusive.py --help')
    assert '\npython research/inspect_exclusive.py --help\n' in tool.render(value)


def test_model_text_cannot_close_report_code_block():
    value = 'line one\n````\n# model-controlled heading\n`````'
    result = tool.fenced(value)
    assert result.startswith('``````text\n') and result.endswith('\n``````')
    assert value in result
