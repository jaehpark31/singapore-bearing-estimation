# Migration decisions and preserved evidence

This codebase starts at the actual-speech/pyroomacoustics **v2** stage and subsequent studies.
The initial v1 directory, old ZIP and HTML simulator are outside the primary scope.

| Original asset | Selected implementation role |
|---|---|
| v2 `audio`, `geometry`, `room`, `srp` | Reusable waveform, array, shared-RIR and custom estimator kernels |
| v2 `dynamic` | Split into pose/geometry, moving acoustics, activity/sampling, aggregation and orchestration |
| v2 static/interferer/room-shape runners | Public CLI experiments; common IO and portable provenance |
| Meeting `run_static` and Mel static runner | One shared paired rendering pipeline with selectable method profiles |
| Meeting scene/fixed/UMA-16 runners | Declarative scene JSON, explicit array parameters and one simulation pipeline |
| Meeting reflection validation | Independent visibility-checked geometry, saved illustrative paths |
| Time-map and Mel figure code | Shared result loader, normalization, wrap/activity handling and scientific styles |
| GIF/Swift tools | Palette/timing checks retained in portable Pillow exporter; optional FFmpeg replaces a mandatory macOS-only path |
| Temporal/latency analysis | Public result-only causal analysis and documented warmed stage timings |

Duplicated delivery code and competing plot styles are consolidated. The private ModeVector
precompute timing diagnostic remains historical evidence rather than a public dependency.
Research interpretations are retained under `docs/readouts/` with their source dates; references
inside those records describe the original workspace and are not current CLI instructions.

`snapshots/origin_manifest.json` maps historical numeric artifacts to their original and migrated
SHA-256 hashes. Personal absolute paths were replaced by portable historical identifiers;
numeric CSV values and NPZ evidence remain comparison targets. The validated comparisons are in
`validation/reproduction_report.json`.

[Source inventory](../validation/source_inventory.tsv) records 446 audited Codex-created files,
with role, size and source hash. It is an audit of considered material, not a list of files copied
unchanged: generated figures/videos are replaced by the selected result-only visualization;
duplicate deliveries, local environments/caches and older v1 material are excluded.

The current [architecture](architecture.md), [configuration](configuration.md) and
[reproduction guide](reproduction.md) are the executable source of truth. Dated proposals,
prices, early pilots and limitations in readouts are not automatically current requirements.
