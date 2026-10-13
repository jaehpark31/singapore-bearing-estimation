# Reproduce and compare historical evidence

Complete [onboarding](onboarding.md). Run from the repository root. Use a new run ID every time.
All input utterances, seeds, settings and proxy evidence must match the selected study.

## One study

Choose the command from the [catalog](experiment_catalog.md) or a purpose-specific guide.
For the full Mel comparison:

```sh
bearing paired-static --profile mel --baseline snapshots/meeting/static_paired/frames.csv --output outputs/reproduction/mel-001
bearing compare --expected snapshots/mel/static_paired/frames.csv --actual outputs/reproduction/mel-001/frames.csv
```

Expect 4,608 matched method/frame records, 1,536 checked custom baseline peaks and `status: passed`.
The comparison reports keys, fields, tolerance and maximum numeric differences. Historical method
labels/estimate column names and speech basenames are normalized; rows are never silently dropped.

## Every supported historical numerical suite

```sh
python scripts/reproduce.py --output outputs/reproduce/run-001
```

This runs static, geometric sensitivity/mismatch, B1/B2 and expanded motion, spatial interference,
box/L room, custom/PRA paired static, Mel paired static, meeting/Mel polygonal scenes, three RIR
interval checks and the four-scene causal map analysis. It then compares each result against its
own snapshot and writes `outputs/reproduce/run-001/comparison_report.json`.

Allow several minutes or more depending on CPU and RIR cost. It is a full scientific regression,
not the quickstart and not a per-PR requirement. It does not compare computation timings.
You can recheck already completed suite outputs without recomputing:

```sh
python scripts/reproduce.py --output outputs/reproduce/run-001 --compare-only
```

The repository's [validation report](../validation/reproduction_report.json) records the actual
checked suites and environment after migration. Do not infer a successful check from a historical
`verification.json` alone.

## Numeric equality and failures

Default absolute tolerance is `1e-10` for selected numeric CSV fields; discrete estimated angles
must agree. Timing and private paths are excluded. Duplicate or missing identity keys fail.
`--allow-subset` is only for an explicitly declared small check, never a complete reproduction.

If a result differs, retain both runs and examine the first differing case. Verify Python/library
versions, native fixture hashes, conditions, selected utterances/windows, noise seed and RIR override.
Compiled-library/platform changes can need investigation; do not hide an angular peak change by
loosening tolerance or overwrite the snapshot without review.

## Inspect and share

Keep CSV/NPZ/manifest/run identity together. Use [visualization](visualization.md) to regenerate
figures from the saved data. Share selected evidence with the PR; new exploratory work belongs in
a new configuration/run, not in the old study's folder. See [CONTRIBUTING](../CONTRIBUTING.md).
