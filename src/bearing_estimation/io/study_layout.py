"""One on-disk format for computed and retained real-world study results."""

NAMES = {
    "conditions": "recorded_conditions",
    "simulations": "simulated_unobstructed_references",
    "summary": "recorded_dataset_analysis_summary.json",
    "metrics": "pra_srp_phat_condition_and_frequency_metrics.csv",
    "acquisition": "recording_quality_and_source_alignment.csv",
    "simulation_metrics": "unobstructed_reference_model_metrics.csv",
    "frames": "pra_srp_phat_frame_estimates.csv",
    "scores": "azimuth_candidate_score_maps.npz",
    "band_summary": "bearing_statistics.json",
    "metadata": "bearing_analysis_metadata.json",
    "preview": "normalized_listening_preview.wav",
    "alignment": "source_alignment.json",
    "alignment_evidence": "source_envelope_alignment_evidence.npz",
    "signal": "recorded_spectra_and_relative_delays.npz",
    "replay": "azimuth_playback.html",
}

FIGURES = {
    "tracks": "azimuth_tracks_all_conditions.png",
    "maps": "srp_phat_azimuth_score_maps.png",
    "alignment": "recording_to_source_envelope_alignment.png",
    "signal": "recorded_spectra_and_gcc_phat_relative_delays.png",
    "bands": "frequency_band_azimuth_deviation_and_spread.png",
}


def band_folder(name):
    return {
        "broadband": "300-4000Hz",
        "low": "300-1000Hz",
        "mid": "1000-2000Hz",
        "high": "2000-4000Hz",
    }[name]
