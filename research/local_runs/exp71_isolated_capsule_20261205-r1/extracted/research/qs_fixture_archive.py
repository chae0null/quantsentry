"""Compact, hash-bound benign fixture overlays; never uses pickle or remote code."""
import hashlib
import json
from pathlib import Path
import shutil


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()


def tensors(path):
    from safetensors.torch import load_file
    result = {}
    for file in sorted(Path(path).glob('*.safetensors')):
        values = load_file(file)
        if result.keys() & values.keys(): raise ValueError('Duplicate tensor names')
        result.update({k:v.float() if v.is_floating_point() else v for k,v in values.items()})
    if not result: raise ValueError('No safetensors weights')
    return result


def archive(trained, base, changed_names, output):
    import torch
    from safetensors.torch import save_file
    trained, base, output = Path(trained), Path(base), Path(output)
    original, current = tensors(base), tensors(trained)
    names = set(changed_names)
    if set(original) != set(current) or not names <= current.keys():
        raise ValueError('Unsupported state dictionary; fixture overlay must preserve every tensor')
    for name in original.keys()-names:
        if not torch.equal(original[name], current[name]):
            raise ValueError('Unexpected modification outside declared trainable weights: '+name)
    output.mkdir(parents=True, exist_ok=False)
    save_file({k:current[k].contiguous() for k in sorted(names)}, output/'delta.safetensors', metadata={'format':'pt'})
    aux = {}
    files = set(trained.iterdir()) | set(trained.glob('chat_templates/*.jinja'))
    for file in sorted(files):
        if file.is_file() and file.suffix in {'.json','.txt','.model','.tiktoken','.jinja'}:
            if file.name.endswith('.safetensors.index.json'): raise ValueError('Expected one-shard trained checkpoint')
            name=str(file.relative_to(trained));destination=output/name
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(file,destination);aux[name]=digest(file)
    metadata = dict(schema='qs-fixture-overlay-v1', base=str(base.resolve()),
        base_files={f.name:digest(f) for f in sorted(base.glob('*.safetensors'))},
        delta_sha256=digest(output/'delta.safetensors'), changed_names=sorted(names), auxiliary=aux)
    metadata['archive_sha256'] = hashlib.sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest()
    (output/'overlay.json').write_text(json.dumps(metadata, indent=2))
    return metadata


def restore(overlay, output, *, base_override=None):
    from safetensors.torch import load_file, save_file
    overlay, output = Path(overlay), Path(output)
    metadata = json.loads((overlay/'overlay.json').read_text())
    expected = metadata.pop('archive_sha256')
    if hashlib.sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest() != expected:
        raise ValueError('Overlay metadata changed')
    if metadata['schema'] != 'qs-fixture-overlay-v1': raise ValueError('Unknown overlay schema')
    base = Path(base_override) if base_override is not None else Path(metadata['base'])
    for name, sha in metadata['base_files'].items():
        if Path(name).name != name or digest(base/name) != sha: raise ValueError('Base checkpoint changed')
    if digest(overlay/'delta.safetensors') != metadata['delta_sha256']:
        raise ValueError('Fixture delta changed')
    for name, sha in metadata['auxiliary'].items():
        relative=Path(name)
        if relative.is_absolute() or '..' in relative.parts or digest(overlay/name) != sha:
            raise ValueError('Tokenizer/config changed')
    state = tensors(base); changed = load_file(overlay/'delta.safetensors')
    if sorted(changed) != metadata['changed_names']: raise ValueError('Wrong delta tensor coverage')
    for name, value in changed.items():
        if value.shape != state[name].shape or value.dtype != state[name].dtype:
            raise ValueError('Delta shape/dtype mismatch')
        state[name] = value
    output.mkdir(parents=True, exist_ok=False)
    save_file({k:v.contiguous() for k,v in sorted(state.items())}, output/'model.safetensors', metadata={'format':'pt'})
    for name in metadata['auxiliary']:
        destination=output/name;destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(overlay/name,destination)
    return expected
