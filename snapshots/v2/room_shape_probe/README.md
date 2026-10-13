# 3D room-shape functional probe — 2026-09-29

The command below compared a 6×5×3 m rectangular room with an extruded L-shaped room. Both have 90 m³ volume, uniform wall absorption 0.35, reflection order 2, the same 3D source `(4.5, 1.5, 1.6)` m and receiver `(3, 2, 1.2)` m, and the same eight verified LibriSpeech speakers. The L-shaped room has a different outline; its generated RIR lengths (about 2,250 samples) differ from the box (about 1,970 samples). `pyroomacoustics.Room.from_corners(...).extrude(3.0)` generated the 3D L shape. This establishes that the simulation pipeline can vary 3D room geometry while holding the direct source–array geometry fixed.

```sh
.venv/bin/python -m task23_v2.room_shape_probe \
  --data data/librispeech_dev_clean_subset \
  --output results/room_shape_probe
```

| Room | Geometry | Mean per-speaker MAE | Frame p90, descriptive |
|---|---|---:|---:|
| Box | documented UMA-16 geometry | 1.21° | 2.43° |
| Box | assumed seven-mic 36 mm ring (`uma8_proxy`) | 1.87° | 3.57° |
| L shape | documented UMA-16 geometry | 1.37° | 4.43° |
| L shape | assumed seven-mic 36 mm ring (`uma8_proxy`) | 1.67° | 4.43° |

These are **eight speakers × one two-second utterance × 15 correlated frames**, at **one source/receiver pose, no added noise, and low reflection order**. They are a functional and paired room-geometry check, **not** evidence that either device is robust in irregular rooms or that one room shape is easier. No measured RT60, occlusion, diffraction, microphone response, Go1 body, or field recording is represented. The closely matched easy-case errors also show why broader position and acoustic stress conditions are required for a useful device choice. Detailed input hashes and coordinates are in `manifest.json`; per-speaker data are in `per_speaker.csv`.
