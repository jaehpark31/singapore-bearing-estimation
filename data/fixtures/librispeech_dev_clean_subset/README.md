# LibriSpeech dev-clean pilot subset

Source: [OpenSLR SLR12](https://www.openslr.org/12/) / `dev-clean.tar.gz`, downloaded from the official [EU mirror](https://openslr.elda.org/resources/12/dev-clean.tar.gz) on 2026-09-29. The full archive MD5 matched OpenSLR's published value, `42e2234ba48799c1f50f24a7926300a1`, before extraction.

This small pilot subset contains 24 original FLAC utterances: three each from speaker IDs 84, 1673, 1988, 2277, 174, 1272, 2086, and 2803. The first four have female labels and the latter four male labels in the original `SPEAKERS.TXT`. For each fixed speaker, the first three files encountered in archive order with 5–12 seconds of 16 kHz mono audio were selected. Total duration is 175.22 seconds. The original chapter and utterance IDs, individual SHA-256 hashes, and audio properties are in `manifest.json`.

All 24 FLAC files were fully decoded with `soundfile 0.14.0`, checked against the recorded sample counts, and verified to contain nonzero finite audio. Run `shasum -a 256 -c SHA256SUMS` from this folder to check the retained files. The full archive was removed after validation.

LibriSpeech is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The corpus's own notice is preserved in `LICENSE.TXT`; its speaker metadata is preserved in `SPEAKERS.TXT`. This subset is for a controlled simulation pilot and does not represent field recordings or the full corpus distribution.
