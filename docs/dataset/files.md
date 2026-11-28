# Files

The layout of the [HuggingFace dataset](https://huggingface.co/datasets/Ya-Alex/anki-addons).

```
latest/                     the newest data, updated daily; may be newer than the newest history/ snapshot
    parquet/{table}.parquet
    xlsx/{table}.xlsx
    metadata.json
history/YYYY-MM-DD/         one full snapshot per month, the same layout plus:
    raw.zip                 the collected source data: AnkiWeb pages, GitHub and Anki Forum API responses, AI answers
    stage.zip               intermediate data, including the manual corrections in 4-overrider/overrides.yaml
packages/{addon-id}/        the .ankiaddon files, each version once (package-list.json in raw.zip lists a snapshot's)
```

Parquet is best for code; Excel for manual analysis in Excel or LibreOffice Calc. See
[addon fields](addons.md) and [other tables](tables.md), which names the tables without an Excel file.

`metadata.json` records the [dataset version](versioning.md). The license: the
[dataset card](https://huggingface.co/datasets/Ya-Alex/anki-addons#license).
