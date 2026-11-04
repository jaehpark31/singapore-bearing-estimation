# Inputs, attribution and restoration

## Fixed LibriSpeech simulation inputs

The repository contains an unchanged 24-utterance selection from OpenSLR SLR12 LibriSpeech
`dev-clean`, 8 speakers × 3 utterances, original 16 kHz mono FLAC, about 3 MiB.

- Credit: **LibriSpeech (c) 2014 by Vassil Panayotov**.
- Source: <https://www.openslr.org/12/>.
- License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Original notice: `data/simulation/librispeech_dev_clean_subset/LICENSE.TXT`.
- Manifest: archive URL/MD5, exact members, utterance/speaker IDs, file SHA-256, format and selection.

The subset balanced the official speaker sex labels and selected the first three
archive-order 5–12 s mono utterances per chosen speaker after verifying the full archive.
Reproduction now uses the pinned **exact members**, not a fresh search for suitable files.

```sh
bearing verify-data
```

Expect 24 utterances, 8 speakers, passed. See [onboarding](onboarding.md#3-verify-the-inputs)
for installation. The fixed subset itself is unchanged. Simulation preprocessing creates
resampled/excerpted/normalized waveforms and records the input hashes and effective settings.

## Restore missing speech files

Download `dev-clean.tar.gz` from the archive URL in the fixture manifest and save it under
`data/raw/`, then run:

```sh
bearing restore-data --archive data/raw/dev-clean.tar.gz
bearing verify-data
```

The restore command checks the pinned archive MD5 and extracts only the 24 named utterances.

## Signal and geometry provenance

Mono speech is downmixed if needed, rationally resampled, zero-mean and peak-normalized.
Resampling to 48 kHz does not create speech information above the original Nyquist frequency.
Dynamic B1/B2 uses continuous first-three-second speech, padded if needed; paired/static scene
profiles follow their configured excerpt/tile rules. These are distinct declared experiments.

UMA-16 uses the project's documented geometric coordinates. UMA-8 acoustic-port coordinates and
RAW channel mapping are unverified: the seven-microphone ring remains a proxy. Input fixture,
geometric assumptions and code licensing are separate. See [NOTICE](../NOTICE.md).

## Real-world recordings and new inputs

The [2026-10-20 UMA16 collection](../data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/README.md) records the actual room,
source provenance, acquisition specifications, eight conditions and calibration limits.
Curated field recordings live under `data/realworld/<site>/<capture-date>_<devices>/`.
Keep collection specifications with the inputs; preserve registered originals and hashes.
The dataset ID/version remain stable across a folder rename. Historical `original_path` fields
record where capture occurred; current registered `path`/`wav` fields are dataset-relative.

Analyses live separately under `results/realworld/<site>/<analysis-date>_<task>_<purpose>/`.
Their manifests identify the exact input dataset/version/root/hash and analysis date/task/purpose.
Independent simulations use `data/simulation/` for pinned inputs and `results/simulation/` for results.
Reviewed results retain the same native format produced under `outputs/<experiment>/<run-id>/`.

Keep downloaded source archives under ignored `data/raw/`. Document origin, permission,
IDs, hashes, format, calibration and clock alignment for each new dataset. Use a separate
configuration and run ID. Before learned models, split speaker/room/trajectory/noise recordings
between tuning and final evaluation. Keep the existing fixed LibriSpeech subset unchanged.

## Source-height capture (2026-11-03)

The [height dataset](../data/realworld/kaist-e3-cs-2nd-room0/2026-11-03_uma16-iphone16-height/README.md) preserves nine original 16-channel takes,
collection records, the unchanged canonical stimulus and confirmed channel geometry.
Dataset `uma16_height_20261103` v1.0.0 has 43 registered files and no separate background.
Exact per-take source coordinates and uncertainties remain unmeasured; target coordinates are not promoted to truth.
The [retained analysis](../results/realworld/kaist-e3-cs-2nd-room0/2026-11-03_srp-phat_source-height-sensitivity/README.md) links the data manifest and reproduction report.
Use `scripts/reproduce_height.py` or the installed height CLI; historical outputs paths in original capture/run records are provenance only.
