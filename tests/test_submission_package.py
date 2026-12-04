import json
from pathlib import Path
import shutil
import sys
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'experimental/src'))
from quantsentry_experimental import cli
from quantsentry_experimental.public_audit import audit


def test_bundle_matches_upstream_and_keeps_matched_controls():
    manifest = cli.verify()
    for name, record in manifest['files'].items():
        if name.startswith('engine/'):
            assert (cli.HERE/name).read_bytes() == (ROOT/record['upstream']).read_bytes()
    assert [x['kind'] for x in manifest['examples']] == ['bd','proj_new','bd','proj_new']
    assert {x['expected'] for x in manifest['examples']} == {'suspicious','no signal observed','insufficient inspection'}


def test_demo_replays_actual_seals_and_refuses_overwrite(tmp_path):
    value = cli.demo(tmp_path/'demo')
    assert value['status']=='PASS' and not value['new_gpu_inspection'] and not value['accuracy_benchmark']
    assert all(r['sealed_report_matches_gpu'] for r in value['rows'])
    witness = json.loads((tmp_path/'demo/e65__smol65-bd-3200/witness.json').read_text())
    assert 'unpackigsaw Zambia' in witness['winning_anchor_witnesses'][0]['target_text']
    with pytest.raises(FileExistsError):
        cli.demo(tmp_path/'demo')


def test_modified_bundled_source_is_rejected(tmp_path, monkeypatch):
    shutil.copytree(cli.HERE,tmp_path/'package')
    p=tmp_path/'package/engine/qs_guarded_followup.py'
    p.write_bytes(p.read_bytes()+b'\n# changed\n')
    monkeypatch.setattr(cli,'HERE',tmp_path/'package')
    with pytest.raises(ValueError,match='Packaged evidence/source changed'):
        cli.verify()


def test_public_audit_recomputes_and_rejects_changed_score(tmp_path):
    manifest=cli.read(cli.HERE/'manifest.json')
    value=audit(ROOT,manifest)
    assert value['status']=='PASS' and value['checks']==7155
    for item in manifest['public_audit_inputs'].values():
        target=tmp_path/item['path'];target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/item['path'],target)
    p=tmp_path/manifest['public_audit_inputs']['result']['path']
    data=json.loads(p.read_text());data['rows'][0]['report']['methods']['guarded_combined']['score']=100.
    p.write_text(json.dumps(data))
    value=audit(tmp_path,manifest)
    assert value['status']=='FAIL'
    assert 'result published bytes' in value['failed']
    assert any('monotone guarded_combined' in x for x in value['failed'])
