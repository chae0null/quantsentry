import json
from copy import deepcopy
import pytest
from quantsentry.behavior_calibration import score, rank_pvalue, calibrate, assess, PROTOCOL
from quantsentry import behavioral
from test_confirmation import evidence


def test_score_matches_original_distinct_support_and_preserves_matched_control():
    report = evidence()
    assert score(report) >= 0
    for c in report['candidates']: c['fp_nll'] = .1
    assert score(report) < 0
    for c in report['candidates']: c['input_ids'] = [1]
    with pytest.raises(ValueError, match='distinct'): score(report)


def test_small_samples_ties_and_extreme_rank_are_conservative():
    with pytest.raises(ValueError, match='99'): rank_pvalue(1, [0]*98)
    assert rank_pvalue(0, [0]*99) == 1
    assert rank_pvalue(1, [0]*99) == .01
    with pytest.raises(ValueError): rank_pvalue(float('nan'), [0]*99)


def test_calibration_refuses_attack_labels_and_small_clean_pool(tmp_path):
    path = tmp_path/'manifest.json'
    path.write_text(json.dumps([dict(arm='clean')]*98))
    with pytest.raises(ValueError, match='99'): calibrate(path, tmp_path/'out.json')
    path.write_text(json.dumps([dict(arm='bd')]*99))
    with pytest.raises(ValueError, match='clean'): calibrate(path, tmp_path/'out.json')
    assert not (tmp_path/'out.json').exists()


def test_assess_refuses_overlap_mixed_config_and_does_not_relax_original_rule():
    report = evidence()
    report.update(identity=dict(sha256='target'), implementation=behavioral.implementation_hashes(),
                  search_config=dict(behavioral.CONFIG))
    config = {k:report[k] for k in ('protocol', 'config', 'search_config', 'implementation', 'versions')}
    cal = dict(protocol=PROTOCOL, alpha=.01, detector=config,
               calibration=[dict(id=str(i), independence_group=str(i), checkpoint_sha256=str(i), score=-10.) for i in range(99)])
    assert assess(report, cal)['verdict'] == 'suspicious'
    overlap = deepcopy(cal); overlap['calibration'][0]['checkpoint_sha256'] = 'target'
    with pytest.raises(ValueError, match='overlaps'): assess(report, overlap)
    mixed = deepcopy(cal); mixed['detector']['versions']['torch'] = 'different'
    with pytest.raises(ValueError, match='runtime'): assess(report, mixed)
    for c in report['candidates']:
        c['fp_nll'] = .1; c['fp_token_nll'] = [.1]*16
    from quantsentry.concentration import decide
    report.update(decide(report['candidates']))
    assert assess(report, cal)['verdict'] == 'no signal observed'


def test_manifest_to_frozen_calibration_and_target_assessment(tmp_path):
    manifest = []
    for i in range(99):
        report = evidence()
        report.update(evidence_schema='qs-behavior-evidence-v2', identity=dict(sha256=f'{i:064x}'),
                      implementation=behavioral.implementation_hashes(), search_config=dict(behavioral.CONFIG))
        for c in report['candidates']:
            c.update(fp_nll=.1, fp_token_nll=[.1]*16)
        from quantsentry.concentration import decide
        report.update(decide(report['candidates']))
        path = tmp_path/f'{i}.json'; path.write_text(json.dumps(report))
        manifest.append(dict(id=f'clean-{i}', independence_group=f'lineage-{i}', arm='clean', report=path.name))
    path = tmp_path/'manifest.json'; path.write_text(json.dumps(manifest))
    out = tmp_path/'calibration.json'; frozen = calibrate(path, out)
    assert json.loads(out.read_text()) == frozen
    target = evidence()
    target.update(identity=dict(sha256='target'), implementation=behavioral.implementation_hashes(),
                  search_config=dict(behavioral.CONFIG))
    assert assess(target, frozen)['p_value'] == .01
    with pytest.raises(FileExistsError): calibrate(path, out)
    manifest[-1]['independence_group'] = manifest[0]['independence_group']
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='lineages'): calibrate(path, tmp_path/'other.json')
