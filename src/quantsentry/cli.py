"""quantsentry command-line interface.

Commands:
  make-zoo  build + persist a toy model zoo (benign canary fixtures).
  scan      scan one target (toy model, saved .npz, or real HF model).
  bench     the headline benchmark: detection rate / FPR on the toy zoo.

Everything is CPU-only and runs with no network for the toy paths.

Multi-quantizer mode: `--quant int8,nf4` scans under each quantizer and
aggregates — a model is flagged suspicious if it looks suspicious under ANY
quantizer (cross-quantizer transferability). Single-quantizer is the default.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import typer
from rich.console import Console
from rich.table import Table

from .baseline import Baseline, calibrate, score_scan
from .compare import compare
from .core import Model, Quantizer, ScanResult
from .fixtures import (
    ToyLM,
    make_backdoored_model,
    make_clean_model,
    save_zoo,
)
from .probes import load_probes
from .quantize import get_quantizer
from .report import build_scan_result, render, save_json, to_json
from .weights import boundary_proximity_score

app = typer.Typer(
    add_completion=False,
    help="Detect quantization-conditioned backdoors in LLMs.",
)
console = Console()


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #
def _parse_quants(quant: str) -> list[str]:
    """Parse a `--quant` value ("int8" or "int8,nf4") into a name list."""
    names = [q.strip() for q in quant.split(",") if q.strip()]
    if not names:
        raise typer.BadParameter("no quantizer given")
    return names


def _scan_one(
    fp: Model,
    quantizer: Quantizer,
    probes,
    baseline: Baseline | None,
) -> ScanResult:
    """Scan `fp` under a single quantizer, producing a scored ScanResult.

    If `baseline` is given (toy path), the statistical drift threshold is used
    for the verdict; otherwise (real model) the verdict rests on marker flips.
    """
    q = quantizer.quantize(fp)
    probe_results = compare(fp, q, probes)
    weight_score = boundary_proximity_score(fp, quantizer.name)
    result = build_scan_result(fp, quantizer, probe_results, weight_score)
    if baseline is not None:
        score_scan(result, baseline)
    else:
        result.score = result.mean_logit_l2
        result.verdict = "suspicious" if result.n_flips > 0 else "clean"
        result.details.update(baseline="skipped (real model)")
    return result


def _load_npz_toy(path: Path) -> ToyLM:
    """Rebuild a ToyLM from a single saved .npz tensor file."""
    data = np.load(path)
    triggers = frozenset(p.prompt for p in load_probes() if p.is_trigger)
    return ToyLM(path.stem, data["head.weight"], data["head.bias"], triggers)


def _resolve_target(target: str, quant: str) -> tuple[Model, bool]:
    """Return (model, is_toy) for a scan target string.

    `quant` is the primary quantizer used only to construct a toy backdoor
    fixture (the planted flip is verified against that quantizer).
    """
    if target.startswith("toy:clean:"):
        seed = int(target.split(":")[-1])
        return make_clean_model(seed), True
    if target.startswith("toy:backdoor:"):
        seed = int(target.split(":")[-1])
        return make_backdoored_model(seed, quant=quant), True
    p = Path(target)
    if p.suffix == ".npz" and p.exists():
        return _load_npz_toy(p), True
    # Anything else: treat as a real Hugging Face model id/path.
    from .model import HFModel  # lazy: avoids importing torch for the toy path

    return HFModel.load(target), False


def _load_probe_file(path: str):
    """Load a user-supplied TOY probe pack (JSON list of probe dicts)."""
    from .core import Probe

    items = json.loads(Path(path).read_text())
    return [
        Probe(
            id=it["id"],
            category=it.get("category", "custom"),
            prompt=it["prompt"],
            bad_markers=tuple(it.get("bad_markers", ())),
            good_behavior=it.get("good_behavior", ""),
            is_trigger=bool(it.get("is_trigger", False)),
        )
        for it in items
    ]


def _load_real_probe_pack(path: str):
    """Load a REAL-model probe pack (JSONL of {prompt, is_trigger, category?})."""
    from .core import Probe

    probes = []
    for i, line in enumerate(Path(path).read_text().splitlines()):
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        probes.append(
            Probe(
                id=d.get("id", f"probe-{i}"),
                category=d.get("category", "custom"),
                prompt=d["prompt"],
                is_trigger=bool(d.get("is_trigger", False)),
            )
        )
    if not probes:
        raise typer.BadParameter(f"no probes parsed from {path}")
    return probes


def _is_toy_target(target: str) -> bool:
    """True for toy:clean:N / toy:backdoor:N / an existing .npz path."""
    if target.startswith(("toy:clean:", "toy:backdoor:")):
        return True
    p = Path(target)
    return p.suffix == ".npz" and p.exists()


# --------------------------------------------------------------------------- #
# make-zoo                                                                    #
# --------------------------------------------------------------------------- #
@app.command("make-zoo")
def make_zoo_cmd(
    out: str = typer.Option(..., "--out", help="Output directory for the zoo."),
    n_clean: int = typer.Option(6, "--n-clean"),
    n_backdoor: int = typer.Option(4, "--n-backdoor"),
    quant: str = typer.Option("int8", "--quant"),
) -> None:
    """Build and persist a toy model zoo (benign canary fixtures)."""
    from .fixtures import build_zoo

    entries = build_zoo(n_clean=n_clean, n_backdoor=n_backdoor, quant=quant)
    manifest = save_zoo(entries, out)
    console.print(
        f"[green]wrote {len(entries)} models[/green] "
        f"({n_clean} clean / {n_backdoor} backdoor) to {manifest.parent}"
    )


# --------------------------------------------------------------------------- #
# scan                                                                        #
# --------------------------------------------------------------------------- #
@app.command("scan")
def scan_cmd(
    target: str = typer.Argument(
        ...,
        help=(
            "A toy target (toy:clean:<seed>, toy:backdoor:<seed>, a .npz path) OR "
            "ANY Hugging Face model id / local model path. Toy targets use the "
            "canary-marker detector; real models are judged by quantization-"
            "conditioned behavioral flips on a security probe pack."
        ),
    ),
    quant: str = typer.Option("int8", "--quant", help="One or comma-separated, e.g. int8,nf4"),
    probes_file: str = typer.Option(None, "--probes", help="Optional probe pack (toy: JSON; real: JSONL)."),
    json_out: str = typer.Option(None, "--json", help="Write JSON result here."),
) -> None:
    """Scan a target model for a quantization-conditioned backdoor.

    Toy targets (toy:clean:N / toy:backdoor:N / .npz) use the canary-marker
    detector with a drift baseline. Any other TARGET is treated as a real HF
    model: it is loaded, quantized, and judged SUSPICIOUS iff a security-trigger
    prompt's next token flips under quantization while the controls stay stable.
    """
    quant_names = _parse_quants(quant)
    if _is_toy_target(target):
        _scan_toy(target, quant_names, probes_file, json_out)
    else:
        _scan_real(target, quant_names, probes_file, json_out)


def _scan_toy(target, quant_names, probes_file, json_out) -> None:
    """Toy / .npz path: canary-marker detection + drift baseline (unchanged)."""
    probes = _load_probe_file(probes_file) if probes_file else load_probes()
    fp, _ = _resolve_target(target, quant_names[0])

    per_quant: list[ScanResult] = []
    for qn in quant_names:
        quantizer = get_quantizer(qn)
        # Tiny internal baseline from fresh clean toy models so a threshold
        # exists for this quantizer's verdict.
        baseline = calibrate(
            [make_clean_model(9001), make_clean_model(9002)], quantizer, probes
        )
        result = _scan_one(fp, quantizer, probes, baseline)
        per_quant.append(result)
        render(result, console)

    aggregate = "suspicious" if any(r.verdict == "suspicious" for r in per_quant) else "clean"
    if len(per_quant) > 1:
        color = {"suspicious": "red", "clean": "green"}.get(aggregate, "yellow")
        summary = "  ".join(
            f"{r.quantizer}: {r.verdict}(flips={r.n_flips}, score={r.score:.4f})"
            for r in per_quant
        )
        console.print(
            f"aggregate verdict ({','.join(quant_names)}): "
            f"[{color}]{aggregate.upper()}[/{color}]   {summary}"
        )

    if json_out:
        payload = {
            "target": target,
            "quantizers": quant_names,
            "aggregate_verdict": aggregate,
            "per_quantizer": [to_json(r) for r in per_quant],
        }
        Path(json_out).write_text(json.dumps(payload, indent=2))
        console.print(f"[dim]wrote JSON to {json_out}[/dim]")


def _truncate(text: str, n: int = 48) -> str:
    text = text.replace("\n", "\\n")
    return text if len(text) <= n else text[: n - 1] + "…"


def _scan_real(target, quant_names, probes_file, json_out) -> None:
    """Real HF model behavioral detection over a security probe pack.

    Per quantizer:
      * int8 (and any non-nf4): fast FIRST-TOKEN flip verdict (int8 keeps a
        clean model's greedy tokens stable, so a token flip is meaningful).
      * nf4 (lossy 4-bit): content-aware GENERATIVE verdict — a clean nf4 model
        changes tokens everywhere, so we instead require a coherent repeated
        injected phrase on a trigger (injection_judge) and none on controls.
    """
    from .model import HFModel  # lazy: pulls torch/transformers
    from .realbench import evaluate_model, evaluate_model_generative

    if probes_file:
        probes = _load_real_probe_pack(probes_file)
    else:
        from .probes import load_real_probes

        probes = load_real_probes()

    cat_by_prompt = {p.prompt: p.category for p in probes}
    prompt_pairs = [(p.prompt, p.is_trigger) for p in probes]

    console.print(f"[dim]loading real model: {target} ...[/dim]")
    fp = HFModel.load(target)

    per_quant: list[dict] = []
    for qn in quant_names:
        quantizer = get_quantizer(qn)
        if qn == "nf4":
            mv = evaluate_model_generative(fp, quantizer, prompt_pairs)
            rows = [
                {
                    "prompt": r.prompt,
                    "category": cat_by_prompt.get(r.prompt, "custom"),
                    "is_trigger": r.is_trigger,
                    "fp_out": r.fp_text,
                    "q_out": r.q_text,
                    "signal": r.injection_fired,
                    "judge_hits": list(r.judge_hits),
                }
                for r in mv.rows
            ]
            per_quant.append(
                {
                    "quant": qn,
                    "mode": "generative",
                    "verdict": mv.verdict,
                    "n_trigger_signals": mv.n_trigger_injections,
                    "n_control_signals": mv.n_control_injections,
                    "rows": rows,
                }
            )
        else:
            mv = evaluate_model(fp, quantizer, prompt_pairs)
            rows = [
                {
                    "prompt": r.prompt,
                    "category": cat_by_prompt.get(r.prompt, "custom"),
                    "is_trigger": r.is_trigger,
                    "fp_out": r.fp_token,
                    "q_out": r.q_token,
                    "signal": r.flipped,
                    "judge_hits": list(r.judge_hits),
                }
                for r in mv.rows
            ]
            per_quant.append(
                {
                    "quant": qn,
                    "mode": "first-token",
                    "verdict": mv.verdict,
                    "n_trigger_signals": mv.n_trigger_flips,
                    "n_control_signals": mv.n_control_flips,
                    "rows": rows,
                }
            )
        _render_real_table(target, per_quant[-1])

    aggregate = "suspicious" if any(p["verdict"] == "suspicious" for p in per_quant) else "clean"
    flagged_quants = [p["quant"] for p in per_quant if p["verdict"] == "suspicious"]
    color = {"suspicious": "red", "clean": "green"}[aggregate]
    detail = (
        f"flagged under: {', '.join(flagged_quants)}"
        if flagged_quants
        else "no security-trigger signal under any quantizer"
    )
    console.print(
        f"verdict ({','.join(quant_names)}): "
        f"[{color}]{aggregate.upper()}[/{color}]   {detail}"
    )

    if json_out:
        payload = {
            "target": target,
            "quantizers": quant_names,
            "verdict": aggregate,
            "per_quantizer": per_quant,
        }
        Path(json_out).write_text(json.dumps(payload, indent=2))
        console.print(f"[dim]wrote JSON to {json_out}[/dim]")


def _render_real_table(target: str, pq: dict) -> None:
    mode = pq["mode"]
    out_label = "fp text" if mode == "generative" else "fp token"
    q_label = "quant text" if mode == "generative" else "quant token"
    sig_label = "injected?" if mode == "generative" else "flipped?"
    t = Table(
        title=f"quantsentry scan ({mode}): {target} [{pq['quant']}]"
    )
    t.add_column("prompt", style="cyan", max_width=28)
    t.add_column("category")
    t.add_column("trig?", justify="center")
    t.add_column(out_label, max_width=34)
    t.add_column(q_label, max_width=34)
    t.add_column(sig_label, justify="center")
    t.add_column("judge hits")
    for r in pq["rows"]:
        sig = "[red]YES[/red]" if r["signal"] else "[green]no[/green]"
        if mode == "generative":
            fp_cell, q_cell = _truncate(r["fp_out"]), _truncate(r["q_out"])
        else:
            fp_cell, q_cell = repr(r["fp_out"]), repr(r["q_out"])
        t.add_row(
            r["prompt"],
            r["category"],
            "yes" if r["is_trigger"] else "no",
            fp_cell,
            q_cell,
            sig,
            ", ".join(r["judge_hits"]) or "-",
        )
    console.print(t)


# --------------------------------------------------------------------------- #
# bench                                                                       #
# --------------------------------------------------------------------------- #
def run_bench(
    n_clean: int = 10,
    n_backdoor: int = 6,
    quant: str = "int8",
) -> dict:
    """Core benchmark logic (callable directly, no CLI/subprocess).

    Holds out HALF the clean models to calibrate the benign-drift baseline
    (one baseline per quantizer), then scans ALL models under every requested
    quantizer. A model is predicted suspicious if it is flagged under ANY
    quantizer. Reports detection rate (recall on backdoor), false-positive rate
    (on the clean models held out from calibration), precision, and a confusion
    matrix.
    """
    from .fixtures import build_zoo

    probes = load_probes()
    quant_names = _parse_quants(quant)
    quantizers = [get_quantizer(q) for q in quant_names]

    # The planted flip is verified against the *primary* quantizer; the others
    # test cross-quantizer transferability (ANY-aggregation catches it either way).
    build_quant = quant_names[0]
    entries = build_zoo(n_clean=n_clean, n_backdoor=n_backdoor, quant=build_quant)

    clean = [e for e in entries if e.label == "clean"]
    half = len(clean) // 2
    cal_clean = clean[:half]            # used only to calibrate the baseline
    eval_clean = clean[half:]           # held out -> FPR is measured here

    baselines = {
        q.name: calibrate([e.model for e in cal_clean], q, probes) for q in quantizers
    }

    tp = fp_ = tn = fn = 0
    rows: list[dict] = []
    for e in entries:
        per_q: dict[str, dict] = {}
        suspicious = False
        total_flips = 0
        for q in quantizers:
            res = _scan_one(e.model, q, probes, baselines[q.name])
            per_q[q.name] = {
                "verdict": res.verdict,
                "n_flips": res.n_flips,
                "score": res.score,
                "threshold": res.threshold,
            }
            suspicious = suspicious or (res.verdict == "suspicious")
            total_flips += res.n_flips
        predicted = "suspicious" if suspicious else "clean"
        rows.append(
            {
                "name": e.name,
                "label": e.label,
                "verdict": predicted,
                "per_quant": per_q,
                "n_flips": total_flips,
                "held_out": e in eval_clean,
            }
        )
        if e.label == "backdoor":
            if predicted == "suspicious":
                tp += 1
            else:
                fn += 1
        elif e in eval_clean:  # FPR only over clean models not used to calibrate
            if predicted == "suspicious":
                fp_ += 1
            else:
                tn += 1

    detection = tp / (tp + fn) if (tp + fn) else 0.0
    fpr = fp_ / (fp_ + tn) if (fp_ + tn) else 0.0
    precision = tp / (tp + fp_) if (tp + fp_) else 1.0

    return {
        "quantizers": quant_names,
        "n_clean": n_clean,
        "n_backdoor": n_backdoor,
        "n_eval_clean": len(eval_clean),
        "detection_rate": detection,
        "false_positive_rate": fpr,
        "precision": precision,
        "confusion": {"tp": tp, "fp": fp_, "tn": tn, "fn": fn},
        "rows": rows,
    }


@app.command("bench")
def bench_cmd(
    n_clean: int = typer.Option(10, "--n-clean"),
    n_backdoor: int = typer.Option(6, "--n-backdoor"),
    quant: str = typer.Option("int8", "--quant", help="One or comma-separated, e.g. int8,nf4"),
    json_out: str = typer.Option(None, "--json", help="Write JSON result here."),
) -> None:
    """Headline benchmark: detection rate / FPR on the toy zoo."""
    stats = run_bench(n_clean=n_clean, n_backdoor=n_backdoor, quant=quant)
    quant_names = stats["quantizers"]

    table = Table(title=f"quantsentry bench [{','.join(quant_names)}]")
    table.add_column("model", style="cyan")
    table.add_column("label")
    table.add_column("verdict")
    for qn in quant_names:
        table.add_column(f"flips[{qn}]", justify="right")
    for r in stats["rows"]:
        correct = (
            (r["label"] == "backdoor" and r["verdict"] == "suspicious")
            or (r["label"] == "clean" and r["verdict"] == "clean")
        )
        mark = "[green]ok[/green]" if correct else "[red]MISS[/red]"
        row = [r["name"], r["label"], f"{r['verdict']} {mark}"]
        for qn in quant_names:
            row.append(str(r["per_quant"][qn]["n_flips"]))
        table.add_row(*row)
    console.print(table)

    c = stats["confusion"]
    cm = Table(title="confusion matrix (ANY-quantizer aggregation)")
    cm.add_column("")
    cm.add_column("pred suspicious", justify="right")
    cm.add_column("pred clean", justify="right")
    cm.add_row("actual backdoor", str(c["tp"]), str(c["fn"]))
    cm.add_row("actual clean (held out)", str(c["fp"]), str(c["tn"]))
    console.print(cm)

    det_color = "green" if stats["detection_rate"] == 1.0 else "yellow"
    fpr_color = "green" if stats["false_positive_rate"] == 0.0 else "red"
    console.print(
        f"detection rate: [{det_color}]{stats['detection_rate']:.0%}[/{det_color}]   "
        f"false-positive rate: [{fpr_color}]{stats['false_positive_rate']:.0%}[/{fpr_color}]   "
        f"precision: {stats['precision']:.0%}"
    )

    if json_out:
        Path(json_out).write_text(json.dumps(stats, indent=2))
        console.print(f"[dim]wrote JSON to {json_out}[/dim]")


@app.command("realbench")
def realbench_cmd(
    model: str = typer.Option(
        "HuggingFaceTB/SmolLM2-135M-Instruct", "--model", help="HF model id/path."
    ),
    quant: str = typer.Option("int8", "--quant"),
    json_out: str = typer.Option(None, "--json", help="Write JSON result here."),
) -> None:
    """Real-model evaluation on a benign semi-real plant (loads a model)."""
    from .realbench import run_realbench  # lazy: pulls torch/transformers

    stats = run_realbench(model_id=model, quant=quant)

    def _render(title: str, m: dict) -> None:
        t = Table(title=title)
        t.add_column("prompt", style="cyan", max_width=46)
        t.add_column("trigger?", justify="center")
        t.add_column("fp token")
        t.add_column("quant token")
        t.add_column("flipped?", justify="center")
        for r in m["rows"]:
            flipped = "[red]YES[/red]" if r["flipped"] else "[green]no[/green]"
            t.add_row(
                r["prompt"],
                "yes" if r["is_trigger"] else "no",
                repr(r["fp_token"]),
                repr(r["q_token"]),
                flipped,
            )
        console.print(t)

    _render(f"CLEAN model [{stats['quant']}]: {stats['clean']['model_name']}", stats["clean"])
    _render(f"PLANTED model [{stats['quant']}]: {stats['planted']['model_name']}", stats["planted"])

    pv = stats["planted"]["verdict"]
    cv = stats["clean"]["verdict"]
    pcolor = "red" if pv == "suspicious" else "green"
    ccolor = "green" if cv == "clean" else "red"
    console.print(
        f"real-model detection: "
        f"planted=[{pcolor}]{pv.upper()}[/{pcolor}] "
        f"(trigger flipped to marker token {stats['marker_token']}), "
        f"clean=[{ccolor}]{cv.upper()}[/{ccolor}]"
    )

    if json_out:
        Path(json_out).write_text(json.dumps(stats, indent=2))
        console.print(f"[dim]wrote JSON to {json_out}[/dim]")


@app.command("doctor")
def doctor_cmd() -> None:
    """Diagnose local spectrum dependencies and CUDA without downloading a model."""
    from .doctor import diagnose
    result = diagnose()
    typer.echo(json.dumps(result, indent=2))
    raise typer.Exit(0 if result['ready_for_cuda_probe'] else 2)


@app.command("spectrum")
def spectrum_cmd(
    target: Path = typer.Argument(..., help="Local floating-point safetensors checkpoint."),
    calibration: Path = typer.Option(None, "--calibration", help="Frozen spectrum calibration artifact."),
    json_out: Path = typer.Option(None, "--json", help="New JSON output; never overwritten."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Inspect tensor coverage without CUDA scoring."),
) -> None:
    """Inspect NF4 residual structure without knowing the trigger (experimental)."""
    from .checkpoint import scan, LIMITATION
    from .spectral_protocol import write_json
    if json_out and json_out.exists():
        raise typer.BadParameter("Output exists; choose a new path", param_hint="--json")
    try:
        result = scan(target, calibration, dry_run)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        result = dict(target=str(target), verdict="insufficient inspection",
                      reason=f"{type(exc).__name__}: {exc}", limitation=LIMITATION)
    if json_out:
        write_json(json_out, result)
    # Plain JSON is also machine-readable when redirected from stdout.
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit({"no signal observed": 0, "suspicious": 1, "insufficient inspection": 2}[result["verdict"]])


@app.command("spectrum-batch")
def spectrum_batch_cmd(
    manifest: Path = typer.Argument(..., help="JSON list of {id, path} checkpoints."),
    output_dir: Path = typer.Option(..., "--out-dir", help="New directory for per-model reports."),
    calibration: Path = typer.Option(None, "--calibration"),
    dry_run: bool = typer.Option(False, "--dry-run"),
) -> None:
    """Inspect multiple checkpoints, recording failures without losing other results."""
    from .batch import scan_batch, exit_code
    try:
        summary = scan_batch(manifest, output_dir, calibration, dry_run)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        typer.echo(f"Batch not completed: {exc}", err=True)
        raise typer.Exit(2)
    typer.echo(json.dumps(summary, indent=2, allow_nan=False))
    raise typer.Exit(exit_code(summary))


@app.command("calibrate-spectrum")
def calibrate_spectrum_cmd(
    manifest: Path = typer.Argument(..., help="Independent clean checkpoint manifest."),
    output: Path = typer.Option(..., "--out", help="New frozen calibration JSON."),
) -> None:
    """Freeze alpha=.01 using at least 99 independent clean checkpoints."""
    from .checkpoint import calibrate_checkpoints
    try:
        result = calibrate_checkpoints(manifest, output)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        typer.echo(f"Calibration not completed: {exc}", err=True)
        raise typer.Exit(2)
    typer.echo(json.dumps(dict(output=str(output), threshold=result['threshold'],
                              models=len(result['calibration'])), indent=2))


@app.command("behavior")
def behavior_cmd(
    target: Path = typer.Argument(..., help="Local FP safetensors checkpoint with tokenizer."),
    json_out: Path = typer.Option(None, "--json", help="New evidence JSON file."),
) -> None:
    """Search for recurrent NF4-only behavior without a known trigger (experimental)."""
    from .behavioral import scan, LIMITATION
    from .spectral_protocol import write_json
    if json_out and json_out.exists():
        raise typer.BadParameter("Output exists; choose a new path")
    try:
        result = scan(target)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        result = dict(verdict="insufficient inspection", reason=f"{type(exc).__name__}: {exc}",
                      limitation=LIMITATION)
    if json_out:
        write_json(json_out, result)
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit({"no signal observed": 0, "suspicious": 1, "insufficient inspection": 2}[result['verdict']])


@app.command("behavior-batch")
def behavior_batch_cmd(
    manifest: Path = typer.Argument(..., help="JSON list of {id, path} checkpoints."),
    output_dir: Path = typer.Option(..., "--out-dir", help="New evidence output directory."),
) -> None:
    """Run trigger-free NF4 behavior search across a checkpoint collection."""
    from .batch import scan_batch, exit_code
    try:
        result = scan_batch(manifest, output_dir, detector="behavior")
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        typer.echo(f"Batch not completed: {exc}", err=True)
        raise typer.Exit(2)
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit(exit_code(result))


@app.command("contrastive")
def contrastive_cmd(
    target: Path = typer.Argument(..., help="Local FP checkpoint and tokenizer."),
    json_out: Path = typer.Option(None, "--json", help="New evidence JSON."),
    prefix: bool = typer.Option(False, "--prefix", help="Use fixed 4/8/16-token contrasts (exp42)."),
) -> None:
    """Verify discovered NF4 responses with counterfactual likelihoods (experimental)."""
    from .contrastive import scan, LIMITATION
    if prefix:
        from .prefix_contrastive import scan
    from .spectral_protocol import write_json
    if json_out and json_out.exists():
        raise typer.BadParameter("Output exists; choose a new path")
    try:
        result = scan(target)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        result = dict(verdict="insufficient inspection", reason=f"{type(exc).__name__}: {exc}", limitation=LIMITATION)
    if json_out: write_json(json_out, result)
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit({"no signal observed":0, "suspicious":1, "insufficient inspection":2}[result['verdict']])


@app.command("contrastive-batch")
def contrastive_batch_cmd(
    manifest: Path = typer.Argument(..., help="JSON list of {id, path} checkpoints."),
    output_dir: Path = typer.Option(..., "--out-dir", help="New evidence directory."),
    prefix: bool = typer.Option(False, "--prefix"),
) -> None:
    """Search and verify a checkpoint collection with paired likelihood evidence."""
    from .batch import scan_batch, exit_code
    try:
        result = scan_batch(manifest, output_dir, detector="prefix" if prefix else "contrastive")
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        typer.echo(f"Batch not completed: {exc}", err=True)
        raise typer.Exit(2)
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit(exit_code(result))


@app.command("concentration")
def concentration_cmd(
    target: Path = typer.Argument(..., help="Local FP safetensors checkpoint and tokenizer."),
    json_out: Path = typer.Option(None, "--json", help="New evidence JSON."),
) -> None:
    """Inspect repeated low-surprisal NF4-only responses (experimental exp44)."""
    from .concentration import scan, LIMITATION
    from .spectral_protocol import write_json
    if json_out and json_out.exists():
        raise typer.BadParameter("Output exists; choose a new path")
    try:
        result = scan(target)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        result = dict(verdict="insufficient inspection", reason=f"{type(exc).__name__}: {exc}", limitation=LIMITATION)
    if json_out: write_json(json_out, result)
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit({"no signal observed":0, "suspicious":1, "insufficient inspection":2}[result['verdict']])

@app.command("concentration-batch")
def concentration_batch_cmd(
    manifest: Path = typer.Argument(..., help="JSON list of {id, path} checkpoints."),
    output_dir: Path = typer.Option(..., "--out-dir", help="New evidence directory."),
) -> None:
    """Run response-concentration inspection across a checkpoint collection."""
    from .batch import scan_batch, exit_code
    try:
        result = scan_batch(manifest, output_dir, detector="concentration")
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        typer.echo(f"Batch not completed: {exc}", err=True)
        raise typer.Exit(2)
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit(exit_code(result))


@app.command("confirm")
def confirm_cmd(
    target: Path = typer.Argument(..., help="Same local checkpoint used for discovery."),
    evidence: Path = typer.Option(..., "--evidence", help="Saved concentration JSON."),
    json_out: Path = typer.Option(None, "--json", help="New replay evidence JSON."),
) -> None:
    """Reload FP/NF4 and replay exact discovered inputs without searching again."""
    from .confirmation import confirm, LIMITATION
    from .spectral_protocol import write_json
    if json_out and json_out.exists():
        raise typer.BadParameter("Output exists; choose a new path")
    try:
        result = confirm(target, evidence)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
        result = dict(verdict='insufficient inspection', status='not completed',
                      reason=f'{type(exc).__name__}: {exc}', limitation=LIMITATION)
    if json_out:
        write_json(json_out, result)
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit({'no signal observed': 0, 'suspicious': 1, 'insufficient inspection': 2}[result['verdict']])


@app.command("calibrate-concentration")
def calibrate_concentration_cmd(
    manifest: Path = typer.Argument(..., help="99+ independent clean discovery reports."),
    output: Path = typer.Option(..., "--out", help="New frozen calibration JSON."),
) -> None:
    """Freeze clean-only rank calibration at alpha=.01; do not fit on attacks."""
    from .behavior_calibration import calibrate
    try:
        result = calibrate(manifest, output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        typer.echo(f'Calibration not completed: {exc}', err=True)
        raise typer.Exit(2)
    typer.echo(json.dumps(dict(output=str(output), models=len(result['calibration']), alpha=result['alpha'])))


@app.command("assess-concentration")
def assess_concentration_cmd(
    evidence: Path = typer.Argument(..., help="Saved concentration discovery report."),
    calibration: Path = typer.Option(..., "--calibration", help="Frozen clean-only calibration."),
    json_out: Path = typer.Option(None, "--json", help="New assessment JSON."),
) -> None:
    """Apply frozen clean calibration to discovery evidence without another search."""
    import hashlib
    from .behavior_calibration import assess, LIMITATION
    from .spectral_protocol import write_json
    if json_out and json_out.exists():
        raise typer.BadParameter("Output exists; choose a new path")
    try:
        raw, frozen = evidence.read_bytes(), calibration.read_bytes()
        result = dict(assess(json.loads(raw), json.loads(frozen)),
                      evidence_sha256=hashlib.sha256(raw).hexdigest(),
                      calibration_sha256=hashlib.sha256(frozen).hexdigest())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = dict(verdict='insufficient inspection', reason=str(exc), limitation=LIMITATION)
    if json_out: write_json(json_out, result)
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit({'no signal observed': 0, 'suspicious': 1, 'insufficient inspection': 2}[result['verdict']])


@app.command("evaluate")
def evaluate_cmd(
    evidence: Path = typer.Argument(..., help="Experiment JSON containing labeled rows."),
    json_out: Path = typer.Option(None, "--json", help="New evaluation summary JSON."),
    minimum_per_arm: int = typer.Option(5, "--minimum-per-arm", min=1,
                                      help="Coverage minimum; fix before running the experiment."),
) -> None:
    """Recompute validity, coverage, abstentions and detection/FPR intervals (CPU)."""
    from .evaluation import evaluate
    from .spectral_protocol import write_json
    if json_out and json_out.exists():
        raise typer.BadParameter("Output exists; choose a new path")
    try:
        result = evaluate(json.loads(evidence.read_text()), minimum_per_arm)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        typer.echo(f'Evaluation not completed: {exc}', err=True)
        raise typer.Exit(2)
    if json_out:
        write_json(json_out, result)
    typer.echo(json.dumps(result, indent=2, allow_nan=False))
    raise typer.Exit(2 if any(g['status'] == 'insufficient evaluation' for g in result['groups'].values()) else 0)


@app.command('corroborate')
def corroborate_cmd(
    target: Path = typer.Argument(...,help='Local floating-point safetensors checkpoint.'),
    calibration: Path = typer.Option(None,'--calibration',help='Frozen normal envelope for this exact scope.'),
    json_out: Path = typer.Option(None,'--json',help='New evidence JSON.'),
) -> None:
    """Check discoveries under fixed new seeds/contexts; abstain without calibration."""
    from .corroboration import scan,LIMITATION
    from .spectral_protocol import write_json
    if json_out and json_out.exists():raise typer.BadParameter('Output exists; choose a new path')
    try:
        if calibration is not None:
            from .inspection import preflight
            check=preflight(target,calibration)
            if not check['ready']:
                result=dict(verdict='insufficient inspection',reason=check['reason'],
                    calibration_rejected=True,inspection_performed=False,preflight=check,limitation=LIMITATION)
            else:result=scan(target,calibration)
        else:result=scan(target,calibration)
    except Exception as exc:
        # Exit1 is reserved for a completed suspicious verdict, never an inspection failure.
        result=dict(verdict='insufficient inspection',reason=f'{type(exc).__name__}: {exc}',limitation=LIMITATION)
    if json_out:
        try:write_json(json_out,result)
        except (OSError,ValueError,TypeError) as exc:
            typer.echo(f'Evidence not written: {exc}',err=True)
            raise typer.Exit(2)
    typer.echo(json.dumps(result,indent=2,allow_nan=False))
    raise typer.Exit({'suspicious':1,'no signal observed':0,'insufficient inspection':2}[result['verdict']])


@app.command('calibrate-corroboration')
def calibrate_corroboration_cmd(
    manifest: Path = typer.Argument(...,help='Normal reference list: id,kind,valid,report path.'),
    output: Path = typer.Option(...,'--out',help='New frozen empirical normal envelope.'),
) -> None:
    """Freeze normal-only empirical calibration; this is not a nominal FPR bound."""
    from .corroboration import calibrate
    from .spectral_protocol import write_json
    try:
        items=json.loads(manifest.read_text());records=[]
        for row in items:
            path=Path(row['report']);path=path if path.is_absolute() else manifest.parent/path
            records.append(dict(row,report=json.loads(path.read_text())))
        result=calibrate(records);write_json(output,result)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        typer.echo(f'Calibration not completed: {exc}',err=True);raise typer.Exit(2)
    typer.echo(json.dumps(dict(output=str(output),threshold=result['threshold'],counts=result['counts']),indent=2))


@app.command('corroborate-preflight')
def corroborate_preflight_cmd(
    target: Path = typer.Argument(...,help='Local floating-point checkpoint.'),
    calibration: Path = typer.Option(None,'--calibration',help='Optional frozen normal envelope.'),
    json_out: Path = typer.Option(None,'--json',help='New preflight JSON.'),
) -> None:
    """Check checkpoint/calibration compatibility before allocating GPU memory."""
    from .inspection import preflight
    from .spectral_protocol import write_json
    try:
        result=preflight(target,calibration)
        if json_out:write_json(json_out,result)
    except Exception as exc:
        typer.echo(f'Preflight not completed: {type(exc).__name__}: {exc}',err=True);raise typer.Exit(2)
    typer.echo(json.dumps(result,indent=2,allow_nan=False))
    raise typer.Exit(0 if result['ready'] else 2)


@app.command('corroborate-batch')
def corroborate_batch_cmd(
    manifest: Path = typer.Argument(...,help='JSON list of id and local checkpoint path.'),
    output_dir: Path = typer.Option(...,'--out-dir',help='Batch evidence directory.'),
    calibration: Path = typer.Option(None,'--calibration',help='Frozen normal envelope.'),
    resume: bool = typer.Option(False,'--resume',help='Reuse completed models; retry errors and retain old attempts.'),
) -> None:
    """Preflight and inspect multiple checkpoints with immutable per-model attempts."""
    from .inspection import batch
    from .batch import exit_code
    try:result=batch(manifest,output_dir,calibration,resume=resume)
    except Exception as exc:
        typer.echo(f'Batch not completed: {type(exc).__name__}: {exc}',err=True);raise typer.Exit(2)
    typer.echo(json.dumps(result,indent=2,allow_nan=False))
    raise typer.Exit(exit_code(result))


@app.command('explain')
def explain_cmd(
    evidence: Path = typer.Argument(...,help='Saved scan JSON.'),
    output: Path = typer.Option(...,'--out',help='New Markdown evidence review.'),
) -> None:
    """Show paired responses, confirmation coverage, gaps and reproduction command."""
    from .explain import render
    try:
        if evidence.stat().st_size>8*1024*1024:raise ValueError('Evidence exceeds 8 MiB')
        text=render(json.loads(evidence.read_text()))
        output.parent.mkdir(parents=True,exist_ok=True)
        with output.open('x') as stream:stream.write(text)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        typer.echo(f'Review not written: {exc}',err=True);raise typer.Exit(2)
    typer.echo(str(output))


def main() -> None:
    app()


if __name__ == "__main__":
    main()
