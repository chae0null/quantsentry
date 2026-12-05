# 0.3 submission completion contract — 2026-12-06 KST

Authorized scope: fix inherited-child cleanup; publish the already implemented
external-method interface; reconcile the submission version; run local and remote
software checks. New detector/GPU performance experiments are explicitly excluded.

Fixed before execution:

- Success, timeout, SIGINT and SIGTERM must leave no executing inherited child or
  grandchild. Include descendants ignoring SIGTERM, so the forced cleanup is tested.
- Cancellation must stop the whole command and preserve an insufficient-inspection
  error, without continuing calibration/evaluation or becoming a normal verdict.
- Native Windows method execution is refused before launching a plugin until
  equivalent supervision is implemented; CPU replay remains a separate path.
- This is trusted-plugin resource cleanup, not containment of deliberate session
  escape. Source/configuration/threshold/evaluation contracts stay unchanged.
- Full CPU suite with no skipped checks on supported local/CI POSIX environments;
  installed base 47/47, research 15/15, external-method 12/12 checks; four old demo
  seals and 7,155 public arithmetic checks must remain intact.
- Preserve the old manuscript's local bytes without reading, editing or publishing
  them; remove it from the current public tree, retain historical Git history.
- Author chae0null only. Publish the approved files, verify remote CI, create a new
  submission tag after CI succeeds; do not move earlier tags. e-Class not submitted.
