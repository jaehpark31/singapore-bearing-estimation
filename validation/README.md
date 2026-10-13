# Migration validation

The full migration check compared 36 numerical result sets and 105,493 method/frame records
against the original snapshots, with zero maximum difference in the checked fields.
See [reproduction_report.json](reproduction_report.json) for identity keys, fields, file hashes,
settings and versions. Records from overlapping windows are correlated, not independent trials.

[checks.json](checks.json) records unit tests, fixture integrity, small documented commands,
graphics/export validation and clean-checkout status. Historical computation timings are excluded
from equality; current stage timing is a separate host-specific measurement.

The [source inventory](source_inventory.tsv) documents 446 considered Codex assets. The archive's
`snapshots/origin_manifest.json` separately identifies the 160 selected numerical artifacts.

Do not infer remote CI success from local tests. Current remote results are visible in the
repository's Actions page; any pending checks are explicitly marked in the recorded validation.
