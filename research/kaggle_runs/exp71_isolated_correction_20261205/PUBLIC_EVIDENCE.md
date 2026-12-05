# EXP71 submitted source and provenance

This folder publishes the exact source-only launcher, private-kernel configuration,
submission/readback hashes and preregistered local audit. The embedded capsule
contains code and the two pure Python wheels, not model weights. The frozen
scientific contract and the earlier failed EXP70 outcome are unchanged.

At the 2026-12-05 submission checkpoint the job remains QUEUED. There is no full
EXP71 GPU result to publish or score. Local polling history and browser backups
are operational state rather than completed scientific evidence. A successful
platform completion must still be checked against Q0/Q1 and the frozen audit.

On completion, run `research/audit_exp71.py --folder <extracted>/run --output audit.json`
from an installed environment with `PYTHONPATH=src`. Audit PASS is evidence
consistency only. It does not establish detection accuracy or population FPR.
