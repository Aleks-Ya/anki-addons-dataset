# Versioning

The dataset has its own version, `MAJOR.MINOR`, independent of the version of the code that builds it. Every
snapshot's `metadata.json` records it as `dataset_version`. Back to the
[dataset card](https://huggingface.co/datasets/Ya-Alex/anki-addons).

- **MAJOR** goes up on a breaking change to anything published: a table, config, column or file path is removed
  or renamed, a column's type changes, or a value's meaning changes.
- **MINOR** goes up on an additive change: a new table, config, column, file or value.
- A new snapshot, or the history regenerated without a schema change, changes neither.

A monthly release regenerates `history/` too, so all its snapshots share one schema with `latest/`. A daily update
regenerates only `latest/`, so after a code change since the last monthly release `latest/` can be on a newer dataset
version than `history/` (each snapshot's `metadata.json` names its own) until the next monthly release regenerates
them all, or a [reprocess](../dataset-release.md#reprocess-the-history) does.

## Revisions
| Revision                                    | Updated                                                   | Use it for                               |
|---------------------------------------------|-----------------------------------------------------------|------------------------------------------|
| `main`                                      | every upload, daily ones included                         | always the newest, may break             |
| branch `v1`, `v2`, ...                      | every upload, daily ones included, while that MAJOR is current, then frozen | new data without breaking changes |
| tag `v1.0-2026-11-01` (version-snapshot)    | never; one per monthly snapshot, a re-upload of the same snapshot adds `-2`, `-3`... | reproducing a result exactly |

How to load a revision: the [dataset card](https://huggingface.co/datasets/Ya-Alex/anki-addons#usage).
What changed in each version: [changelog.md](changelog.md).

## For maintainers
`DATASET_VERSION` in `src/anki_addons_dataset/common/data_types.py` is the version, and
[schema.json](schema.json) records the published Parquet columns. The `data` columns and their types come from
the `Details` dataclasses in `json_addon_info.py` (`ArrowSchema`), so an empty column keeps its type. The other
tables are written with an explicit schema too, never with types inferred from the values.
`dataset_schema_test.py` fails when the columns or their exact types change, names the version to bump to and
prints the new `schema.json`. A change of meaning shows no schema change, so bump MAJOR for it by hand and update
the version in `schema.json`.

UPLOAD pushes to `main`, then tags the new head and points the `v{MAJOR}` branch at it. A daily update (an
incremental snapshot, see [pipeline.md](../pipeline.md)) gets no tag: UPLOAD only points the branch at the new
head.
