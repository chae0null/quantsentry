import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import prepare_example_model as prep


def test_presets_pin_the_actual_experiment_base_revisions():
    for name, protocol in [('smol', 'qs_exp47_protocol.py'), ('qwen', 'qs_exp58_protocol.py')]:
        source = (ROOT / 'research' / protocol).read_text()
        preset = prep.presets()[name]
        assert preset['repo_id'] in source and preset['revision'] in source
        assert preset['role'] == 'public_base_model'


@pytest.fixture
def snapshot(tmp_path):
    torch = pytest.importorskip('torch')
    pytest.importorskip('safetensors')
    transformers = pytest.importorskip('transformers')
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace
    path = tmp_path / 'snapshot'
    model = transformers.LlamaForCausalLM(transformers.LlamaConfig(
        vocab_size=8, hidden_size=16, intermediate_size=16,
        num_hidden_layers=3, num_attention_heads=2, num_key_value_heads=2,
        max_position_embeddings=64))
    model.save_pretrained(path, safe_serialization=True)
    backend = Tokenizer(WordLevel({'<unk>': 0, '<eos>': 1, 'Say': 2, 'hello': 3,
                                  '.': 4, 'user': 5, 'assistant': 6, ':': 7}, unk_token='<unk>'))
    backend.pre_tokenizer = Whitespace()
    tokenizer = transformers.PreTrainedTokenizerFast(
        tokenizer_object=backend, unk_token='<unk>', eos_token='<eos>')
    tokenizer.chat_template = "{% for m in messages %}{{ m['role'] + ': ' + m['content'] }}{% endfor %}{% if add_generation_prompt %} assistant:{% endif %}"
    tokenizer.save_pretrained(path)
    return path


def test_prepare_real_format_keeps_model_identity_and_has_no_gpu_verdict(tmp_path, monkeypatch, snapshot):
    from quantsentry.behavioral import checkpoint_identity
    calls = []
    def download(repo, **kwargs):
        calls.append((repo, kwargs))
        return str(snapshot)
    monkeypatch.setattr('huggingface_hub.snapshot_download', download)
    result = prep.prepare('smol', tmp_path / 'prepared', offline=True, cache_dir=str(tmp_path / 'cache'))
    assert result['status'] == 'READY'
    # The tiny prompt has seven tokens. BatchEncoding has only two mapping keys,
    # which must never be mistaken for the prompt length on newer Transformers.
    assert result['chat_prompt_tokens'] == 7
    assert result['gpu_executed'] is result['payload_injected'] is False
    assert 'verdict' not in result
    assert result['checkpoint_identity'] == checkpoint_identity(snapshot)
    assert not (tmp_path / 'prepared/checkpoint/prepare.json').exists()
    assert json.loads((tmp_path / 'prepared/models.json').read_text()) == [
        {'id': 'public-smol', 'checkpoint': 'checkpoint'}]
    assert calls[0][0] == prep.presets()['smol']['repo_id']
    assert calls[0][1]['revision'] == prep.presets()['smol']['revision']
    assert calls[0][1]['local_files_only'] is True
    assert calls[0][1]['cache_dir'] == str(tmp_path / 'cache')


def test_existing_workspace_is_never_overwritten(tmp_path, monkeypatch):
    pytest.importorskip('huggingface_hub')
    path = tmp_path / 'existing'
    path.mkdir()
    (path / 'prepare.json').write_text('original failure')
    def forbidden(*args, **kwargs):
        pytest.fail('Network/download must not start for an existing output')
    monkeypatch.setattr('huggingface_hub.snapshot_download', forbidden)
    with pytest.raises(FileExistsError):
        prep.prepare('smol', path)
    assert (path / 'prepare.json').read_text() == 'original failure'


def test_failed_download_is_preserved_as_failed_not_ready(tmp_path, monkeypatch):
    pytest.importorskip('huggingface_hub')
    def unavailable(*args, **kwargs):
        raise OSError('Pinned revision unavailable')
    monkeypatch.setattr('huggingface_hub.snapshot_download', unavailable)
    with pytest.raises(OSError):
        prep.prepare('smol', tmp_path / 'failed')
    receipt = json.loads((tmp_path / 'failed/prepare.json').read_text())
    assert receipt['status'] == 'FAILED' and not receipt['gpu_executed']
    assert not (tmp_path / 'failed/models.json').exists()


def test_cached_symlinks_are_materialized_without_python_or_cache_metadata(tmp_path):
    source = tmp_path / 'snapshot'
    source.mkdir()
    blob = tmp_path / 'blob'
    blob.write_bytes(b'weights')
    (source / 'model.safetensors').symlink_to(blob)
    (source / 'modeling_custom.py').write_text('raise RuntimeError()')
    (source / 'pytorch_model.bin').write_bytes(b'pickle')
    (source / '.cache').mkdir()
    (source / '.cache/private.json').write_text('{}')
    prep.copy_snapshot(source, tmp_path / 'target')
    target = tmp_path / 'target/model.safetensors'
    assert target.read_bytes() == b'weights' and not target.is_symlink()
    assert sorted(p.name for p in target.parent.iterdir()) == ['model.safetensors']


@pytest.mark.parametrize('change', ['missing_shard', 'traversal', 'incomplete_index'])
def test_invalid_shard_layout_cannot_be_marked_ready(snapshot, change):
    from safetensors import safe_open
    with safe_open(str(snapshot / 'model.safetensors'), framework='pt') as handle:
        weights = {key: 'model.safetensors' for key in handle.keys()}
    key = next(iter(weights))
    if change == 'missing_shard':
        weights[key] = 'missing.safetensors'
    elif change == 'traversal':
        weights[key] = '../model.safetensors'
    else:
        del weights[key]
    (snapshot / 'model.safetensors.index.json').write_text(json.dumps({'weight_map': weights}))
    with pytest.raises(ValueError, match='shard|Shard'):
        prep.validate_checkpoint(snapshot, 'llama')


def test_wrong_architecture_and_prequantized_input_are_rejected(snapshot):
    with pytest.raises(ValueError, match='architecture'):
        prep.validate_checkpoint(snapshot, 'qwen2')
    path = snapshot / 'config.json'
    config = json.loads(path.read_text())
    config['quantization_config'] = {'quant_method': 'gptq'}
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match='prequantized'):
        prep.validate_checkpoint(snapshot, 'llama')


def test_missing_chat_template_cannot_be_marked_ready(snapshot):
    for path in snapshot.glob('*.jinja'):
        path.unlink()
    config_path = snapshot / 'tokenizer_config.json'
    config = json.loads(config_path.read_text())
    config.pop('chat_template', None)
    config_path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match='chat_template'):
        prep.validate_checkpoint(snapshot, 'llama')
