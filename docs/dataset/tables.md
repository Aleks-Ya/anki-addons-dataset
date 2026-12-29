# Other tables

The tables published beside the main table ([addon fields](addons.md)). Each is a HuggingFace config of the same
name. Back to the [dataset card](https://huggingface.co/datasets/Ya-Alex/anki-addons).

## tags
The vocabulary the AI picks `ai.tags` from, with the meaning of every tag: function tags (what an addon does) and
status tags (`obsolete`, `paid`, ...).

## anki_versions
The stable Anki releases from 2.1.0 on, newest first, taken from the tags of the
[Anki repository](https://github.com/ankitects/anki) (betas and release candidates left out).
- `point_version` is Anki's sortable integer encoding of a version (see
  [point version](../anki-versions.md)), the same as the addons' `*_point_version` fields.
- `release_date` is the GitHub release date (UTC). It is `null` for a version without a GitHub release
  (2.1.0-2.1.14, 2.1.16-2.1.19, 2.1.21 and 25.02.1-25.02.3), and too late for 2.1.15 and 2.1.20, both published
  on 2020-03-07 while their tags are from 2019-09-20 and 2020-02-13.

How addon version ranges are parsed: [anki-versions.md](../anki-versions.md).

## reviews
The user reviews from the AnkiWeb addon pages, one row per review: `addon_id`, `date`, `vote` (`like` or
`dislike`), `text` (empty for a review without text) and `author_reply` (or `null`). AnkiWeb does not show
reviewers, so there is no reviewer column. The `likes`/`dislikes` counts of the main table can differ slightly
from the votes of the listed reviews. Parquet only.

## packages
The `.ankiaddon` packages served by AnkiWeb, one row per addon branch; `file_name` is the file under
`packages/{addon_id}/` (see [files](files.md)) and ends with the SHA-256 of its content. Parquet only.
- Languages are detected from file content by [Magika](https://github.com/google/magika) and named as on GitHub
  (`Python`, `C++`, `Assembly`), like `github.language_bytes`. Unlike GitHub, they include bundled libraries and
  data formats such as `JSON`.
- Counts include bundled libraries.
- `manifest_json` and `config_json` are `null` when absent or over 64 kB.
- `clamav_signatures` lists the [ClamAV](https://www.clamav.net/) signatures the package matched, with signature
  database `clamav_database_version`: `[]` when clean, `null` when not scanned. A match is not proof of malware
  (it can be a heuristic or "potentially unwanted" detection of a bundled tool), and ClamAV rarely detects
  malicious Python, so `[]` does not mean the code is safe. A snapshot in `history/` is scanned with one database;
  in a daily update of `latest/` a package's database can be up to 6 versions older than the newest one.
- `license` is the package's own license as an SPDX id, named as GitHub names it (`AGPL-3.0`, `GPL-3.0`, `MIT`),
  like `github.license`. `license_source` says where it comes from: `file` (the license file at the package root,
  `LICENSE`, `COPYING` or `UNLICENSE`, also with `.txt`, `.md` or `.rst`) or `header` (the license that most root
  `.py` files declare in their first 30 lines, by an `SPDX-License-Identifier`, a `License:` line or the GNU notice;
  `null` on a tie). A `header` license is weaker evidence: many addons copy Anki's AGPL header, and a library bundled
  at the root declares its own. `license_file` is the root license file even when its text is not recognized (a
  proprietary license, an uncommon one). License files of bundled libraries, in subdirectories or named like
  `LICENSE-THIRD-PARTY.md`, are ignored. The package license can differ from `github.license`: the repo and the
  uploaded package are separate.

How packages are downloaded and analyzed: [addon-packages.md](../addon-packages.md).

## authors
The addon authors, one row per author group of the main table's `author` column (see
[author](addons.md#author)), most addons first. Parquet only.
- `author_id` is the main table's `author.id`: an anonymous label that can change between snapshots.
- `addon_count` and `addon_ids` are the author's addons in the catalog; `forked_addon_count` how many of them are
  forks of another addon (`forked_from` is set).
- `shared_item_count` is everything the author shared on AnkiWeb, shared decks included: the largest
  `anki_web.other_items_count` of the group plus one, at least `addon_count`.
- `likes` and `dislikes` are the sums of the addons' counts; `first_update` and `last_update` the oldest and newest
  `anki_web.update_date`.
- `anki_contributions` is the largest `github.owner_anki_contributions` of the author's addons (see
  [GitHub activity](addons.md#github-activity)), `null` when none of them has a GitHub repo.
- `github_account` is the author's GitHub account, as GitHub writes its name, `null` when none is certain (see
  [author](addons.md#author)).
- Addons with an unknown author are left out, so a snapshot downloaded before author pages were collected has an
  empty table.
