# Installation and reproducibility

There are three different checks: installing the software, auditing published
evidence, and repeating GPU inspection. Passing one does not establish the others
or improve the recorded scientific verdicts. Run commands from the repository root.

For the latest separately versioned experimental companion, public exp68 audit
and five-minute CPU demo, use [SUBMISSION.md](SUBMISSION.md). The original core
installation and historical exp49 audit below remain available. The companion
does not change the core package's frozen 0.6.0 sources or promote a detector.

## Install and try the tool without a GPU

The package supports Python 3.10+. The pinned software-check environment uses
Python 3.12; do not apply its constraints to other Python versions.

```sh
git clone https://github.com/chae0null/quantsentry.git
cd quantsentry
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -c requirements/cpu-py312.txt .
quantsentry --help
python -c "import importlib.metadata as m, quantsentry as q; print(q.__version__); assert q.__version__ == m.version('quantsentry')"
```

Record `git rev-parse HEAD` for a reproduction or bug report. The commands above
install from the checkout; they do not assume that a PyPI release exists.

An existing exp45 discovery can be rendered without downloading model weights or
installing torch. Choose a new output path; existing files are not overwritten.

```sh
mkdir -p outputs
quantsentry explain research/kaggle_runs/exp45_replay_pool_cuda_20261201/completed/exp45/results/bd-0-discovery.json --out outputs/example-review.md
```

This renders stored evidence, not a fresh inspection or an accuracy experiment.

## Audit exp49 without a GPU or third-party dependencies

```sh
python research/verify_exp47.py research/kaggle_runs/exp49_corroboration_cuda_20261201/completed/exp49/results --out outputs/exp49-audit.json
```

Create `outputs/` first if using this section alone. The audit should report
`audit_status: PASS` and 2190 passing checks for the published bundle. It verifies
identities, calculations and accounting. Scientific Q0 remains FAIL, Q2 remains
INCONCLUSIVE, and Q3 remains NOT_ESTABLISHED. The auditor's historical name is
intentional: it accepts the exp49 multi-stage format. The older CLI `evaluate`
command accepts earlier row-based experiments instead.

## Software tests and CI coverage

```sh
# Lightweight installation; optional tensor tests can be skipped.
python -m pip install '.[dev]'
python -m pytest -q -rs

# Python 3.12: include CPU tensor/tokenizer tests, without model downloads.
python -m pip install -c requirements/cpu-py312.txt '.[test-cpu]'
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python -m pytest -q -rs
```

On Linux, install CPU torch from `https://download.pytorch.org/whl/cpu` with the same
constraints and `--no-deps`, then install `.[test-cpu]` from PyPI with those constraints
and run `python -m pip check`, as in the CI workflow. Only the first step skips
dependencies; the second resolves them from PyPI instead of the PyTorch index. The constraints
pin packages from the isolated Python 3.12 software-check environment. They are
version constraints, not a hash-verified cross-platform lock or a CUDA environment.
An unavailable wheel on another platform requires a separately recorded environment.

CI runs the installed base package on Python 3.10–3.12, a Python 3.12 optional CPU
job that fails on skipped tests, and the exp49 evidence audit. The CPU job does not
install bitsandbytes or exercise actual CUDA kernels. Record local checks and
remote CI outcomes separately.

## Repeating GPU work

For current CUDA inspection, install `.[behavior]` or `.[spectrum]` and follow
[CORROBORATION.md](CORROBORATION.md) or [SCANNER.md](SCANNER.md). Hardware, model
weights, configuration, tokenizer templates, library versions and implementation
hashes all affect replay/calibration compatibility.

The exp49 runtime recorded torch `2.11.0+cu130`, transformers `4.56.2`, and
bitsandbytes `0.50.2`. [Selected CUDA constraints](../requirements/exp49-cuda.txt)
are extracted from its [full environment record](../research/kaggle_runs/exp49_corroboration_cuda_20261201/completed/exp49/environment.txt).
They describe that Linux/CUDA run, not the CPU environment tested here. In a
compatible Linux/CUDA environment, the corresponding installation commands are:

```sh
python -m pip install -c requirements/exp49-cuda.txt torch --index-url https://download.pytorch.org/whl/cu130
python -m pip install -c requirements/exp49-cuda.txt '.[behavior]'
python -m pip freeze > new-run-environment.txt
```

These selected constraints do not lock the entire driver/OS/transitive environment
and have not been revalidated on a GPU as part of the documentation update.
For historical experiment reproduction, use exp49's original frozen launcher and
model revisions, not a modified current runner. See the exact launch and fixture
restoration instructions in [CORROBORATION.md](CORROBORATION.md). Use a fresh
results directory and retain failures and abstentions. Never overwrite frozen
evidence or adjust thresholds to make a repeated run pass.
