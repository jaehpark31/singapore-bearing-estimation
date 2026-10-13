# What the evidence establishes

The code supports controlled simulation and implementation comparisons. It does not establish
complete device or robot performance.

- UMA-16 coordinate geometry is documented; its actual RAW USB channel map and calibration are
  not validated here. The seven-microphone UMA-8 ring is assumed, not product CAD or a measurement.
- Receivers are ideal omnidirectional synchronized channels. The model omits enclosure response,
  body scattering/shadowing, structure-borne vibration, diffraction, diffuse scattering and
  measured room/device transfer functions.
- Moving RIRs are a quasi-static emission-time overlap-add approximation. Doppler and exact
  retarded-time moving-receiver propagation are omitted. Frame truth is evaluated at window centre.
- Independent-channel white/pink/tonal/impulsive perturbations are sensor stress models. A separate
  spatial speech interferer has its own source RIR. Neither is recorded cart/Go1 ego-noise.
- Oracle source activity is used for scoring and SNR calibration, not an operational detector.
  Source-absent false alarms and deployed VAD performance remain future evaluation.
- Overlapping windows are correlated. Per-frame percentiles are descriptive; selected speakers,
  rooms and scripted paths do not support population-level product rankings.
- Mel hard can worsen results; Mel soft also has failure conditions. Keep both improvements and
  degradations. Causal map means are training-free, not results from a trained neural model.
- Score normalization is per frame for display/temporal comparison, not a calibrated probability.
  The custom peak margin is an uncalibrated heuristic and is not comparable across arbitrary arrays.
- Estimator timings exclude acquisition, resampling, rendering, VAD, USB, OS scheduling,
  communications and robot actuation. A compute time below a hop is not end-to-end real-time proof.

The existing [research roadmap](../ROADMAP.md) distinguishes pending work from implemented studies.
