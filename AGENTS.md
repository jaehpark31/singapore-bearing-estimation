# Repository working rules

- This repository contains pyroomacoustics v2 and later bearing-estimation research.
- Preserve `snapshots/` and bundled fixture bytes; treat them as read-only evidence during normal work.
- Put generated work under a new `outputs/<experiment>/<run-id>/` directory.
- Keep numerical kernels, orchestration, evaluation, IO and result-only visualization separate.
- Preserve render/estimator geometry differences, input selection, seeds, frame centre times and
  oracle scoring semantics when refactoring. Explain result changes with paired evidence.
- Do not introduce private host paths or `sys.path` patches. Use the installed package/CLI.
- Run relevant unit tests and the affected numeric reproduction. Open representative graphics.
- Update the purpose-specific user guide when commands, configuration or outputs change.
- Use the existing module/Matplotlib/Pillow conventions unless a measured need justifies a change.
- Keep proxy/geometry evidence and timing scope explicit. Do not present simulations as device measurements.
- After the initial import, use task branches and reviewed PRs; do not silently rewrite main or historical baselines.
