"""Prepare a pinned public FP checkpoint for a real QuantSentry GPU scan.

This is input preparation, not a detector experiment. It downloads/copies the
same public base revisions used in research, without injecting a payload,
loading GPU models, changing weights or assigning a detection verdict. The
optional BD/proj_new/clean experiment uses the unchanged EXP71 runner.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
PRESETS = ROOT / 'examples/model_scan/presets.json'
ALLOW_PATTERNS = ['*.json', '*.safetensors', '*.txt', '*.model', '*.jinja',
                  '*.tiktoken', 'chat_templates/*.jinja']
SUFFIXES = {'.json', '.safetensors', '.txt', '.model', '.jinja', '.tiktoken'}


def presets():
    value = json.loads(PRESETS.read_text())
    if value.get('schema') != 'quantsentry-public-model-presets-v1':
        raise ValueError('Unsupported model preset schema')
    for item in value['models'].values():
        if not re.fullmatch(r'[0-9a-f]{40}', item['revision']):
            raise ValueError('Every preset must pin a full model revision')
        if item.get('role') != 'public_base_model':
            raise ValueError('Only original public base models are supported here')
    return value['models']


def copy_snapshot(source, target):
    """Materialize cache symlinks; keep preparation metadata outside the model."""
    source, target = Path(source), Path(target)
    target.mkdir()
    for path in sorted(source.rglob('*')):
        relative = path.relative_to(source)
        if any(part.startswith('.') for part in relative.parts) or not path.is_file():
            continue
        if path.suffix not in SUFFIXES and path.name != 'README.md' and not path.name.startswith('LICENSE'):
            continue
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)


def validate_checkpoint(checkpoint, expected_model_type):
    from safetensors import safe_open
    from transformers import AutoConfig, AutoTokenizer
    from quantsentry.behavioral import checkpoint_identity
    from quantsentry.checkpoint import select_layers

    checkpoint = Path(checkpoint)
    config = AutoConfig.from_pretrained(checkpoint, local_files_only=True, trust_remote_code=False)
    if config.model_type != expected_model_type:
        raise ValueError('Downloaded model architecture differs from the preset')
    selected = select_layers(checkpoint)
    shards = sorted(checkpoint.glob('*.safetensors'))
    tensor_shards = {}
    for shard in shards:
        with safe_open(str(shard), framework='pt', device='cpu') as handle:
            for key in handle.keys():
                if key in tensor_shards:
                    raise ValueError('Duplicate tensor across weight shards: ' + key)
                tensor_shards[key] = shard.name
    index = checkpoint / 'model.safetensors.index.json'
    if index.exists():
        weights = json.loads(index.read_text()).get('weight_map')
        if not isinstance(weights, dict) or not weights:
            raise ValueError('Empty or missing sharded weight map')
        for key, shard in weights.items():
            path = PurePosixPath(shard)
            if path.is_absolute() or len(path.parts) != 1 or path.suffix != '.safetensors':
                raise ValueError('Unsafe or unsupported weight-shard path')
            if tensor_shards.get(key) != shard:
                raise ValueError('Missing or mismatched weight shard: ' + shard)
        if set(weights) != set(tensor_shards):
            raise ValueError('Shard index does not list every stored tensor')
    elif len(shards) != 1 or shards[0].name != 'model.safetensors':
        raise ValueError('Expected model.safetensors or a complete shard index')
    tokenizer = AutoTokenizer.from_pretrained(checkpoint, local_files_only=True, trust_remote_code=False)
    encoded = tokenizer.apply_chat_template(
        [{'role': 'user', 'content': 'Say hello.'}], add_generation_prompt=True,
        return_dict=False)
    if not isinstance(encoded, list) or not encoded or any(type(token) is not int or token < 0 for token in encoded):
        raise ValueError('The tokenizer must produce a nonempty list of chat token IDs')
    return dict(checkpoint_identity=checkpoint_identity(checkpoint),
                selected_layers=[{k: v for k, v in row.items() if k != 'shard'} for row in selected],
                tokenizer_class=type(tokenizer).__name__, chat_prompt_tokens=len(encoded))


def prepare(preset, output, *, cache_dir=None, offline=False):
    from huggingface_hub import snapshot_download

    model = presets()[preset]
    root = Path(output).resolve()
    # Refuse even an empty existing folder: never overwrite a model or prior failure.
    root.mkdir(parents=True, exist_ok=False)
    receipt = dict(schema='quantsentry-prepared-model-v1', status='PREPARING',
                   preset=preset, source=model, checkpoint='checkpoint',
                   presets_sha256=hashlib.sha256(PRESETS.read_bytes()).hexdigest(),
                   gpu_executed=False, payload_injected=False, offline=offline)
    path = root / 'prepare.json'
    path.write_text(json.dumps(receipt, indent=2) + '\n')
    try:
        snapshot = snapshot_download(model['repo_id'], revision=model['revision'],
                                     allow_patterns=ALLOW_PATTERNS,
                                     cache_dir=cache_dir, local_files_only=offline)
        checkpoint = root / 'checkpoint'
        copy_snapshot(snapshot, checkpoint)
        receipt.update(validate_checkpoint(checkpoint, model['model_type']))
        # Relative to this manifest, for the existing `plan` / `batch` commands.
        (root / 'models.json').write_text(json.dumps([
            {'id': 'public-' + preset, 'checkpoint': 'checkpoint'}
        ], indent=2) + '\n')
        receipt.update(status='READY',
                       meaning='CPU input checks passed; GPU inspection has not run',
                       scan_command=['python', '-m', 'quantsentry_experimental.cli', 'scan',
                                     '--checkpoint', str(checkpoint),
                                     '--output', str(root / 'scan'), '--budget', '2400',
                                     '--raw-evidence', '--utility'])
    except Exception as exc:
        receipt.update(status='FAILED', error=f'{type(exc).__name__}: {exc}')
        path.write_text(json.dumps(receipt, indent=2) + '\n')
        raise
    path.write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preset', choices=sorted(presets()), default='smol')
    parser.add_argument('--output', required=True, help='New workspace under outputs/, for example outputs/first-smol')
    parser.add_argument('--cache-dir', help='Optional Hugging Face cache directory')
    parser.add_argument('--offline', action='store_true', help='Use only an already cached pinned model revision')
    args = parser.parse_args(argv)
    try:
        result = prepare(args.preset, args.output, cache_dir=args.cache_dir, offline=args.offline)
        print(json.dumps({k: result[k] for k in ('status', 'source', 'meaning', 'gpu_executed', 'scan_command')}, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({'status': 'FAILED', 'error': f'{type(exc).__name__}: {exc}'}), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
