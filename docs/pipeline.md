# Running the pipeline

## Steps
The pipeline has eight steps run in order: `init download scan ai parse report bundle upload`.
There is also an `info` step that logs the app version and runtime configuration (Python/platform, working dir, log
file, HuggingFace dataset, GitHub token file, AI endpoint, models and key file, snapshot/report dates, browser
timeouts, addon sample) without side effects. It fails fast on bad credentials: a GitHub token that is absent, empty or
rejected by the API, an AI API key file that is absent, empty or rejected by the provider, or missing
HuggingFace write access. All three checks need network access: the AI one asks the configured endpoint
for the shortest possible answer, so it costs a handful of tokens per `info` run, and it reports the
remaining balance where the provider exposes it (DeepSeek does). Against DeepSeek the check also
inherits the [peak-hour refusal](ai.md#deepseek-peak-hours), which `--ignore-peak-hours` switches off.
Last, it checks the local `clamd` daemon
(see [Malware scan](addon-packages.md#malware-scan)).

A single invocation runs the steps it is given, in that order:

```bash
anki-addons-dataset info                                       # one step
anki-addons-dataset init download -d 2026-01-01 scan ai parse  # several steps
anki-addons-dataset all -d 2026-01-01                          # info init download scan ai parse report bundle upload
anki-addons-dataset daily                                      # today's incremental update, see Incremental download
anki-addons-dataset monthly                                    # today's monthly release: info download scan ai parse report bundle upload
anki-addons-dataset auto                                       # monthly or daily, whichever is due, see Automatic update
anki-addons-dataset reprocess                                  # every snapshot again, no download: info scan ai parse report bundle upload
```

A run of any step but `info` holds an exclusive lock on `<working_dir>/run.lock`, so a second run on the same working
directory fails at once and names the pid and start time of the run holding it. The lock is held on the open file and
ends with the process, even one that crashed or was killed. The file itself stays, unlocked, and names the last run:
there is never a need to delete it.

## Snapshot date (`-d`)

`scan`, `ai`, `parse` and `report` process every snapshot in `history/` by default. With `-d` they process
that one snapshot only:

```bash
anki-addons-dataset scan -d 2026-01-01
anki-addons-dataset ai -d 2026-01-01
anki-addons-dataset parse -d 2026-01-01
anki-addons-dataset report -d 2026-01-01
anki-addons-dataset parse report -d 2026-01-01   # re-parse and re-report one snapshot
```

The date must name a snapshot that was already downloaded, otherwise the step fails. `bundle` ignores `-d`
and always bundles the whole history.

Inside `all`, `-d` is the date `download` scrapes. The `scan`, `ai`, `parse` and `report` steps of `all` still
process every snapshot. They take the date only when they are named explicitly, as in
`download parse report -d 2026-01-01`. `monthly` treats the date the same way, today by default. Inside `daily`
the date, today by default, reaches all of them. `monthly` refuses `daily` and `--incremental`: its download is full.
`auto` takes `-d` as today's date and then runs `monthly` or `daily` with the date it chooses
([Automatic update](dataset-release.md#automatic-update)). `reprocess` refuses `-d`: every step of it processes every
snapshot ([Reprocess the history](dataset-release.md#reprocess-the-history)).

There are three ways to run it, depending on which version you need, plus a sampled run for
testing a change quickly:

## 1. Full run on a release version (from PyPI)

Latest release (default):
```bash
uvx anki-addons-dataset all -d 2026-01-01
```

A specific release:
```bash
uvx --from anki-addons-dataset==1.3.0 anki-addons-dataset all -d 2026-01-01
```

`uvx` runs the released package in an isolated, cached environment — it never touches the
editable dev install. If a brand-new release is not picked up, add `--refresh` once.

## 2. Given steps on a release version (from PyPI)

```bash
uvx anki-addons-dataset parse report                                   # latest release
uvx --from anki-addons-dataset==1.3.0 anki-addons-dataset parse report  # pinned release
```

## 3. Given steps on the current working source

In the [virtual environment](setup.md#set-up-a-python-virtual-environment), `uv run` executes your working tree:
```bash
uv run anki-addons-dataset parse report
```

Or run the source explicitly without relying on the install:
```bash
PYTHONPATH=src python -m anki_addons_dataset.addon_catalog parse report
```

## 4. Sample run: a slice of the dataset
Testing a change end-to-end against the real working directory means thousands of addon pages per
snapshot and the whole history re-parsed. `--sample-addons N` downloads and parses only the first N
addons, ordered by addon id; point `-w` at a scratch directory so the real one is never touched:

```bash
WD=/tmp/anki-addons-sample
uv run anki-addons-dataset init -w $WD
uv run anki-addons-dataset download -d $(date +%F) -w $WD --sample-addons 20
uv run anki-addons-dataset parse report bundle -w $WD
```

The `download` is a real scrape, just a short one, so it needs headless Chrome and the GitHub token.
It records the addon limit in `1-raw/sample.json`, which is why the second command needs no flag: an
offline `parse` of a sampled snapshot would otherwise ask for an addon page that was never
downloaded. Add `ai` only when the AI path is what is being tested — it bills per addon.

Every step sees every snapshot in the scratch directory. Once it holds several dates, `-d` limits
`scan`, `ai`, `parse` and `report` to one of them, or keep only the dates you need there.

A sampled run never uploads: `upload` on its own is rejected, and `all` runs through `bundle` and
skips it, so a partial dataset cannot reach HuggingFace.

## 5. Incremental download

A daily update does not need every addon page again. `--incremental` reads the list page, compares it
with the base's, the newest earlier snapshot whose download finished, and scrapes only the addons that
changed: new ones, and those whose title, rating, Modified date or Anki version differs. An addon whose
Modified date is no earlier than the day before the base's date is scraped again too: the list page shows
no time, so an update later on the day of the base download would otherwise keep the base's page (the day
of margin covers the time zone gap between the snapshot date and AnkiWeb's date). The pages of the other
addons and all author pages are copied from the base.

```bash
uv run anki-addons-dataset download -d $(date +%F) --incremental
uv run anki-addons-dataset daily   # info download --incremental scan ai parse report bundle upload
```

[Daily update](dataset-release.md#daily-update) lists the steps of a daily update.

A snapshot left unfinished by a failed run is never a base, so it does not block the next day's run.
Without a finished earlier snapshot, the incremental download refuses to start.

A download continues a snapshot only in the mode it was started in: `--incremental` refuses a date that
already holds a full download, such as the monthly snapshot, and a full `download` refuses an incremental
snapshot (delete it first).

The GitHub data of every repo that only unchanged addons link is copied too, so GitHub is queried only for
the repos of changed addons; unchanged addons keep their previous stars, issues and commits until the next
full download. The forum category is crawled before the forum topics are copied. The topics that only unchanged
addons link and every category topic are copied, except a category topic whose saved `last_posted_at` or
`posts_count` differs from the category list: the topics with new posts are fetched, whether an addon links them or
not, and so is a topic left stale by an older daily run. A linked topic outside the Add-ons category is always copied,
because the category list cannot show its new posts (a full download fetches every topic). Packages are hardlinked
from earlier snapshots as in any download, and a branch the base snapshot recorded as not served by AnkiWeb
(`package-unavailable.json`, see [Addon packages](addon-packages.md)) is not requested again. An unchanged addon keeps the previous AnkiWeb page, so a description edited without a new
Modified date shows up only after the next full download.

The new snapshot records the base date and the changed addon ids in `1-raw/incremental.json`. A download
deletes nothing: a successful `upload` then deletes every incremental snapshot older than the newest one,
unfinished ones included, and keeps the newest finished snapshot as the next base. A failed step or upload
deletes nothing, so the AI answers of an older snapshot are never lost. Full snapshots are never deleted.
