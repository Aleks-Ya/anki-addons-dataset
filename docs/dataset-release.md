# Release a new dataset version
The HuggingFace dataset gets two kinds of update:

- A [daily update](#daily-update): an incremental snapshot that replaces `latest/` only and gets no tag
  (see [Versioning](dataset/versioning.md)).
- A monthly release: a full snapshot that is added to `history/` and tagged, made in one of two ways:
  - [From a PyPI release](#from-a-pypi-release): `uvx` runs the released package, no checkout needed.
  - [From sources](#from-sources): `uv run` runs the working tree.

An [automatic update](#automatic-update) picks the one that is due. To bring a code change to the published
`history/` before the next monthly release, [reprocess the history](#reprocess-the-history).

All of them read the same config file (`~/.anki-addons-dataset.yaml`) and working directory. Finish with
[After the upload](#after-the-upload).

## Daily update
It needs a finished earlier snapshot in the working directory, the base of the incremental download (after `init`,
the newest restored monthly snapshot), a running `clamd`, and a time outside
[DeepSeek's peak hours](ai.md#deepseek-peak-hours) (or `--ignore-peak-hours`, at double the AI rate). Do not use
`all` for it: it starts with `init`, which moves the working directory, the daily snapshots included, into `backups/`.

1. Run the update: `uvx --refresh anki-addons-dataset daily` from a PyPI release, or
   `uv run anki-addons-dataset daily` from sources. It runs `info download --incremental scan ai parse report bundle
   upload` for today's snapshot; `-d 2026-12-02` names another date, which reaches every step
2. If it fails, nothing needs cleaning up: run `daily` again with the same date, or resume after the step that
   failed by naming the remaining steps with the date, e.g. `uv run anki-addons-dataset ai parse report bundle upload
   -d 2026-12-02` after an `ai` failure in peak hours

The upload replaces `latest/` on HuggingFace and points the `v{MAJOR}` branch at the new head without a tag, then
deletes the older incremental snapshots from the working directory (see
[Incremental download](pipeline.md#5-incremental-download)).

## Automatic update
`uv run anki-addons-dataset auto` (or `uvx --refresh anki-addons-dataset auto`) runs `monthly` or `daily`, so a
scheduler can run the same command every day. It decides from the snapshots in the working directory (a snapshot
with `1-raw/incremental.json` is a daily one, any other is full) and the release tags on HuggingFace:

1. The newest full snapshot has no release tag: `monthly` for that snapshot's date, which resumes a failed release.
   If a newer snapshot follows it, `auto` fails instead, because that upload would not tag the release. The
   snapshot keeps its date even when the resume falls in a later month: the pages it already holds are reused, and
   the ones an unfinished download still lacks are fetched on the day of the resume.
2. The newest full snapshot is today's and released: nothing to do, `auto` runs no step and succeeds.
3. There is no full snapshot, or the newest is from an earlier month: `monthly` for today.
4. Otherwise: `daily` for today.

A missed 1st is released by the next run, and a failed run is resumed by running `auto` again. The log names the
choice and why right after the config file, e.g. `auto → monthly 2027-01-01: no full snapshot for 2027-01`. `-d`
stands in for today. `auto` cannot be combined with other steps or `--incremental`. It needs what `daily` and the
monthly release need, and the steps under [After the upload](#after-the-upload) stay manual.

Schedule it once a day. A second run on a day whose daily update already succeeded runs `daily` again: it downloads
only what is missing, but rebuilds `latest/`, makes a new HuggingFace commit and moves the `v{MAJOR}` branch. A
finished snapshot does not show whether its upload succeeded, so `auto` cannot skip it. A `daily` run by hand on a
day a release is due leaves an incremental snapshot for that date, which the full download of the `monthly` that
`auto` picks then refuses: delete `history/YYYY-MM-DD/` of that day and run `auto` again.

## Reprocess the history
A daily update regenerates only `latest/`, so a release that changes parsing, enrichment, an AI prompt or the export
reaches the monthly snapshots in `history/` only with the next monthly release. To apply it now, run
`uvx --refresh anki-addons-dataset reprocess` (or `uv run anki-addons-dataset reprocess`). It runs `info scan ai parse
report bundle upload` over every snapshot in the working directory and downloads nothing. It cannot be combined with
other steps, `-d` or `--incremental`. Run it after that day's daily update, so `latest/` is the newest snapshot too.

It needs what the daily update needs (a running `clamd`, a time outside
[DeepSeek's peak hours](ai.md#deepseek-peak-hours) or `--ignore-peak-hours`) and takes longer:

- `scan` rescans every package once with the current signature database (about 5,500, around 10 minutes): a
  full snapshot accepts only a result of today's version, see [Malware scan](addon-packages.md#malware-scan).
- `ai` costs nothing unless a prompt or the model changed since the answers were bought; then it buys them for the
  whole history.
- `parse` takes about 2 minutes per snapshot while the package analysis cache is valid, and over 10 minutes per
  snapshot when the package analysis code changed, see [Addon packages](addon-packages.md).
- `bundle` rebuilds every `history/` entry, because `parse` and `report` rewrite their files.

The upload treats the newest snapshot as usual: an incremental one (the usual case, after a daily update) only moves
the `v{MAJOR}` branch, with no tag; a full one gets a release tag, `-2`, `-3`... when its tag exists (see
[Versioning](dataset/versioning.md)). If it fails, run `reprocess` again, or resume with the steps that remain,
without `-d`, e.g. `uv run anki-addons-dataset parse report bundle upload`.

## From a PyPI release
1. Check version: `uvx --refresh anki-addons-dataset info` (`--refresh` once, so a brand-new release is picked up,
   see [Full run on a release version](pipeline.md#1-full-run-on-a-release-version-from-pypi))
2. Only on a new machine or to rebuild the working directory from HuggingFace: `uvx anki-addons-dataset init`
   (see step 3 under [From sources](#from-sources))
3. Download new snapshot: `uvx anki-addons-dataset download -d 2026-01-01`
4. Scan the packages: `uvx anki-addons-dataset scan`
5. Buy the AI answers: `uvx anki-addons-dataset ai`
6. Parse dataset: `uvx anki-addons-dataset parse`
7. Generate reports: `uvx anki-addons-dataset report`
8. Create a bundle: `uvx anki-addons-dataset bundle`
9. Upload the bundle: `uvx anki-addons-dataset upload`

Steps 3 to 9 are also one command, `uvx anki-addons-dataset monthly`, as under [From sources](#from-sources).

Each step does what the same step under [From sources](#from-sources) does. To pin a release, run every command as
`uvx --from anki-addons-dataset==X.Y.Z anki-addons-dataset ...`, so all steps run the same version.

## From sources
1. Upgrade Python packages: `./uv_update.sh`
2. Check version: `uv run anki-addons-dataset info`
3. Only on a new machine or to rebuild the working directory from HuggingFace: `uv run anki-addons-dataset init`
   (moves the existing content of `~/anki-addons-dataset` into `backups/`, which is never pruned, then downloads
   every published snapshot and package again, many GB; see [Logging](configuration.md#logging)). Skip it on the
   machine that made the previous release or runs the [daily update](#daily-update): its working
   directory is already current
4. Download new snapshot: `uv run anki-addons-dataset download -d 2026-01-01` (creates `~/anki-addons-dataset/history/2026-01-01/1-raw`)
5. Scan the packages: `uv run anki-addons-dataset scan` (fills `~/anki-addons-dataset/history/YYYY-MM-DD/1-raw/6-scan/scan-cache.jsonl`, needs a running `clamd`, takes about 45 minutes, see [Malware scan](addon-packages.md#malware-scan))
6. Buy the AI answers: `uv run anki-addons-dataset ai` (fills `~/anki-addons-dataset/history/YYYY-MM-DD/1-raw/4-ai/ai-cache.jsonl`
   of every snapshot, costs money, see [AI summaries and tags](ai.md)). Older snapshots reuse the cached answers, so
   only the new snapshot's changed addons are paid for, unless a prompt or the model changed since the last release:
   then it buys the answers for the whole history, which `parse` needs to keep the AI fields of older snapshots
7. Parse dataset: `uv run anki-addons-dataset parse` (writes `~/anki-addons-dataset/history/YYYY-MM-DD/addon-infos.json` and `2-stage`)
8. Generate reports: `uv run anki-addons-dataset report` (creates `~/anki-addons-dataset/history/YYYY-MM-DD/3-final`)
9. Create a bundle: `uv run anki-addons-dataset bundle` (creates `~/anki-addons-dataset/bundle`)
10. Upload the bundle: `uv run anki-addons-dataset upload` (syncs `~/anki-addons-dataset/bundle` to HuggingFace)

Steps 4 to 10 are also one command: `uv run anki-addons-dataset monthly` runs `info download scan ai parse report
bundle upload` for today's snapshot (`-d 2026-01-02` names another date). Only `download`, `bundle` and `upload` get
the date, so `scan`, `ai`, `parse` and `report` process every snapshot, as the steps above do. Run it instead of
`daily` on that day: a full download refuses a date that already has an incremental snapshot. If it fails, resume
with the steps that remain, e.g. `uv run anki-addons-dataset ai && uv run anki-addons-dataset parse report bundle
upload` after an `ai` failure (without `-d`, which would limit the named offline steps to that one snapshot).

## After the upload
1. Restart the visualization space: https://huggingface.co/spaces/Ya-Alex/anki-addons
   (its startup log warns about `HF_TOKEN`, see [HuggingFace Spaces](huggingface.md#huggingface-spaces))
2. After a monthly release only, post on Anki Forum: https://forums.ankiweb.net/t/anki-addons-dataset-a-detailed-list-of-addons/63090
