# Configuration

## Configuration file
Paths, credentials locations, the AI provider, the HuggingFace target and logging can be set in an
optional YAML file at `~/.anki-addons-dataset.yaml` (or elsewhere, via `-c/--config`). Every key is
optional; omitted keys keep their defaults, and with no file at all the defaults apply.
[`config.yaml.example`](../config.yaml.example) in the repo root lists every key with its default and meaning,
ready to copy:

```bash
cp config.yaml.example ~/.anki-addons-dataset.yaml
```

`~` and `$VAR` are expanded in path values. An unknown or misspelled key is an error rather than a
silent no-op, so typos surface immediately.

Values resolve as **CLI flag > config file > default**: `-l WARNING` overrides `logging.level`,
`-w/--working-dir` overrides `working_dir`, and `--sample-addons` overrides `sample.addons`, but the
file still applies when a flag is absent. The `info` step prints the resolved values. The file
deliberately lives outside the working directory, because the working directory is itself one of its
keys.

Pointing `working_dir` at a scratch directory and `huggingface.repo_id` at a personal scratch
dataset is the safe way to try the pipeline without touching the published one. A single run can be
redirected without touching the file at all:

```bash
uv run anki-addons-dataset init download -d 2026-01-01 -w ~/anki-addons-scratch
```

The HuggingFace token is not part of this file — `huggingface_hub` reads it from `HF_TOKEN` or from
`hf auth login`.

## GitHub token
The `download` step calls the GitHub REST and GraphQL APIs and needs a personal access token
(no scopes required for public repositories) in `~/.github/token.txt` (or wherever
`github.token_file` points). `ai` and `parse` read only the cached responses and make no GitHub
request, but they still fail without the token file:

```bash
mkdir -p ~/.github
echo '<personal-access-token>' > ~/.github/token.txt
```

The [`info` step](pipeline.md#steps) validates the token against
`https://api.github.com/rate_limit` (a request GitHub does not count against the quota), so a bad token
aborts `all` immediately instead of failing minutes later during `download`.

## Logging
Default console log level: INFO (`logging.level` in the config file)
Set log level: `uv run anki-addons-dataset parse -l DEBUG` — the flag wins over the config file.
It only moves the console level: the log file always receives DEBUG.
Every run also writes its own log file under `<working_dir>/logs/`, so a run's output survives the
terminal and is never mixed with another run's: the start timestamp goes into the name, giving
`logs/anki-addons-dataset-2026-09-28-143005.log`. `logging.file` is the template the name is built
from (a relative path stays relative to the working directory) and `logging.file: false` turns file
logging off; `logging.keep` (30 by default, `false` for unlimited) deletes all but the newest N run
logs at startup; `logging.format` sets the format.
`init` leaves the log directory alone: it moves the other top-level entries of the working directory into
`backups/YYYYmmdd-HHMMSS/`, so the log of the run that re-initialized the working directory stays in
`<working_dir>/logs/` together with the earlier ones.

## Browser timeouts
`download` scrapes AnkiWeb with a headless Chrome driven by Selenium. Both of its timeouts (in
seconds) can be raised on a slow network and are printed by the `info` step:

| Option | Default | Meaning |
| --- | --- | --- |
| `--page-load-timeout` | 120 | passed to `driver.set_page_load_timeout()`; how long a single page may take to load before the browser gives up |
| `--element-wait-timeout` | 120 | passed to `WebDriverWait`; how long to wait for the page content to appear after loading |

```bash
uv run anki-addons-dataset download -d 2026-01-01 --page-load-timeout 180 --element-wait-timeout 30
```

When Chrome crashes or its session is lost, `download` restarts it and retries the page, up to three times with a
growing delay (5, 10, 15 s), and logs a warning each time. The run fails only if the page still cannot be loaded. A
timeout is not retried. A chromedriver that does not answer within 30 s after the page-load timeout counts as a
browser failure, so it is restarted too.
