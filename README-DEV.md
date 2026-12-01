# Developer Guide

## Getting started
- [Setup](docs/setup.md) — install from PyPI, the uv virtual environment, upgrading dependencies
- [Testing](docs/testing.md) — unit tests, live integration tests and their requirements

## Running the pipeline
- [Running the pipeline](docs/pipeline.md) — the steps, `-d`, release vs working source, sample runs, incremental download, the daily schedule
- [Configuration](docs/configuration.md) — config file, GitHub token, logging, browser timeouts
- [AI summaries and tags](docs/ai.md) — the `ai` step, its cache and costs
- [Anki versions](docs/anki-versions.md) — how addon version ranges are parsed, the `anki_versions` table
- [Addon packages](docs/addon-packages.md) — downloading `.ankiaddon` files, the ClamAV scan, their cache and publishing
- [HuggingFace](docs/huggingface.md) — CLI login, the visualization Space

## Releasing
- [Release a new dataset version](docs/dataset-release.md) — the steps from download to upload and the forum post
- [Release a new app version](docs/release.md) — Sonar, version bump, GitHub release
- [Publish to PyPI](docs/pypi.md) — automated and manual publishing

## Reference
- [Dataset](docs/dataset/addons.md) — the published fields, tables and files, linked from the HF dataset card
- [UML diagrams](docs/uml.md) — PlantUML sources in `docs/uml/`

## Links
- [GitHub](https://github.com/Aleks-Ya/anki-addons-dataset)
- [Sonar Qube](https://sonarcloud.io/project/overview?id=Aleks-Ya_anki-addons-dataset)
