# Exp68 runtime correction — registered before detector evidence

The first Colab invocation installed PyPI `torch==2.11.0`. Its module version
prints `2.11.0+cu130`, but distribution metadata says `2.11.0`. Prior Kaggle
evidence binds distribution metadata `2.11.0+cu130`. Reproduced guard error:
`Checkpoint/runtime differs from supplied discovery evidence`, before any
model-specific GPU measurement. Actual NF4 invariant preflight already passed.

Correct the installation using the official PyTorch cu130 wheel index with exact
distribution `torch==2.11.0+cu130`. Do not change stored metadata or loosen the
runtime comparison. Verify all three distribution versions before proceeding.
Preserve the original run, errors, installation logs and costs. No scores were
available from its unfinished fourteen cases to guide this correction.

One separately named `exp68-r1` execution may run the same frozen bundle after
the runtime matches. No measurement source, detector rule, calibration, model,
case order, threshold or budget changes. All fourteen cases remain required.
This is a deliberate environment repair, not an automatic performance retry.
No further retry for statistical failure. Record original and corrected costs.
The original exp66 timeout and exp68 environment failure are never overwritten.
