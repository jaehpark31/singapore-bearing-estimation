"""Render PFFDTD room impulse responses for the sources of an rir-dataset run.

For each ``fdtd/<source-id>/`` of the dataset run: voxelize and fit materials with the PFFDTD
Python tools (their own environment), run the compiled engine (GPU or CPU, single precision),
and write ``<source-id>/rir.npz`` (receivers × samples at 48 kHz, low-passed at ``fmax``) next to
a copy of ``receivers.csv``. The voxel data is deleted after a successful render.
"""

from __future__ import annotations
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
import numpy as np
from bearing_estimation.io.tables import write_csv

DRIVER = Path(__file__).resolve().parents[1] / "io" / "pffdtd_driver.py"


def configure_parser(parser):
    parser.add_argument("--dataset", type=Path, required=True, help="bearing rir-dataset run")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--engine", choices=["gpu", "cpu"], default="gpu")
    parser.add_argument("--sources", nargs="+", help="source IDs to render (default: all)")
    parser.add_argument("--fmax-hz", type=float, help="override the dataset's fdtd.fmax_hz")
    parser.add_argument("--duration-s", type=float, help="override the dataset's fdtd.duration_s")
    parser.add_argument("--pffdtd", type=Path, default=Path(".tools/pffdtd"))
    parser.add_argument("--pffdtd-python", type=Path, default=Path(".tools/venv_pffdtd/bin/python"))


def _call(command, log, **kwargs):
    """Run ``command`` and log its output, keeping only the last 40 lines on success (the
    engine's progress display is megabytes long)."""
    log.write(f"$ {' '.join(map(str, command))}\n")
    done = subprocess.run(
        list(map(str, command)), capture_output=True, text=True, errors="replace", **kwargs
    )
    lines = (done.stdout + done.stderr).splitlines()
    log.write("\n".join(lines if done.returncode else lines[-40:]) + "\n")
    log.flush()
    done.check_returncode()


def render_source(folder, materials, out, fmax, ppw, duration, fcc, engine, pffdtd, python):
    """Render one ``fdtd/<source-id>/`` folder (``model.json``, ``receivers.csv``) into ``out``.

    ``engine`` is ``gpu`` or ``cpu``; returns the ``renders.csv`` row."""
    binary = (Path(pffdtd) / "c_cuda" / f"fdtd_main_{engine}_single.x").resolve()
    python = Path(python).absolute()
    for path in (binary, python):
        if not path.exists():
            raise FileNotFoundError(f"{path}: build PFFDTD first (docs/guides/rir_dataset.md)")
    env = {**os.environ, "PYTHONPATH": str((Path(pffdtd) / "python").resolve())}
    sim = (out / "sim").resolve()
    sim.mkdir(parents=True)
    with open(out / "render.log", "w") as log:
        started = time.perf_counter()
        _call(
            [python, "-P", DRIVER, "setup", (folder / "model.json").resolve()]
            + [Path(materials).resolve(), sim, fmax, ppw, duration, str(fcc).lower()],
            log,
            env=env,
            cwd=sim,
        )
        setup_s = time.perf_counter() - started
        started = time.perf_counter()
        _call([binary], log, cwd=sim)
        engine_s = time.perf_counter() - started
        _call(
            [python, "-P", DRIVER, "process", sim, fmax, (out / "rir.npz").resolve()],
            log,
            env=env,
            cwd=sim,
        )
    shutil.copy(folder / "receivers.csv", out / "receivers.csv")
    shutil.rmtree(sim)
    with np.load(out / "rir.npz") as rir:
        (receivers, samples) = rir["rir"].shape
        (h, ts) = (float(rir["grid_spacing_m"]), float(rir["time_step_s"]))
    return dict(
        source_id=folder.name,
        receivers=receivers,
        samples=samples,
        fmax_hz=fmax,
        duration_s=duration,
        grid_spacing_m=h,
        time_steps=int(round(duration / ts)),
        engine=engine,
        setup_s=round(setup_s, 2),
        engine_s=round(engine_s, 2),
    )


def run(args):
    fdtd = json.loads((args.dataset / "scenes.json").read_text())["fdtd"]
    fmax = args.fmax_hz or fdtd["fmax_hz"]
    folders = sorted(p for p in (args.dataset / "fdtd").iterdir() if p.is_dir())
    if args.sources:
        folders = [p for p in folders if p.name in args.sources]
        if len(folders) != len(set(args.sources)):
            raise ValueError(f"unknown source IDs among {args.sources}")
    rows = []
    for folder in folders:
        duration = (
            args.duration_s or fdtd.get("durations_s", {}).get(folder.name) or fdtd["duration_s"]
        )
        rows.append(
            render_source(
                folder,
                args.dataset / "fdtd" / "materials.json",
                args.output / folder.name,
                fmax,
                fdtd["ppw"],
                duration,
                fdtd["fcc"],
                args.engine,
                args.pffdtd,
                args.pffdtd_python,
            )
        )
        print(json.dumps(rows[-1]), flush=True)
    write_csv(args.output / "renders.csv", rows)
