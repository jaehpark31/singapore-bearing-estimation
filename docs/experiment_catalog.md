# Experiment catalog

Complete [setup](onboarding.md), then follow the guide for the result you want to reproduce.
Each guide lists inputs/settings, commands, output files and how to view or compare results.

| Experiment | Inputs / settings | Full output | Guide |
|---|---|---|---|
| Static speech/noise | 24 utterances, 16 conditions, array radii 30/36/42 mm | 15,360 rows | [Static](guides/static_geometry.md) |
| Array radius/jitter | `conditions_geometry_sensitivity.json`, known perturbed coordinates | 9,600 rows | [Geometry](guides/static_geometry.md#array-geometry) |
| Geometry mismatch | Same inputs, estimator uses nominal ring coordinates | 9,600 rows | [Geometry](guides/static_geometry.md#array-geometry) |
| Moving source/receiver | `conditions_dynamic.json`, 8 speakers, 25 ms RIR updates | 11,920 rows | [Dynamic](guides/dynamic.md) |
| Expanded rooms/paths | `conditions_dynamic_diversity.json`, 8 speakers | 38,144 rows | [Dynamic](guides/dynamic.md#expanded-rooms-and-paths) |
| RIR update intervals | Two clean motion conditions, 2 speakers, 100/50/25 ms | 1,192 rows per run | [Dynamic](guides/dynamic.md#rir-update-intervals) |
| Spatial second speaker | Target/interferer pairs and TIRs from `interferer_pilot.json` | 640 rows | [Interference](guides/interference_rooms.md) |
| Box versus L-shaped room | Same 90 m³ volume, 8 speakers, 2 arrays | 480 rows | [Rooms](guides/interference_rooms.md#box-versus-l-shaped-room) |
| Custom versus PRA SRP | `paired_static.json`, profile `srp` | 3,072 rows | [Paired estimators](guides/paired_estimators.md) |
| Mel hard/soft | Same paired inputs, profile `mel` | 4,608 rows | [Paired estimators](guides/paired_estimators.md#mel-hardsoft-comparison) |
| Fixed/moving room scenes | `scenes.json`; Mel or PRA methods | 11 Mel / 12 PRA cases | [Scenes](guides/scenes.md) |
| Causal temporal means | Saved PRA maps, history widths 1/5/15 | Frame and summary CSVs | [Temporal](guides/temporal_latency.md) |
| Estimator compute time | Seeded frames, 6 stages, 2 arrays | 12 timing rows | [Latency](guides/temporal_latency.md#estimator-compute-time) |
| Source height sensitivity | Canonical iPhone playback, UMA16, 80 fixed-horizontal poses | 640 cases / 10,240 selected-frame records | [Height sensitivity](guides/height_sensitivity.md) |
| Source-height real/sim comparison | 9 height takes, same nominal 0.5 m/+30° poses, full source-active matching | 4,728 frames / 15 score-map sets / offline HTML | [Height comparison](guides/height_comparison.md) |
| PhaseNet, trained on simulation | PFFDTD rooms and open scenes, 1,768 poses; needs PyTorch and a GPU | 56,576 clips; predictions per network | [PhaseNet](guides/phasenet.md) |

Rows count frame/method records. Shared or overlapping frames are correlated.
The [reproduction guide](reproduction.md) runs the full set; the
[visualization guide](visualization.md) lists supported plots and exports.
