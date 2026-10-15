# Codebase notes

- This package runs pyroomacoustics microphone-array bearing-estimation experiments.
- Put generated runs and figures under a new `outputs/<experiment>/<run-id>/` directory.
- Keep numerical kernels, experiment orchestration, evaluation, IO and visualization separate.
- Use explicit units, seeds, input selection, geometry assumptions and frame-centre truth.
- Use the installed package/CLI; avoid private host paths and `sys.path` patches.
- Run relevant tests and affected experiment commands; inspect changed graphics.
- Update the corresponding user guide when commands, settings or outputs change.
