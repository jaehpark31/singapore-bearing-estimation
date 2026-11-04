# Reproduce results

Complete [setup](onboarding.md) and run commands from the repository root.
Use the bundled inputs and tracked settings, and choose a new output directory for each run.

## One complete experiment

This example reproduces the Mel comparison and generates its condition heatmap:

```sh
bearing paired-static --profile mel --output outputs/reproduction/mel-001
bearing compare --expected results/simulation/mel_static/frames.csv --actual outputs/reproduction/mel-001/frames.csv
bearing plot --run outputs/reproduction/mel-001 --kind conditions --method mel_soft --output outputs/reproduction/mel-figures-001
```

Expect 4,608 result rows and comparison `status: passed`.
Open `outputs/reproduction/mel-figures-001/conditions.png`.
The output also includes `conditions.pdf` and the values in `condition_comparison.csv`.

Choose other individual experiments from the [catalog](experiment_catalog.md).

## All experiments

```sh
python scripts/reproduce.py --output outputs/reproduce/run-001
```

This runs static/geometry, motion, interference, room shape, custom/PRA, Mel, room scenes,
RIR interval comparisons and temporal map averaging. The numerical comparison covers
36 result sets / 105,493 frame/method records. Allow several minutes or more, depending on CPU.

Read `outputs/reproduce/run-001/comparison_report.json` for the compared fields and differences.
To compare the same completed runs again:

```sh
python scripts/reproduce.py --output outputs/reproduce/run-001 --compare-only
```

For compute-time measurements, run the [latency experiment](guides/temporal_latency.md#estimator-compute-time)
separately after other jobs finish.

## Check a result

MAE is the mean circular angle error in degrees; lower values indicate smaller errors.

- `frames.csv`: estimates, truth and per-frame errors.
- Summary CSVs: speaker/condition or scene averages and percentiles.
- `manifest.json`, `run.json`: settings, source hashes and environment.
- [Plots and animations](visualization.md): maps, trajectories, conditions and room views.

The comparison checks selected numeric fields against the reference CSVs with absolute tolerance
`1e-10`. Missing/duplicate records fail. Timings vary with the host and are excluded.
Use `--allow-subset` only for an intentionally reduced example.

If a comparison fails, check versions, input hashes, settings, seed and frame selection first.
The motion study requires the documented RIR interval override. See [troubleshooting](troubleshooting.md).

## First source-height real/simulation comparison

The [height comparison guide](guides/height_comparison.md) reproduces the retained
2026-11-03 real captures and matched full-active simulations from the registered data.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/reproduce_height.py --output outputs/reproduction/height-001
```

Expect 4,728 frame records (3,420 real + 1,308 simulated), 15 bitwise-identical raw
map/grid arrays, and matching take/height summaries. Compute times and figure styling
are excluded. Redraw commands read retained evidence without requiring deleted outputs folders.
Use `--compare-only` to check an existing completed reproduction without running estimators again.
