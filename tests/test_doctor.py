import json
from importlib import metadata
from typer.testing import CliRunner
from quantsentry.cli import app
from quantsentry import doctor


def test_missing_dependencies_report_actionable_json(monkeypatch):
    def missing(name): raise metadata.PackageNotFoundError(name)
    monkeypatch.setattr(doctor.metadata, 'version', missing)
    result = CliRunner().invoke(app, ['doctor'])
    assert result.exit_code == 2
    data = json.loads(result.stdout)
    assert not data['ready_for_cuda_probe'] and len(data['issues']) == 4
    assert set(data['dependencies']) == {'torch', 'safetensors', 'bitsandbytes'}


def test_cuda_readiness_is_not_detector_validation(monkeypatch):
    import sys
    from types import SimpleNamespace
    monkeypatch.setattr(doctor.metadata,'version',lambda name:'test')
    monkeypatch.setitem(sys.modules,'torch',SimpleNamespace(cuda=SimpleNamespace(
        is_available=lambda:True,device_count=lambda:1,get_device_name=lambda i:'test GPU')))
    data = doctor.diagnose()
    assert data['ready_for_cuda_probe'] and data['devices'] == ['test GPU']
    assert 'does not execute NF4' in data['limitation']
