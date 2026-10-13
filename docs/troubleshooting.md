# Troubleshooting

| Symptom | Check and resolution |
|---|---|
| Repository access denied | Accept the collaborator invitation; authenticate Git as the intended user. |
| `bearing` not found | Activate `.venv`, run the installation from the repository root. Alternatively use `python -m bearing_estimation`. |
| Wrong Python version | Check `python --version`; use a Python 3.12 environment. |
| pyroomacoustics compilation fails | Check wheel/platform availability and C++ build tools; keep the complete build log. Do not silently replace the RIR backend. |
| Fixture missing/changed | Run `bearing verify-data`; restore only the pinned members from the verified archive. |
| Output is not empty | Choose a new run ID. Existing evidence is intentionally protected. |
| Path to a config cannot be found | Run from the root containing `pyproject.toml`; check the CLI's `--config`/`--conditions` path. |
| CSV comparison has duplicate keys | Use keys that identify utterance, condition, geometry, method and frame. Do not discard duplicated records silently. |
| Numeric comparison differs | Check versions, exact fixture hashes, config, seeds, selection, RIR override and geometry calibration mode. Inspect the first differing case; do not broadly increase tolerance to hide it. |
| Timings differ | Timings are host/CPU/load dependent. Run the warmed latency command alone; they are excluded from numeric equality. |
| No map for a plot | Use `--kind track` for a historical CSV-only run or generate a map-enabled scene/dynamic run. |
| Plot has no matching series | Check available method/condition/geometry/speaker values in `frames.csv`. The default selects one complete series, not an average of unrelated scenes. |
| MP4 encoder unavailable | Install `.[video]` with the constraints file or use PNG/GIF. |

For a bug report, include command, versions, run/config/input identity, expected versus observed
behavior and a small reproducer. Keep credentials and private host paths out of reports.
