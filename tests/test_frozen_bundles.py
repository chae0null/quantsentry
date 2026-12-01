import importlib.util
from pathlib import Path
import pytest


@pytest.mark.parametrize('number,kind',[(41,'contrastive'),(42,'prefix'),(43,'refined'),(44,'concentration'),(45,'replay_pool')])
def test_completed_bundle_cannot_be_overwritten(tmp_path,monkeypatch,number,kind):
    source=Path(__file__).parents[1]/f'research/build_exp{number}.py'
    spec=importlib.util.spec_from_file_location('builder',source)
    builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
    monkeypatch.setattr(builder,'__file__',str(tmp_path/f'research/build_exp{number}.py'))
    destination=tmp_path/f'research/kaggle_runs/exp{number}_{kind}_cuda_20261201'
    destination.mkdir(parents=True)
    original=destination/f'run_exp{number}.py';original.write_text('frozen experiment source')
    with pytest.raises(FileExistsError):builder.main()
    assert original.read_text()=='frozen experiment source'
