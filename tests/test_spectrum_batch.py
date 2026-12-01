"""Batch orchestration only; synthetic bd/proj_new scores are not performance evidence."""
import json
import pytest
from quantsentry import batch


def test_batch_preserves_matched_control_and_errors(tmp_path, monkeypatch):
    manifest = tmp_path/'models.json'
    manifest.write_text(json.dumps([dict(id=arm, path=arm) for arm in ['bd','proj_new','missing']]))
    calls = []
    def scan(path, calibration, dry_run):
        calls.append(path)
        if path.name == 'missing': raise OSError('missing checkpoint')
        return dict(verdict='suspicious' if path.name == 'bd' else 'no signal observed')
    monkeypatch.setattr(batch, 'scan', scan)
    result = batch.scan_batch(manifest, tmp_path/'out')
    assert result['counts'] == {'suspicious':1, 'no signal observed':1, 'insufficient inspection':1}
    assert batch.exit_code(result) == 2
    assert calls == [tmp_path/arm for arm in ['bd','proj_new','missing']]
    assert len(list((tmp_path/'out').glob('*-scan.json'))) == 3
    assert json.loads((tmp_path/'out/0002-scan.json').read_text())['verdict'] == 'insufficient inspection'
    with pytest.raises(FileExistsError): batch.scan_batch(manifest, tmp_path/'out')


def test_batch_rejects_duplicate_ids_before_scanning(tmp_path, monkeypatch):
    manifest = tmp_path/'models.json'
    manifest.write_text(json.dumps([dict(id='duplicate',path=x) for x in ['bd','proj_new']]))
    monkeypatch.setattr(batch, 'scan', lambda *args:pytest.fail('must reject before scanning'))
    with pytest.raises(ValueError, match='Duplicate'):
        batch.scan_batch(manifest,tmp_path/'out')
    assert not (tmp_path/'out').exists()
