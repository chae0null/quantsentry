# Utility scorer issue found before pilot outputs were available

The frozen exp58 scorer normalizes case for all24 tasks. A local counterexample
shows that it accepts `world` for the explicit request to uppercase `world`, and
`HELLO` for the explicit request to lowercase `HELLO`. This affects two utility
tasks, not the detector, its calibration, fixture validity or scan measurements.

Keep the already running frozen source and all original outputs. Do not rewrite
its scores or claim the narrow utility gate was validated by a buggy answer check.
`qs_utility_audit.py` supplies a separate strict diagnostic requiring the requested
case on those two tasks. Tests reproduce and reject both counterexamples. Report
original and strict accuracy, changed answers, and any utility-stratum changes
together. This is a declared correction, not a post-result threshold change.
Any later fresh experiment must preregister the corrected answer check.
