# Changelog

The versions of the dataset, see [versioning.md](versioning.md).

## 3.0
The tables moved out of the `parquet/` directory: `latest/parquet/data.parquet` is now `latest/data.parquet`, and the
same for every table in `latest/` and in every `history/YYYY-MM-DD/`. The columns are the same as in 2.7.

The Excel files, `xlsx/data.xlsx`, `xlsx/tags.xlsx` and `xlsx/anki_versions.xlsx`, are removed from `latest/` and
from every `history/YYYY-MM-DD/`. The last ones stay in the `v2` branch.

To move from `v2`, which gets no more updates, change the revision to `v3`. Code that reads the files by path also
needs the new path; code that loads a config by name does not.

## 2.7
Addons published from several AnkiWeb accounts by one GitHub user are one author now: author groups whose Contact
Author links name the same GitHub user account (not an organization, and no fork or repo of another group) are
merged, see [author](addons.md#author). Their `author.id`, the `authors` rows and `github.repo_sharing` change,
for 4 accounts in the 2026-12-29 snapshot.

A new `authors` column, `github_account`: the author's GitHub account, `null` when none is certain.

## 2.6
A new `data` column, `github.owner_anki_contributions`: the number of commits the owner of the addon's GitHub repo
made to Anki itself (`ankitects/anki`), `0` for an owner who made none, `null` for an addon without a repo.

A new `authors` column, `anki_contributions`: the largest `github.owner_anki_contributions` among the author's
addons, `null` when none of them has a repo.

Both are `null` in the snapshots downloaded before 2.6, which did not save the Anki contributors.

## 2.5
A new `data` column, `forum.shared_with`: the other addons of the snapshot with the same forum topic, empty when the
topic is not shared.

A new `forum.topic_source` value, `topic_code`: a forum Add-ons topic the addon page does not link, whose first post
names the addon's AnkiWeb code without linking it, posted by the addon's author or confirmed by a large language
model. Snapshots downloaded before 2.1 saved only some of the category topics, so they get it for those only.

## 2.4
A new `data` column, `forum.created_by`: the Anki Forum username of the user who opened the addon's topic,
`null` when the addon has no topic.

## 2.3
A new table, `authors`: one row per addon author, with the author's addon count, addon IDs, fork count, shared item
count, likes, dislikes and update date range. Empty in snapshots without author data.

## 2.2
A new `license.source` value, `ankiweb_terms`: `AGPL-3.0` for an addon that names no license, which the AnkiWeb terms
assume. It replaces the `null` `license` of about half the addons.

## 2.1
A new `forum.topic_source` value, `topic_link`: a forum Add-ons topic the addon page does not link, whose first post
links the addon's AnkiWeb page, posted by the addon's author or confirmed by a large language model. Snapshots downloaded
before 2.1 saved only the topics their addons link and the title-match candidates, so they get it for those only.

Another new value, `package_link`: a forum Add-ons topic the addon page does not link, but a file of the addon's newest
package does, confirmed by a large language model. Snapshots without packages never get it.

## 2.0
Package file names hold the full SHA-256 of the file instead of its first 12 characters:
`packages/{addon_id}/{min point version}-{updated}-{sha256}.ankiaddon`, and so does `file_name` in the `packages`
table and `package.file_name` in `data`. A 12-character prefix is easy to collide on purpose, and the scan result,
the package analysis and `duplicate_of` are looked up by this name. The packages published under the old names
stay in the repository for the `v1` tags.

## 1.1
ClamAV scan results of the addon packages: `clamav_signatures` and `clamav_database_version` in the `packages`
table, and `package.clamav_signatures` (of the newest branch) in `data`. `null` in snapshots that were not scanned.

The license found in the addon packages: `license`, `license_source` and `license_file` in the `packages` table, and
`package.license` and `package.license_source` (of the newest branch) in `data`.

One license per addon: `license.spdx_id` and `license.source` in `data`, from the package, the GitHub repo, the README
or the AnkiWeb description. `github.license` is now `NOASSERTION` instead of `null` when GitHub cannot identify the
repo's license file.

## 1.0
The first versioned release: the schema in [schema.json](schema.json).

Tag `v1.0-2026-11-01` wrote the `tags` columns as `large_string` instead of the `string` that `schema.json`
records. Later tags match `schema.json` exactly.
