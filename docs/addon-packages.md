# Addon packages
DOWNLOAD saves the `.ankiaddon` package of every addon branch and SCAN checks them with ClamAV. PARSE derives metadata and code size from them
(`AddonInfo.package`), and REPORT exports these as the `packages` table and the `package` field of the main table.

## What PARSE derives
`PackageEnricher` runs after `ForkResolver` and reads only `1-raw/5-package/`, so a changed `PackageAnalyzer` takes
effect by re-running PARSE. It keeps the newest `updated` per minimum point version, and a package that cannot be read
(not a zip, truncated, an unsupported compression method or encrypted files) gets a warning and no row. Any other
error stops PARSE, so a bug in the analyzer is not mistaken for broken packages. The AI step does not call it. An
addon or snapshot without packages gets `package=None`.

`PackageAnalyzer` reads the zip in memory, never extracts it and never executes anything:

- `__MACOSX/` and `._*` entries are skipped everywhere. They can end in `.py` but are not Python, and at least 10 of
  189 sampled packages contain them.
- `manifest.json` and `config.json` come only from the zip root, as raw text. `manifest.json` is absent from about
  half of the packages, and it often has fields `ManifestParser` drops (`version`, `author`).
- A manifest or config over 64 kB gives `null`. A file over 5 MB is not read: a `.py` file counts as a file with no
  lines, and no file gets a language. Both limits use the size declared in the zip.
- `language_bytes` sums the uncompressed size of the files of each language. The language comes from the label
  [Magika](https://github.com/google/magika) gives the file content, ignoring the extension, counted only when its
  group is `code` (so `json`, `html` and `css` count, `markdown`, `txt` and images do not). Magika needs at least 8
  bytes; shorter files get `txt`, so they are not counted.
- `PackageLanguageNames` renames every Magika `code` label to its
  [GitHub Linguist](https://github.com/github-linguist/linguist/blob/main/lib/linguist/languages.yml) name (`python`
  → `Python`, `cpp` → `C++`, `asm` → `Assembly`), so a language has the same name here as in `github.language_bytes`.
  Labels Linguist files under one language are summed into it: `xml`, `csproj` and `vcxproj` into `XML`, `json` and
  `jsonl` into `JSON`, `ruby`, `gemfile` and `gemspec` into `Ruby`. `mht` has no Linguist language and becomes
  `MHTML`. An unknown label stops PARSE; `package_language_names_test.py` checks every label of the installed Magika,
  so a Magika upgrade that adds one fails the tests first.
- The license (which files and headers count: the [`packages` table](dataset/tables.md#packages)) comes from the
  first root license file by name. `LicenseClassifier` matches phrases of about 15 common licenses. When several
  match, the one named first in the text wins, because the AGPL text quotes the GPL and the reverse. Almost all
  license files in subdirectories belong to bundled libraries (`vendor/`, `lib/`). On 2026-11-01 the file decides
  907 of 3,738 addons and agrees with `github.license` on 461 of 465, and the headers decide 426 more and agree on
  98 of 121 (most of the rest declare AGPL in Anki's copied header but GPL in the repo).
- REPORT's [`primary_language`](dataset/addons.md#package) skips the formats in `JsonAddonInfo.__data_languages`
  (`JSON`, `CSV`, `TSV`, `XML`, `YAML`, `Ignore List`, ...). Bundled word lists and
  dictionaries often outweigh the code, so without this `JSON` or `CSV` would win for about 130 addons.

Magika takes a few milliseconds per file, and a snapshot holds about 500k files, so `PackageEnricher` analyzes
packages on one thread per CPU. One `PackageAnalyzer` serves the whole PARSE run and remembers each package by file
name (which holds its hash), so a package hardlinked into several snapshots is analyzed once.

`PackageAnalysisCache` keeps the analyses between runs in `<working_dir>/cache/package-analysis-<fingerprint>.jsonl`,
so a daily PARSE analyzes only the day's new packages (about 12 minutes less for 4,800 packages). The fingerprint
hashes the source of `PackageAnalyzer`, `PackageAnalysis`, `PackageLanguageNames` and `LicenseClassifier` and the
Magika version and model: any change to them starts an empty cache and deletes the old file, so PARSE results always
come from the current code. The cache is local: BUNDLE and UPLOAD never read it, and `init` moves it into `backups/`
like any other top-level entry.

## How AnkiWeb serves a package
This is the request Anki itself makes:

```
GET /shared/download/<addon id>?v=2.1&p=<point version>
303 /svc/shared/download-addon/<addon id>?t=<epoch>&minpt=<min>&maxpt=<max>&bidx=<branch index>
200 the zip
```

- `t` is the same for all branches of an addon, so updating one branch changes it for every branch. It cannot
  identify a branch's version. The newest branch's `updated` date on the addon page matched the date of `t` on
  all 45 checked addons whose page was current.
- `manifest.json` has a `mod` field in some packages, but it is set by the author (some say 1970) and
  often differs from the page date. It is not used.
- Branches can overlap. A page listing `2.1.24-2.1.36` and `2.1.36-2.1.38` gets the lower branch for `p=36`,
  so a branch whose `p=min` lands elsewhere is requested again with `p=max`.
- AnkiWeb does not serve some packages. On 2026-12-17, 49 addons with only a `2.1.0` branch updated in 2017-2019
  redirected to a download that answers 404, and one branch was never reached because its `p=min` and `p=max`
  redirect to another branch. Such a branch is logged at INFO as not served by AnkiWeb and recorded in
  `package-unavailable.json`. An incremental download does not request a branch its base snapshot recorded; a
  full download requests all of them again. A new upload changes the branch's `updated` date, so it is requested
  again either way.
- A package that fails with a request or file system error, an unexpected status or redirect, or an invalid zip
  gets a warning and is retried on the next run. Any other error stops DOWNLOAD.
- The responses have no `ETag` or `Last-Modified`, so conditional requests are not possible.

## Layout
```
history/YYYY-MM-DD/1-raw/
    5-package/{addon-id}/{min point version}-{branch updated}-{sha256}.ankiaddon
    package-list.json
    package-unavailable.json
```
The name holds the full SHA-256 of the file. The scan cache, the analyzer cache and `DuplicateResolver` take two
files with one name for the same bytes, also across addons, so a shortened hash would let an author collide a
malicious package with a harmless one on purpose and inherit its scan result.

## Cache
`PackageCacheIndex` indexes the packages of all snapshots by addon id, minimum point version and the branch's
`updated` date, all three taken from the addon page already scraped. For each branch, `PackageCollector`:

1. Skips it if this snapshot already holds the key.
2. Otherwise, if an older snapshot holds the key and `updated` is earlier than that snapshot's date, hardlinks
   the file (or copies it, on another file system). No request reaches AnkiWeb. A branch updated on the day of
   the holding snapshot could have changed again after that snapshot ran, so it is downloaded again.
3. Otherwise downloads it to a `.part` file, checks it is a zip and renames it. If an identical file already
   exists in another snapshot, it is hardlinked instead.

An addon page with no branches has no key, so it asks AnkiWeb with the point version from the catalog header,
then with `p=0` (some of these addons return 404 for one of the two), and builds the key from the redirect's
`minpt` and the date of `t`. The package body is not read if that key is cached.

The cache trusts the page date: a package replaced without its branch's `updated` date changing would be missed.

## Malware scan
The SCAN step, between DOWNLOAD and AI, scans every package with [ClamAV](https://www.clamav.net/). About 150
packages ship `.exe` files and about 100 ship native libraries (`.so`, `.pyd`, `.dll`, `.dylib`), which Anki users
install without reading. ClamAV opens the zip itself and matches known signatures, so it finds known malware in
bundled binaries. What a result means: the [`packages` table](dataset/tables.md#packages).

- The step needs ClamAV installed, its `clamd` daemon running and `freshclam` keeping the signature database
  current.
- `ClamavScanner` runs `clamdscan --fdpass` against the local `clamd` daemon. The daemon loads the signature
  database once, and `--fdpass` lets it read files it has no permission for. A missing daemon, exit code 2 or a
  file without a result stops the step.
- Results go to `1-raw/6-scan/scan-cache.jsonl`, one line per package file name (which holds its hash): `engine`,
  `database_version`, `signatures` (`[]` when clean) and `scanned_at`. A later line with a higher database version
  wins. The file is small and goes into `raw.zip`, so INIT restores it.
- `ScanCacheIndex` merges the caches of all snapshots. A package with a current result in any snapshot is copied, not
  scanned again. One with an older result is scanned again, so a signature added later still flags an old package.
- What counts as current depends on the snapshot. In a full snapshot only a result of the daemon's database version
  is current. The database gets a new version every day, so a monthly run rescans every package of the snapshots it
  scans (about 4,900 packages, 9 minutes on 2026-12-15), and every snapshot in `history/` is scanned with one
  database. An incremental snapshot accepts a result up to 6 versions old: each package has a slot,
  `(database version + offset) // 7` with an offset of 0 to 6 taken from the SHA-256 of its file name, and is
  rescanned when the database moves to its next slot. So a `daily` run scans the new packages and about 1/7 of the
  others, never keeps a result more than 6 versions old, and rescans everything after a gap of 7 or more versions.
- Packages go to the daemon in batches of 10, on one thread per CPU, and each batch is appended as it finishes, so an
  interrupted run resumes where it stopped.
- PARSE reads only the snapshot's own cache into `AddonPackage.scan` and never calls ClamAV, so its result does not
  depend on the day it runs. A package without a cached result gets `scan=None`, and PARSE logs their count.
- `info` scans a tiny probe file and fails if the daemon does not answer or its database is older than 7 days.

## Publishing
Packages are already zips, and most stay unchanged between snapshots, so they are left out of `raw.zip`.

- **BUNDLE** hardlinks each distinct file into `bundle/packages/{addon-id}/`, and `raw.zip` holds only
  `package-list.json`, the list of the files that snapshot used.
- **UPLOAD** pushes only the package files the remote `packages/` does not hold in LFS yet: a file name holds the
  package's SHA-256, so a path already on HuggingFace has the same content. `packages` is not in
  `huggingface.synced_dirs`, so `prune_orphans` never deletes a remote package, even if a local file is lost. Old
  versions stay on HuggingFace unless removed by hand. BUNDLE writes `bundle/.gitattributes` from
  `huggingface/gitattributes.txt` (the Hub defaults plus `*.ankiaddon` and `*.xlsx` rules), and UPLOAD pushes it
  in its own commit before anything else, so packages are stored in LFS. Without a rule, the Hub appended a line
  per LFS file and kept packages under 100 KB as regular files; a regular package counts as missing, so the first
  upload with the rule re-sent those once as LFS.
- **INIT** downloads `packages/` once and links the listed files into each snapshot. Snapshots without a package
  list are skipped.

History cannot be backfilled: AnkiWeb serves only current packages.
