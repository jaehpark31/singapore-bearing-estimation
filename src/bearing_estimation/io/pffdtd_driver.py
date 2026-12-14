"""PFFDTD driver, run by PFFDTD's own Python environment, never imported by this package.

Run as ``python -P pffdtd_driver.py ...`` with PFFDTD's ``python/`` folder on PYTHONPATH:

* ``setup MODEL MATERIALS SIM_DIR FMAX_HZ PPW DURATION_S FCC``: fit each material's 11 octave
  Sabine coefficients to a PFFDTD impedance (or use its frequency-independent normalized
  ``normal_admittance``, if given), voxelize the model and write the engine inputs
  (impulse source, differentiated for single precision; GPU-sorted data, also valid for CPU).
* ``process SIM_DIR FMAX_HZ OUT_NPZ``: integrate with a 10 Hz high-pass, resample to 48 kHz and
  apply a zero-phase 8th-order low-pass at FMAX_HZ; write ``rir`` (receivers × samples, scaled
  so the direct sound of the unit impulse is δ[n − n₀]/(4πr) at 48 kHz, as in pyroomacoustics)
  with ``fs_hz``, grid spacing and time step.
Air absorption is not applied.
"""

import json
import sys
from multiprocessing import shared_memory
from pathlib import Path

import numpy as np

# PFFDTD (2021) uses aliases removed in NumPy 2, and closes shared memory while NumPy views of
# it are alive, which Python 3.12 refuses; the mapping is then freed with the views instead.
(np.float, np.float_, np.bool8) = (float, np.float64, np.bool_)
_close = shared_memory.SharedMemory.close


def _close_when_free(self):
    try:
        _close(self)
    except BufferError:
        pass


shared_memory.SharedMemory.close = _close_when_free


def setup(model, materials, sim_dir, fmax, ppw, duration, fcc):
    from materials.adm_funcs import fit_to_Sabs_oct_11, write_freq_ind_mat_from_Yn
    from sim_setup import sim_setup

    sim_dir = Path(sim_dir)
    mats = sim_dir / "mats"
    mats.mkdir(parents=True, exist_ok=True)
    spec = json.loads(Path(materials).read_text())
    names = [n for n in json.loads(Path(model).read_text())["mats_hash"] if n != "_RIGID"]
    for name in names:
        if name in spec.get("normal_admittance", {}):
            write_freq_ind_mat_from_Yn(
                spec["normal_admittance"][name], filename=mats / f"{name}.h5"
            )
        else:
            fit_to_Sabs_oct_11(
                np.array(spec["sabine_absorption"][name]), filename=mats / f"{name}.h5"
            )
    sim_setup(
        insig_type="impulse",
        fmax=float(fmax),
        PPW=float(ppw),
        save_folder=str(sim_dir),
        save_folder_gpu=str(sim_dir),
        model_json_file=str(model),
        mat_folder=str(mats),
        mat_files_dict={name: f"{name}.h5" for name in names},
        duration=float(duration),
        diff_source=True,
        fcc_flag=fcc == "true",
        compress=0,
    )


def process(sim_dir, fmax, out):
    import h5py
    from fdtd.process_outputs import ProcessOutputs

    sim_dir = Path(sim_dir)
    outputs = ProcessOutputs(sim_dir)
    outputs.initial_process(fcut=10.0, N_order=4)
    outputs.resample(48e3)
    outputs.apply_lowpass(fcut=float(fmax), N_order=8, symmetric=True)
    with h5py.File(sim_dir / "sim_consts.h5", "r") as consts:
        (h, ts, c) = (consts["h"][()], consts["Ts"][()], consts["c"][()])
    # Resampling keeps sample values, so a δ[n] input's spectrum shrinks by 48 kHz / (1/Ts);
    # rescale to the δ[n]/(4πr) direct-sound convention at 48 kHz, independent of the grid.
    np.savez_compressed(
        out,
        rir=(outputs.r_out_f / (ts * 48e3)).astype(np.float32),
        fs_hz=48000,
        fmax_hz=float(fmax),
        grid_spacing_m=h,
        time_step_s=ts,
        sound_speed_m_s=c,
    )


if __name__ == "__main__":
    {"setup": setup, "process": process}[sys.argv[1]](*sys.argv[2:])
