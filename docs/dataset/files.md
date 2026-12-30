# Files

The layout of the [HuggingFace dataset](https://huggingface.co/datasets/Ya-Alex/anki-addons).

```
latest/                     the newest data, updated daily; may be newer than the newest history/ snapshot
    {table}.parquet
    metadata.json
history/YYYY-MM-DD/         one full snapshot per month, the same layout plus:
    raw.zip                 the collected source data: AnkiWeb pages, GitHub and Anki Forum API responses, AI answers
    stage.zip               intermediate data, including the manual corrections in 4-overrider/overrides.yaml
packages/{addon-id}/        the .ankiaddon files, each version once (package-list.json in raw.zip lists a snapshot's)
```

The columns: [addon fields](addons.md) and [other tables](tables.md).

`metadata.json` records the [dataset version](versioning.md). The license: the
[dataset card](https://huggingface.co/datasets/Ya-Alex/anki-addons#license).
