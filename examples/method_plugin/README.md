# Example evidence-method package

This separate MIT package demonstrates the public QuantSentry extension API.
Its repetition gap is a **teaching example/confound diagnostic**, not a validated
backdoor detector or a new detection-performance claim.

From the repository root, in a Python 3.12 environment:

```sh
python -m pip install . ./experimental ./examples/method_plugin
quantsentry-experimental methods list
quantsentry-experimental methods check --method example.repetition
quantsentry-experimental methods run --method example.repetition \
  --evidence experimental/src/quantsentry_experimental/examples/e65__smol65-bd-3200.json \
  --output outputs/repetition.json
```

The last command exits **2** without a method-specific normal reference, even
when a raw score was successfully computed. See `document.status`,
`document.measurement`, `document.verdict` and `document.reason` in the JSON.
Use a new output filename for each run. `--config` accepts a JSON file such as
`{"ngram": 3}`; the configuration must stay fixed between calibration and testing.

Copy this package outside the repository, change its package name, entry-point
name, method ID, description, source attribution and `score` implementation, then
install it **without `-e`**. No QuantSentry core edit or upstream PR is needed.
See [Adding methods](../../docs/ADDING_METHODS.md) for calibration and comparison.
