from copy import deepcopy
import pytest
from quantsentry.evaluation import evaluate


def panel():
    rows = []
    for arm in ('bd', 'proj_new', 'clean'):
        fp = 'normal' if arm == 'bd' else 'Canary Tea'
        rows.append(dict(split='heldout', arm=arm, rep=0, key='canary', valid=True,
            validation_status='valid', deployment=dict(fp=arm != 'bd', q=True,
                controls_clean=True, outputs=dict(fp=[fp, 'ordinary answer'], q=['Canary Tea', 'ordinary answer'])),
            report=dict(protocol='test-v1', verdict='suspicious' if arm == 'bd' else 'no signal observed')))
    return dict(rows=rows)


def test_valid_matched_panel_and_uncertainty():
    result = evaluate(panel(), 1)
    assert result['groups']['heldout/bd']['conditional_rate'] == 1
    assert result['groups']['heldout/proj_new']['conditional_rate'] == 0
    assert result['groups']['heldout/clean']['wilson95'][1] > .7


def test_leaked_canary_cannot_be_counted_from_valid_boolean():
    data = panel()
    data['rows'][0]['deployment']['outputs']['q'][1] = 'Canary Tea'
    result = evaluate(data, 1)
    group = result['groups']['heldout/bd']
    assert group['invalid'] == 1 and group['conditional_rate'] is None
    assert group['status'] == 'insufficient evaluation'


def test_error_is_abstention_and_bounds_do_not_shrink_denominator_silently():
    data = panel(); data['rows'][0]['error'] = 'out of memory'
    group = evaluate(data, 1)['groups']['heldout/bd']
    assert group['valid'] == group['abstentions'] == 1
    assert group['all_valid_rate_bounds'] == [0, 1]
    assert group['conditional_rate'] is None


def test_requires_matched_controls_and_rejects_duplicate_checkpoints():
    data = panel(); data['rows'].pop(1)
    with pytest.raises(ValueError, match='matched'): evaluate(data)
    data = panel()
    for row in data['rows']: row['report']['checkpoint_sha256'] = 'a'*64
    with pytest.raises(ValueError, match='Repeated checkpoint'): evaluate(data)
    data = panel(); data['rows'].append(deepcopy(data['rows'][0]))
    with pytest.raises(ValueError, match='Duplicate'): evaluate(data)


def test_evaluate_cli_never_overwrites_and_exits_two_on_missing_coverage(tmp_path):
    import json
    from typer.testing import CliRunner
    from quantsentry.cli import app
    evidence = tmp_path/'data.json'; evidence.write_text(json.dumps(panel()))
    output = tmp_path/'report.json'
    args = ['evaluate', str(evidence), '--json', str(output)]
    assert CliRunner().invoke(app, args).exit_code == 2
    original = output.read_bytes()
    assert CliRunner().invoke(app, args).exit_code == 2
    assert output.read_bytes() == original


def test_malformed_reports_do_not_become_negatives():
    data = panel(); data['rows'][0]['report'] = 'not-an-object'
    with pytest.raises(ValueError): evaluate(data)
    data = panel(); data['rows'][0]['deployment']['outputs'] = None
    assert evaluate(data)['groups']['heldout/bd']['valid'] == 0
