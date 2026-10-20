# USB microphone recording without a GUI

The hardware recordings and validation checks reported here were run locally on the user's MacBook running macOS.

This is the basic script used on 2026-10-16 to receive each array's USB input
channels and save a short recording. It lists devices, records a unique matching
input, and saves a multichannel WAV with signal-level diagnostics. Run from the
repository root; no installation of `bearing` or pyroomacoustics is needed.

## Install the recording dependencies

For a fresh Python 3.12 environment:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-recording.txt
```

If the repository's `.venv` already exists and you use `uv`:

```sh
uv pip install --python .venv/bin/python -r requirements-recording.txt
```

macOS uses Core Audio; allow microphone access for the launching application when
prompted. On Ubuntu, PortAudio may require `sudo apt install libportaudio2` before
installing the Python dependencies. macOS recordings have been verified on the
actual devices; the Ubuntu commands have not yet been verified on the experiment PC.

## List inputs and record

List inputs without recording:

```sh
.venv/bin/python scripts/record_microphone.py --list
```

Connect UMA-16 v2 and record all sixteen inputs:

```sh
.venv/bin/python scripts/record_microphone.py --device UMA16 --channels 16 --seconds 10 --countdown 5
```

The script selects exactly one input containing `UMA16`, verifies 16-channel/48 kHz
support, records ten seconds, and saves `recording.wav` (24-bit PCM, original channel
order), `report.json`, `waveforms.png`, and (when nonzero audio is captured)
`preview_mono_normalized.wav` under a new
`outputs/hardware_onboarding/<UTC timestamp>/` directory. Matplotlib is optional.
The default countdown is three seconds; the example uses five. Speak after
`RECORDING` appears. For a longer retry:

```sh
.venv/bin/python scripts/record_microphone.py --seconds 20 --countdown 5
```

### Run directly in an IDE terminal for phone playback

From the repository root, run:

```sh
.venv/bin/python scripts/record_microphone.py --device UMA16 --channels 16 --seconds 30 --countdown 5 --wait-for-enter --playback
```

Prepare the WAV at the beginning on the phone, then press Enter in the terminal.
The script prints a five-second countdown. When `RECORDING / 녹음 시작` and the playback
instruction appear, start the phone WAV once. Keep the phone in place and remain quiet
until the displayed recording time ends. The script shows approximate seconds remaining,
then saves the same WAV, diagnostics and plots as above. `--playback` changes the instructions;
it does not play audio automatically. Ctrl+C cancels the capture without saving a WAV.

`report.json` also records `capture_mode`, `countdown_s` and `host_capture_request_utc`.
The host request time and displayed timer are not sample timestamps. Align the played
utterance from the recorded waveform during offline analysis.
Use [`bearing inspect-recording`](hardware_experiment.md#녹음의-재생-구간과-레벨-검사)
to inspect a captured WAV against its reference and an explicitly chosen background interval.

### Record background without playback or speech

Use `--background` for a separate ambient recording at the same fixed placement:

```sh
.venv/bin/python scripts/record_microphone.py --device UMA16 --channels 16 --seconds 15 --countdown 5 --wait-for-enter --background --output outputs/hardware_background/<run>
```

After Enter and the countdown, keep the arrangement in place and remain quiet.
This mode does not prompt speech or phone playback and saves `capture_mode: background_only`.
It preserves the original channel samples in `recording.wav`; the optional normalized
preview remains for listening only. `--background` and `--playback` are mutually exclusive.

### Identify the current run and choose its folder

The default folder name is generated at capture start in **UTC**, with `Z` indicating UTC.
For example, `20261020T072922.565089Z` means 2026-10-20 07:29:22 UTC, or **16:29:22 KST**.
It is a run ID, not a prerecorded output path. The terminal now prints the run ID,
UTC and Korean capture request times, and the output directory before `RECORDING`.
`Saved:`, `Listen:` and `Waveforms:` refer to files written in that same directory.

For a more recognizable name, append an explicit new directory:

```sh
.venv/bin/python scripts/record_microphone.py --device UMA16 --channels 16 --seconds 30 --countdown 5 --wait-for-enter --playback --output outputs/hardware_onboarding/front-left-45deg-001
```

Use a new run ID for every take. An existing directory is rejected before the countdown;
old recordings are never overwritten. `report.json` records `run_id`, the project-relative
`output_directory`, `host_capture_request_utc` and `host_capture_request_kst`.

Each waveform channel has its own vertical scale so quiet signals remain visible;
use the printed RMS/peak values to compare levels across channels. The mono preview
uses the channel with the highest RMS and normalizes its peak for convenient playback.
Use the original `recording.wav` for all array processing; the preview is for listening only.

### UMA-8 v2

For UMA-8, first confirm RAW mode and eight exposed input channels, then pass the
exact unique device-name substring with `--device NAME --channels 8`. Do not treat
an exposed channel count as proof that every channel is a populated microphone.

On the UMA-8 v2 checked on 2026-10-16, the factory DSP device appeared as
`miniDSP VocalFusion Spk (UAC2.0)` with two inputs. The vendor's macOS
`miniDSP USB DFU` tool successfully installed `micArray_vf_raw_v1.3_up.bin`
from the `micArray_VF_v1.4` download. Audio MIDI Setup then showed
`micArray RAW SPK`, eight inputs, 48 kHz, and 24-bit integer audio.
The archive also contains `micArray_vf_spk_v1.4_up.bin` for DSP mode;
this is a different mode, not a newer replacement for the RAW image.
Do not disconnect USB during a firmware update. Use the vendor's instructions
for the actual device; the bundled Readme contains older example filenames.

Record from that RAW device:

```sh
.venv/bin/python scripts/record_microphone.py --device "micArray RAW SPK" --channels 8 --seconds 10 --countdown 5
```

UMA-8 has seven onboard microphones and one spare PDM input. Verify channel mapping
before localization; a spare input is not an eighth onboard microphone.

This is an input health check, not direction estimation or geometry calibration.
RMS/peak values show signal levels, not a hardware pass/fail certificate. Check
the recorded waveform and stream status before using a take for localization.
The script fails rather than silently falling back to the laptop microphone.

Continue with the [UMA-16 experiment plan](hardware_experiment.md) for placement metadata,
channel mapping, recorded-WAV analysis, 3D playback and matched sim-to-real comparison.
The default public estimator is now pyroomacoustics SRP-PHAT (`pra`); the recorded `baseline`
label still identifies the historical custom implementation.

## Use eight of the UMA-16 channels

Keep `--channels 16` when recording UMA-16 and select the desired eight channels
in Python afterwards. `--channels` specifies the number of inputs opened on the
device; it is not a list of arbitrary microphones to enable.

For example, after loading a 16-channel WAV as an array shaped `(samples, 16)`:

```python
import numpy as np
import soundfile as sf

audio16, sample_rate = sf.read("outputs/hardware_onboarding/<run>/recording.wav", always_2d=True)
selected_usb_channels = np.array([1, 3, 5, 7, 9, 11, 13, 15])  # one-based USB channel numbers
audio8 = audio16[:, selected_usb_channels - 1]  # NumPy indices are zero-based
```

The eight numbers are an indexing example, not a recommended spatial arrangement.
After verifying USB channel-to-position mapping, pass the selected microphones'
coordinates in exactly this same order to the estimator. Compare array aperture and
layout as well as channel count. This selection leaves the 16-channel USB stream
and microphone power state unchanged; it reduces the data used in later processing.
Do not represent software selection as a measured reduction in device power or USB traffic.

The tested recording script is kept focused on acquisition. The snippet above
illustrates later array selection; it does not implement direction estimation.

Manufacturer references: [UMA-16 v2 manual](https://www.minidsp.com/images/documents/UMA-16%20v2%20User%20Manual.pdf)
(42 mm grid and sixteen raw USB channels) and
[UMA-8 v2 manual](https://www.minidsp.com/images/documents/UMA-8%20v2%20User%20manual.pdf)
(DSP/RAW modes and the spare input).

## Session checkpoint: 2026-10-16

Verified on macOS with Python 3.12.14, sounddevice 0.5.6, soundfile 0.14.0,
and NumPy 2.5.3. `requirements-recording.txt` pins these recording dependencies
and Matplotlib 3.11.2, which generated the channel waveforms.

| Device | Recording verified | Local run under `outputs/hardware_onboarding/` |
|---|---|---|
| UMA-16 v2 (`UMA16v2`) | 16 channels, 48 kHz, 24-bit PCM, 20 seconds; every channel has signal; no clipping or reported stream error | `20261016T091919.912208Z` |
| UMA-8 v2 (`micArray RAW SPK`) | 8 channels, 48 kHz, 24-bit PCM, 10 seconds; channels 1–7 have signal, channel 8 is near silent; no clipping or reported stream error | `20261016T093109.318939Z` |

These WAVs and diagnostics remain local generated output and are not committed to Git.
Near-silence on UMA-8 channel 8 is consistent with a spare input, but does not by itself
establish the physical microphone-to-channel map.

Resume the UMA-16 check with only that device connected:

```sh
.venv/bin/python scripts/record_microphone.py --device UMA16 --channels 16 --seconds 10 --countdown 5
```

Resume the UMA-8 check in its current RAW mode:

```sh
.venv/bin/python scripts/record_microphone.py --device "micArray RAW SPK" --channels 8 --seconds 10 --countdown 5
```

Next localization work requires verifying USB channel-to-position mapping. UMA-16's
documented 42 mm grid supports coordinate construction; UMA-8's exact port positions
remain unverified. Future channel-count comparisons can reuse one UMA-16 recording,
passing selected channels and their matching coordinates to the estimator. Record the
chosen subset and array aperture so changes in geometry are not mistaken for effects
of microphone count alone. Direction estimation and channel-subset selection have not
been implemented in this recording script.
