# Experiment catalog

Each study has its own conditions and comparison evidence. Do not pool dates, implementations,
proxy assumptions or frame counts into one performance claim.

| Study | Public command | Historical evidence | Guide |
|---|---|---|---|
| Static 24 utterances | `bearing static` | `snapshots/v2/libri_pilot_24utt` | [Static](guides/static_geometry.md) |
| Radius/jitter sensitivity | `bearing static` | `snapshots/v2/geometry_sensitivity_24utt` | [Geometry](guides/static_geometry.md) |
| Nominal geometry mismatch | `bearing static --estimator-use-nominal-ring` | `snapshots/v2/geometry_mismatch_24utt` | [Geometry](guides/static_geometry.md) |
| B1/B2 motion | `bearing dynamic` | `snapshots/v2/dynamic_pilot` | [Dynamic](guides/dynamic.md) |
| Room/path expansion | `bearing dynamic` | `snapshots/v2/dynamic_diversity_8sp` | [Dynamic](guides/dynamic.md) |
| RIR interval diagnosis | `bearing dynamic --rir-update-ms-override` | `snapshots/v2/dynamic_convergence_*ms` | [Dynamic](guides/dynamic.md) |
| Spatial second speaker | `bearing interferer` | `snapshots/v2/interferer_pilot` | [Interference](guides/interference_rooms.md) |
| Equal-volume box/L room | `bearing room-shape` | `snapshots/v2/room_shape_probe` | [Rooms](guides/interference_rooms.md) |
| Custom versus PRA | `bearing paired-static --profile meeting` | `snapshots/meeting/static_paired` | [Paired](guides/paired_estimators.md) |
| Mel hard/soft | `bearing paired-static --profile mel` | `snapshots/mel/static_paired` | [Paired](guides/paired_estimators.md) |
| Fixed/moving polygon scenes | `bearing scenes` | `snapshots/meeting`, `snapshots/mel/scene_paired` | [Scenes](guides/scenes.md) |
| Causal temporal map means | `bearing temporal` | `snapshots/meeting/temporal_map_probe` | [Temporal](guides/temporal_latency.md) |
| Estimator implementation timing | `bearing latency` | `snapshots/meeting/latency_audit` | [Latency](guides/temporal_latency.md) |

The earlier eight-utterance static run was superseded by the 24-utterance study and is not a
primary baseline here. Clean sign QA and smoke inputs are functional validation, not robustness
evidence. Dated [readouts](migration.md) retain the original research interpretation.

The migrated numerical checks are in [the validation report](../validation/reproduction_report.json).
Times are host-dependent; adjacent windows are correlated; source-energy activity is an oracle.
