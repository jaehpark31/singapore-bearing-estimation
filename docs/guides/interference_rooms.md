# Spatial interference and irregular-room checks

Prerequisite: [onboarding](../onboarding.md). These are two separate studies.

## Second spatial speaker

```sh
bearing interferer --config configs/interferer_pilot.json --subset-manifest data/fixtures/librispeech_dev_clean_subset/manifest.json --output outputs/interferer/run-001
bearing compare --expected snapshots/v2/interferer_pilot/frames.csv --actual outputs/interferer/run-001/frames.csv --fields clean_estimate_deg mixed_estimate_deg clean_target_error_deg mixed_target_error_deg mixed_interferer_error_deg mixed_srp_confidence
bearing plot --run outputs/interferer/run-001 --kind summary --output outputs/interferer/figures-001
```

Expect 640 records and 64 per-scene rows. The target and other speaker have separate utterances
and separate source RIRs; TIR is target-active global power. This differs physically from additive
independent-channel sensor noise. Check source IDs/hashes, pair offsets/seeds and achieved TIR.
There is no deployed source-selection/VAD guarantee from these few scripted pairs.

## Volume-matched box versus L-shaped room

```sh
bearing room-shape --data data/fixtures/librispeech_dev_clean_subset --output outputs/room-shape/run-001
bearing compare --expected snapshots/v2/room_shape_probe/frames.csv --actual outputs/room-shape/run-001/frames.csv
```

Expect 480 records: two rooms × eight speakers × two arrays × 15 selected windows. Both rooms have
90 m³ volume with the same receiver/source pose and absorption. This is a functional shape check,
not general evidence about all nonrectangular rooms. `--frames-per-file 3` makes a separate small
96-record check. Next: [polygonal fixed/moving scenes](scenes.md).
