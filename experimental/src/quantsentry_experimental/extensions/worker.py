"""One explicitly selected installed plugin per child process. Not a sandbox."""
import hashlib
from importlib import metadata as packages
import json
from pathlib import Path
import platform
import sys
from .api import ENTRY_POINT_GROUP, digest, metadata, result


def discover():
    return sorted([dict(selector=e.name, target=e.value, distribution=e.dist.metadata['Name'], version=e.dist.version)
                   for e in packages.entry_points(group=ENTRY_POINT_GROUP)], key=lambda e:(e['selector'], e['distribution']))


def resolve(selector):
    from ..cli import HERE, verify
    verify()
    if selector == 'builtin:anchor':
        from .builtin import method
        source = {str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in sorted((HERE/'extensions').glob('*.py'))}
        source['frozen_manifest'] = hashlib.sha256((HERE/'manifest.json').read_bytes()).hexdigest()
        distribution = 'quantsentry-experimental'
    else:
        matches = [e for e in packages.entry_points(group=ENTRY_POINT_GROUP) if e.name == selector]
        if len(matches) != 1:
            raise ValueError('Select exactly one installed entry point; missing or duplicate name: '+selector)
        ep = matches[0]
        direct = ep.dist.read_text('direct_url.json')
        if direct and json.loads(direct).get('dir_info', {}).get('editable'):
            raise ValueError('Install the plugin non-editably so its source can be fingerprinted')
        files = ep.dist.files
        if not files:
            raise ValueError('Plugin distribution has no installed file manifest')
        source = {}
        for f in files:
            if '..' in f.parts or f.suffix == '.pyc' or f.name in ('RECORD', 'INSTALLER', 'direct_url.json', 'REQUESTED'):
                continue
            source[str(f)] = hashlib.sha256(Path(ep.dist.locate_file(f)).read_bytes()).hexdigest()
        # v1 accepts ordinary module targets owned by the selected distribution.
        module_path = ep.value.split(':', 1)[0].replace('.', '/')
        if not any(p in source for p in (module_path+'.py', module_path+'/__init__.py')):
            raise ValueError('Entry point module must belong to the installed plugin distribution')
        method = ep.load()
        distribution = ep.dist.metadata['Name']
    meta = metadata(method.metadata)
    if not callable(getattr(method, 'score', None)):
        raise ValueError('Method must implement score(evidence, config)')
    environment = sorted((d.metadata['Name'], d.version) for d in packages.distributions() if d.metadata['Name'])
    descriptor = dict(selector=selector, metadata=meta, distribution=distribution,
        source_sha256=digest(source), environment_sha256=digest(environment),
        python=platform.python_version(), api_sha256=hashlib.sha256(Path(__file__).with_name('api.py').read_bytes()).hexdigest(),
        runtime_sha256=digest({p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(__file__).parent.glob('*.py'))}))
    return method, descriptor


def main():
    request, destination = map(Path, sys.argv[1:])
    try:
        spec = json.loads(request.read_text())
        method, descriptor = resolve(spec['selector'])
        answer = dict(status='complete', method=descriptor)
        if spec['action'] == 'score':
            answer['measurement'] = result(method.score(spec['evidence'], spec['config']), spec['evidence'])
        destination.write_text(json.dumps(answer, allow_nan=False))
    except BaseException as exc:
        destination.write_text(json.dumps(dict(status='error', error=f'{type(exc).__name__}: {exc}'[:1000])))


if __name__ == '__main__':
    main()
