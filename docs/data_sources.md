# Inputs, attribution and restoration

## LibriSpeech fixture

The repository contains an unchanged 24-utterance selection from OpenSLR SLR12 LibriSpeech
`dev-clean`, 8 speakers × 3 utterances, original 16 kHz mono FLAC, about 3 MiB.

- Credit: **LibriSpeech (c) 2014 by Vassil Panayotov**.
- Source: <https://www.openslr.org/12/>.
- License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Original notice: `data/fixtures/librispeech_dev_clean_subset/LICENSE.TXT`.
- Manifest: archive URL/MD5, exact members, utterance/speaker IDs, file SHA-256, format and selection.

The historical subset balanced the official speaker sex labels and selected the first three
archive-order 5–12 s mono utterances per chosen speaker after verifying the full archive.
Reproduction now uses the pinned **exact members**, not a fresh search for suitable files.

```sh
bearing verify-data
```

Expect 24 utterances, 8 speakers, passed. See [onboarding](onboarding.md#3-verify-the-exact-input-fixture)
for archive restoration. The fixture itself is unchanged. Simulation preprocessing creates
resampled/excerpted/normalized waveforms and records the input hashes and effective settings.

## Signal and geometry provenance

Mono speech is downmixed if needed, rationally resampled, zero-mean and peak-normalized.
Resampling to 48 kHz does not create speech information above the original Nyquist frequency.
Dynamic B1/B2 uses continuous first-three-second speech, padded if needed; paired/static scene
profiles follow their historical excerpt/tile rules. These are distinct declared experiments.

UMA-16 uses the project's documented geometric coordinates. UMA-8 acoustic-port coordinates and
RAW channel mapping are unverified: the seven-microphone ring remains a proxy. Input fixture,
geometric assumptions and code licensing are separate. See [NOTICE](../NOTICE.md).

## New data

Keep full archives and field recordings under ignored `data/raw/`. Document origin, permission,
IDs, hashes, format, calibration and clock alignment. Use a separate configuration and run ID.
Before learned models, split speaker/room/trajectory/noise recordings between tuning and final
evaluation. Do not overwrite the fixture or relabel new data as historical reproduction.
