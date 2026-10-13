# Working together

## Start a task

1. Read the [catalog](docs/experiment_catalog.md) and [limitations](docs/limitations.md).
2. Open an issue stating the research question or concrete defect, expected behavior and inputs.
3. Start a descriptive branch from current main, for example `mel-noise-comparison`.
4. Follow [onboarding](docs/onboarding.md) in your own environment.

## Change and verify

Keep implementation cleanup, algorithm changes and experiment-condition changes distinguishable.
When behavior should stay the same, compare identical waveform/RIR/noise/frame inputs and saved
numeric evidence. A changed result needs an explanation; do not silently refresh a baseline.

```sh
python -m unittest discover -s tests -v
ruff check src tests scripts
ruff format --check src tests scripts
python scripts/check_docs.py
```

Run the relevant purpose-specific guide and a keyed comparison for changes to numerical code.
For figures, check saved map/peak consistency and open the produced PNG. For GIF/MP4, check
duration, dimensions, frame selection and decoding. Full studies need not run on every PR,
but the PR must identify what was checked and any remaining limits.

## Keep runs reproducible

Use `outputs/<experiment>/<run-id>/`. Do not reuse another collaborator's directory.
The CLI refuses nonempty run directories and protects source/data/snapshot locations.
Keep `run.json`, manifest, exact config/input hashes, seed and the result files together.
Commit code/config/doc changes; generated output is ignored. If a run has uncommitted source,
record that state. Share a selected result bundle explicitly rather than adding every generated
image or waveform to Git.

`snapshots/` is historical comparison evidence. Updating it requires a separate PR with the
scientific reason, original and replacement hashes, input/config identity and numeric differences.
Neighboring windows remain correlated; oracle activity is never a deployed VAD; a synthetic ring
is always identified as a proxy. Timings specify what is included.

## Review and merge

Include in the PR:

- Problem/research question and resulting behavior.
- Experiment ID, command, inputs/config/seed and relevant commit/run record.
- Tests and numeric comparison, plus selected visual evidence when relevant.
- Interpretation, changed assumptions and limitations.

Ask another collaborator to review, address feedback and pass CI before merging to main.
The intended minimum is one reviewer. Private branch-protection enforcement depends on the
account's GitHub plan; this document is the operating rule even when automatic enforcement is
unavailable. Add actual GitHub handles to CODEOWNERS only after responsibilities are agreed.

Collaborator invitations are managed by the repository owner. Do not put passwords or tokens
in issues, run manifests, configuration files or commits.
