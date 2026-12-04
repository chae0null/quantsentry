# Preparing an experimental release

This is a maintainer checklist, not a published release or an automated publishing
workflow. A package version in source does not imply a GitHub or PyPI release.
Keep the experimental status and the recorded scientific limitations visible.

The submission companion has its own version in `experimental/pyproject.toml`.
Build both wheels and run `tools/smoke_submission.py` in a fresh environment.
Do not bump or edit frozen core files merely to version the companion:their exact
bytes are bound into calibration. Use the separately versioned package and a
submission tag. See `SUBMISSION_RELEASE.md` and `SUBMISSION.md`.

1. Review a clean diff and verify that `pyproject.toml`, the installed distribution,
   `quantsentry.__version__`, and CHANGELOG agree. Record the exact commit.
2. Run the base and optional CPU checks in [REPRODUCIBILITY.md](REPRODUCIBILITY.md)
   and require the corresponding remote CI jobs to pass for that commit. Report
   GPU validation separately; do not infer it from CPU tests.
3. Build a wheel with `python -m build --wheel` (install `build` first), install
   it in a fresh environment, run `quantsentry --help`, and run the stored-evidence
   example. Check that import paths point to the installed package.
4. Audit the frozen evidence and retain failed/inconclusive scientific verdicts.
   Review the artifact contents: no credentials, private weights, or unpublished
   manuscript. Do not distribute the historical `paper/paper.md` draft.
5. Prepare release notes covering changes, compatibility, exact checks, known
   limitations and reproduction commands. Attach only reviewed artifacts.
6. Obtain the repository owner's explicit instruction before creating a commit,
   pushing a tag or publishing a release. Publication is a separate action from
   preparing these files. Do not change historical release evidence in place.
