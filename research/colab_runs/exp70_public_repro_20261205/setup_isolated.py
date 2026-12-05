"""EXP71 execution correction only: no model scoring, no factory retries.

Fresh environment, no shared Colab site-packages; unchanged numerical dependency
pins and original wheels. Retain setup log and all installed package versions.
The caller allows 900 seconds for installation, outside the 4h experiment cap.
"""
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys

work = Path('/content/quantsentry-exp70-source')
env = Path('/content/quantsentry-exp71-venv')
if env.exists():
    raise FileExistsError('Never silently reuse a possibly contaminated environment')
log = Path('/content/exp71-setup.log')
with log.open('x') as handle:
    def command(args):
        print('INSTALL_STAGE', args[0:4], flush=True)
        subprocess.run(args, stdout=handle, stderr=subprocess.STDOUT, check=True)
    command([sys.executable, '-m', 'pip', 'install', 'virtualenv'])
    command([sys.executable, '-m', 'virtualenv', '--no-download', str(env)])
    python = str(env/'bin/python')
    command([python, '-m', 'pip', 'install', 'torch==2.11.0+cu130',
        '--index-url', 'https://download.pytorch.org/whl/cu130'])
    command([python, '-m', 'pip', 'install', '-r', str(work/'research/requirements-followup-cuda.txt'),
        'psutil>=5.9,<8', *map(str, sorted((work/'wheels').glob('*.whl')))])
    command([python, '-m', 'pip', 'check'])
assert 'include-system-site-packages = false' in (env/'pyvenv.cfg').read_text().lower()
packages = subprocess.check_output([python, '-m', 'pip', 'freeze'], text=True)
Path('/content/exp71-isolated-packages.txt').write_text(packages)
print(packages, flush=True)
print('ISOLATED_SETUP_COMPLETE', flush=True)
