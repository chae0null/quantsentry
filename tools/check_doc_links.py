"""Check local links reachable from the public entry points; no network requests."""
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit


def check(root):
    root = Path(root).resolve()
    queue = [root/'README.md', root/'research/GUARDED_TOOL.md']
    seen, failures = set(), []
    while queue:
        path = queue.pop()
        if path in seen:
            continue
        seen.add(path)
        # The manuscript is not a supported public documentation entry point.
        if root/'paper' in path.parents:
            continue
        source = re.sub(r'```.*?```', '', path.read_text(), flags=re.S)
        for match in re.finditer(r'\]\(([^)\s]+)(?:\s+"[^"]*")?\)', source):
            target = match.group(1).strip('<>')
            parts = urlsplit(target)
            if parts.scheme or parts.netloc or not parts.path:
                continue
            if Path(unquote(parts.path)).is_absolute():
                failures.append(f'{path.relative_to(root)}: local filesystem path is not a public link: {target}')
                continue
            resolved = (path.parent/unquote(parts.path)).resolve()
            if root not in resolved.parents and resolved != root:
                failures.append(f'{path.relative_to(root)}: link escapes the repository: {target}')
            elif not resolved.exists():
                failures.append(f'{path.relative_to(root)}: missing {target}')
            elif resolved.suffix == '.md' and root in resolved.parents:
                queue.append(resolved)
    return failures, len(seen)


if __name__ == '__main__':
    errors, count = check(Path(__file__).resolve().parents[1])
    print('\n'.join(errors) if errors else f'PASS: local targets in {count} linked Markdown documents')
    raise SystemExit(bool(errors))
