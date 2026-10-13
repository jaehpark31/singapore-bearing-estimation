# Research roadmap

This is a list of follow-up work, not implemented capabilities or accepted success thresholds.

1. Verify actual UMA-8 microphone coordinates, RAW channel mapping and calibration; replace proxy
   assumptions through a new versioned configuration and paired rerun.
2. Expand speakers, rooms, trajectories, speeds and noise types; separate tuning and final evaluation
   by speaker/room/trajectory/noise recording.
3. Collect actual synchronized multichannel data, room responses and cart/Go1 noise. Test body
   shadowing, structure-borne noise and transfer from simulation to hardware.
4. Add an operational activity detector and source-absent false-alarm evaluation. Keep the current
   oracle only for controlled scoring/calibration.
5. Evaluate finer RIR time steps and pose/audio timing alignment. Measure end-to-end acquisition,
   scheduling and communication latency on the target device.
6. Compare alternative spectral reliability weights. Treat Mel soft's improvements and failures as
   exploratory evidence; do not select a method solely from a favorable scene.
7. Consider learned map processing only with explicit data splits, classical baselines and a measured
   extra accuracy/latency benefit. The current temporal mean is training-free.
