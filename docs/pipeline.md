# Running the pipeline

## Steps
The pipeline has eight steps run in order: `init download scan ai parse report bundle upload`.
There is also an `info` step that logs the app version and runtime configuration (Python/platform, working dir, log
file, HuggingFace dataset, GitHub token file, AI endpoint, models and key file, snapshot/report dates, browser
timeouts, sample limits) without side effects. It fails fast on bad credentials: a GitHub token that is absent, empty or
rejected by the API, an AI API key file that is absent, empty or rejected by the provider, or missing
HuggingFace write access. All three checks need network access: the AI one asks the configured endpoint
for the shortest possible answer, so it costs a handful of tokens per `info` run, and it reports the
remaining balance where the provider exposes it (DeepSeek does). Against DeepSeek the check also
inherits the [peak-hour refusal](ai.md#deepseek-peak-hours). Last, it checks the local `clamd` daemon
(see [Malware scan](addon-packages.md#malware-scan)).

A single invocation runs the steps it is given, in that order:

```bash
anki-addons-dataset info                                       # one step
anki-addons-dataset init download -d 2026-01-01 scan ai parse  # several steps
anki-addons-dataset all -d 2026-01-01                          # info init download scan ai parse report bundle upload
anki-addons-dataset daily                                      # today's incremental update, see Daily schedule
```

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

The date must name a snapshot that was already downloaded, otherwise the step fails. It also wins over
`--sample-snapshots`. `bundle` ignores `-d` and always bundles the whole history.

Inside `all`, `-d` is the date `download` scrapes. The `scan`, `ai`, `parse` and `report` steps of `all` still
process every snapshot. They take the date only when they are named explicitly, as in
`download parse report -d 2026-01-01`. Inside `daily` the date, today by default, reaches all of them.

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
snapshot and the whole history re-parsed. Two limits cut that down to a slice of it, and combine
freely; point `-w` at a scratch directory so the real one is never touched:

| Option | Meaning |
| --- | --- |
| `--sample-addons` | download and parse only the first N addons, ordered by addon id |
| `--sample-snapshots` | let `scan`/`ai`/`parse`/`report` (without `-d`) and `bundle` process only the newest N snapshots |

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

`--sample-snapshots` is the axis that matters once the scratch directory holds several dates.

A sampled run never uploads: `upload` on its own is rejected, and `all` runs through `bundle` and
skips it, so a partial dataset cannot reach HuggingFace.

## 5. Incremental download

A daily update does not need every addon page again. `--incremental` reads the list page, compares it
with the base's, the newest earlier snapshot whose download finished, and scrapes only the addons that
changed: new ones, and those whose title, rating, Modified date or Anki version differs. The pages of
the other addons and all author pages are copied from the base.

```bash
uv run anki-addons-dataset download -d $(date +%F) --incremental
uv run anki-addons-dataset daily   # info download --incremental scan ai parse report bundle upload
```

[Daily schedule](#daily-schedule) runs `daily` from systemd.

A snapshot left unfinished by a failed run is never a base, so it does not block the next day's run.
Without a finished earlier snapshot, the incremental download refuses to start.

A download continues a snapshot only in the mode it was started in: `--incremental` refuses a date that
already holds a full download, such as the monthly snapshot, and a full `download` refuses an incremental
snapshot (delete it first).

The GitHub data of every repo that only unchanged addons link is copied too, so GitHub is queried only for
the repos of changed addons; unchanged addons keep their previous stars, issues and commits until the next
full download. The forum topics that only unchanged addons link are copied as well. The forum category is
still crawled to match new addons by title, and packages are hardlinked from earlier snapshots as in any
download. An unchanged addon keeps the previous AnkiWeb page, so a description edited without a new
Modified date shows up only after the next full download.

The new snapshot records the base date and the changed addon ids in `1-raw/incremental.json`. A download
deletes nothing: a successful `upload` then deletes every incremental snapshot older than the newest one,
unfinished ones included, and keeps the newest finished snapshot as the next base. A failed step or upload
deletes nothing, so the AI answers of an older snapshot are never lost. Full snapshots are never deleted.

## Daily schedule
`daily` updates `latest/`, and a full download on the 1st adds the monthly snapshot to `history/`. Only one run at a
time works on the working directory: a run that finds `run.lock` held fails at once and is retried only by its
timer's next firing. If both timers fire together, e.g. after downtime over the 1st, check the logs, and run a lost
monthly update by hand with the two commands of its service.
A failed daily run needs no cleanup (see [Incremental download](#5-incremental-download)).
Do not schedule `all`: it starts with `init`, which moves the working directory, the daily
snapshots included, into `backups/`. Both runs need a running `clamd`. 11:00 UTC is outside
[DeepSeek's peak hours](ai.md#deepseek-peak-hours), when the `ai` step fails. systemd user services often lack
`~/.local/bin` on their `PATH`, so the units give the full path (`%h` is the home directory): replace it if
`command -v anki-addons-dataset` prints another one. Restart the
[visualization Space](huggingface.md#huggingface-spaces) after a daily upload to show the new data.

`~/.config/systemd/user/anki-addons-daily.service` and `anki-addons-daily.timer`:
```ini
[Service]
Type=oneshot
ExecStart=%h/.local/bin/anki-addons-dataset daily

[Timer]
OnCalendar=*-*-02..31 11:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
```

`~/.config/systemd/user/anki-addons-monthly.service` and `anki-addons-monthly.timer`; the second command has no
`-d`, so it re-processes the whole history:
```ini
[Service]
Type=oneshot
ExecStart=/bin/sh -c '%h/.local/bin/anki-addons-dataset info download -d "$(date +%%F)"'
ExecStart=%h/.local/bin/anki-addons-dataset scan ai parse report bundle upload

[Timer]
OnCalendar=*-*-01 11:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now anki-addons-daily.timer anki-addons-monthly.timer
loginctl enable-linger "$USER"   # keep the timers running without a login session
```
