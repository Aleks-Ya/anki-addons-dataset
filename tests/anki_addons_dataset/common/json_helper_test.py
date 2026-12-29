import json
import threading
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from anki_addons_dataset.common.data_types import AddonInfo, AddonInfos, AddonHeader, AddonPage, AddonBranch, \
    GithubLink, GithubUser, GithubRepo, AddonId, AnkiVersion, HtmlStr, URL, \
    GithubUserName, GithubRepoName, LanguageName, LanguageCode, ScriptVersion, AddonRating, UpdateDate, AddonTitle, \
    AddonManifest, SpdxLicense, Topic, DependencyName, GithubReadme, AiTag, AnkiVersionKind, \
    PageLink, PageLinkSection, ForkEvidence, ForkRelation, AddonReview, ReviewVote, AddonPackage, AddonPackages, \
    AnkiPointVersion, GithubManifestFile, DuplicateRelation, DuplicateEvidence, PackageScan, \
    PackageLicenseSource, AddonLicense, LicenseSource
from anki_addons_dataset.common.json_helper import JsonHelper


__PACKAGE_NAME: str = f"45-2026-01-15-{'0123456789abcdef' * 4}.ankiaddon"


def test_addon_infos_dump_round_trip(addon_infos: AddonInfos, script_version: ScriptVersion, working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    read_script_version, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_script_version == script_version
    assert read_addon_infos == addon_infos


def test_addon_infos_dump_without_anki_point_versions(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                      working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    for item in envelope["addon_infos"]:
        del item["header"]["anki_point_version"], item["header"]["anki_version_kind"]
        for branch in item["page"]["branches"]:
            del branch["min_point_version"], branch["max_point_version"], branch["max_version_kind"]
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].header.anki_point_version is None
    assert read_addon_infos[0].header.anki_version_kind == AnkiVersionKind.UNKNOWN
    assert read_addon_infos[0].page.branches[0].min_point_version is None
    assert read_addon_infos[0].page.branches[0].max_point_version is None
    assert read_addon_infos[0].page.branches[0].max_version_kind == AnkiVersionKind.UNKNOWN


def test_addon_infos_dump_round_trip_with_none_fields(script_version: ScriptVersion, working_dir_path: Path):
    addon_info: AddonInfo = AddonInfo(
        header=AddonHeader(id=AddonId(1), title=AddonTitle("No GitHub"), addon_page_url=URL("https://ankiweb.net/shared/info/1"),
                           rating=AddonRating(0), update_date=UpdateDate(date(2024, 1, 1)),
                           anki_version=AnkiVersion("24.04.1")),
        page=AddonPage(
            content=HtmlStr("<html></html>"), like_number=0, dislike_number=0,
            branches=[AddonBranch(min_anki_version=AnkiVersion("24.04.1"), max_anki_version=None,
                                  updated=date(2024, 1, 1))],
            links=[PageLink(URL("https://example.com"), PageLinkSection.DESCRIPTION, 2, ["Example", "Site"]),
                   PageLink(URL("https://example.com/contact"), PageLinkSection.CONTACT_AUTHOR, 1,
                            ["Contact Author"])],
            github_links=[GithubLink(url=URL("https://github.com/u/r"),
                                     user=GithubUser(user_name=GithubUserName("u")),
                                     repo=GithubRepo(GithubUserName("u"), GithubRepoName("r")))]),
        github=None,
        forum=None,
    )
    addon_infos: AddonInfos = AddonInfos([addon_info])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos == addon_infos
    assert read_addon_infos[0].page.contact_author_url == URL("https://example.com/contact")
    assert read_addon_infos[0].github is None
    assert read_addon_infos[0].forum is None
    assert read_addon_infos[0].page.branches[0].max_anki_version is None
    assert isinstance(read_addon_infos[0].page.branches[0].updated, date)


def test_addon_infos_dump_parses_datetimes(addon_infos: AddonInfos, script_version: ScriptVersion,
                                           working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    github = read_addon_infos[0].github
    assert github is not None
    assert isinstance(github.last_commit, datetime)


def test_addon_infos_dump_round_trip_with_enrichment_fields(addon_info: AddonInfo, script_version: ScriptVersion,
                                                            working_dir_path: Path):
    assert addon_info.github is not None
    addon_info = replace(addon_info, github=replace(
        addon_info.github,
        license=SpdxLicense("MIT"),
        fork_count=4,
        open_issues=2,
        size_kb=128,
        topics=[Topic("anki"), Topic("flashcards")],
        repo_description="A NoteSize addon",
        homepage=URL("https://example.com"),
        archived=False,
        pushed_at=datetime(2023, 3, 16, 10, 0, 0),
        created_at=datetime(2020, 1, 1, 9, 0, 0),
        primary_language=LanguageName("Python"),
        language_bytes={LanguageName("Python"): 5, LanguageName("Rust"): 2},
        manifest=AddonManifest(package="note_size", name="Note Size", conflicts=["123"],
                               min_point_version=45, max_point_version=None,
                               homepage="https://example.com", mod=1678900000),
        dependencies=[DependencyName("requests"), DependencyName("beautifulsoup4")],
        readme=GithubReadme("# NoteSize"),
        ai_tooling_markers=["claude-code", "cursor"]))
    addon_infos: AddonInfos = AddonInfos([addon_info])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos == addon_infos


def test_addon_infos_dump_round_trip_with_fork_fields(addon_info: AddonInfo, script_version: ScriptVersion,
                                                      working_dir_path: Path):
    addon_info = replace(addon_info,
                         github=replace(addon_info.github,
                                        fork_source=GithubRepo(GithubUserName("origin"), GithubRepoName("pokemanki")),
                                        canonical_repo=GithubRepo(GithubUserName("neworg"), GithubRepoName("a")),
                                        manifest_path="a/manifest.json",
                                        manifest_files=[
                                            GithubManifestFile("a/manifest.json", AddonManifest(package="a"),
                                                               ["manifest.json", "a.py"]),
                                            GithubManifestFile("b/manifest.json", None, ["manifest.json"])]),
                         ai=replace(addon_info.ai, fork_of=AddonId(2)),
                         forked_from=ForkRelation(AddonId(2), ForkEvidence.GITHUB_FORK),
                         duplicate_of=DuplicateRelation(AddonId(3), DuplicateEvidence.SAME_PACKAGE))
    addon_infos: AddonInfos = AddonInfos([addon_info])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos == addon_infos


def test_addon_infos_dump_round_trip_preserves_ai_declaration_markers(addon_infos: AddonInfos,
                                                                      script_version: ScriptVersion,
                                                                      working_dir_path: Path):
    addon_infos = AddonInfos([replace(addon_infos[0], page=replace(
        addon_infos[0].page, ai_declaration_markers=["claude", "vibe-coded"]))])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.ai_declaration_markers == ["claude", "vibe-coded"]


def test_addon_infos_dump_round_trip_preserves_description_language(addon_infos: AddonInfos,
                                                                    script_version: ScriptVersion,
                                                                    working_dir_path: Path):
    addon_infos = AddonInfos([replace(addon_infos[0], page=replace(
        addon_infos[0].page, description_language=LanguageCode("es"), description_language_confidence=0.87))])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.description_language == "es"
    assert read_addon_infos[0].page.description_language_confidence == 0.87


def test_addon_infos_dump_reads_legacy_dump_without_description_language(
        addon_infos: AddonInfos, script_version: ScriptVersion, working_dir_path: Path):
    # An older dump has no description-language keys in `page`; reading must default them to None.
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["page"].pop("description_language", None)
    envelope["addon_infos"][0]["page"].pop("description_language_confidence", None)
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.description_language is None
    assert read_addon_infos[0].page.description_language_confidence is None


def test_addon_infos_dump_reads_legacy_dump_without_new_github_fields(addon_infos: AddonInfos,
                                                                   script_version: ScriptVersion,
                                                                   working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["github"].pop("canonical_repo")
    envelope["addon_infos"][0]["github"].pop("manifest_path")
    envelope["addon_infos"][0]["github"].pop("manifest_files")
    envelope["addon_infos"][0]["github"].pop("owner_anki_contributions")
    envelope["addon_infos"][0]["github"].pop("owner_is_organization")
    envelope["addon_infos"][0]["author"].pop("anki_contributions")
    envelope["addon_infos"][0]["author"].pop("github_account")
    envelope["addon_infos"][0].pop("duplicate_of")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].github is not None
    assert read_addon_infos[0].github.canonical_repo is None
    assert read_addon_infos[0].github.manifest_path is None
    assert read_addon_infos[0].github.manifest_files == []
    assert read_addon_infos[0].github.owner_anki_contributions is None
    assert read_addon_infos[0].github.owner_is_organization is None
    assert read_addon_infos[0].author is not None
    assert read_addon_infos[0].author.anki_contributions is None
    assert read_addon_infos[0].author.github_account is None
    assert read_addon_infos[0].duplicate_of is None


def test_addon_infos_dump_reads_legacy_dump_without_forum_created_by(addon_infos: AddonInfos,
                                                                    script_version: ScriptVersion,
                                                                    working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["forum"].pop("created_by")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].forum is not None
    assert read_addon_infos[0].forum.created_by is None

def test_addon_infos_dump_round_trip_preserves_description_html(addon_infos: AddonInfos,
                                                                script_version: ScriptVersion,
                                                                working_dir_path: Path):
    description_html: HtmlStr = HtmlStr('<h2>Title</h2><a href="https://ankiweb.net/shared/info/2">x</a>')
    addon_infos = AddonInfos([replace(addon_infos[0], page=replace(
        addon_infos[0].page, description_html=description_html, description_pre_wrap=True))])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.description_html == \
           '<h2>Title</h2><a href="https://ankiweb.net/shared/info/2">x</a>'
    assert read_addon_infos[0].page.description_pre_wrap is True


def test_addon_infos_dump_reads_legacy_dump_without_description_html(
        addon_infos: AddonInfos, script_version: ScriptVersion, working_dir_path: Path):
    addon_infos = AddonInfos([replace(addon_infos[0], page=replace(
        addon_infos[0].page, description_html=HtmlStr("<p>x</p>"), description_pre_wrap=True))])
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["page"].pop("description_html")
    envelope["addon_infos"][0]["page"].pop("description_pre_wrap")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.description_html is None
    assert read_addon_infos[0].page.description_pre_wrap is False


def test_addon_infos_dump_reads_legacy_dump_without_page_ai_declaration_markers(
        addon_infos: AddonInfos, script_version: ScriptVersion, working_dir_path: Path):
    # An older dump has no `ai_declaration_markers` key in `page`; reading must default it to [].
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["page"].pop("ai_declaration_markers", None)
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.ai_declaration_markers == []


def test_addon_infos_dump_reads_legacy_dump_without_enrichment_fields(addon_infos: AddonInfos,
                                                                     script_version: ScriptVersion,
                                                                     working_dir_path: Path):
    # An older dump has no enrichment keys in `github`; reading must default them rather than raise.
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    legacy_keys = ["license", "fork_count", "open_issues", "size_kb", "topics", "repo_description", "homepage",
                   "archived", "pushed_at", "created_at", "primary_language", "language_bytes", "manifest",
                   "dependencies", "readme", "ai_tooling_markers"]
    for key in legacy_keys:
        envelope["addon_infos"][0]["github"].pop(key, None)
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    github = read_addon_infos[0].github
    assert github is not None
    assert github.license is None
    assert github.topics == []
    assert github.language_bytes == {}
    assert github.manifest is None
    assert github.dependencies == []
    assert github.readme is None
    assert github.ai_tooling_markers == []
    forum = read_addon_infos[0].forum
    assert forum is not None
    assert isinstance(forum.last_posted_at, datetime)


def test_addon_infos_dump_reads_legacy_forks_as_fork_count(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                           working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    github_dict: dict = envelope["addon_infos"][0]["github"]
    github_dict.pop("fork_count")
    github_dict["forks"] = 7
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].github.fork_count == 7


def test_addon_infos_dump_reads_legacy_github_links_from_the_github_block(addon_infos: AddonInfos,
                                                                         script_version: ScriptVersion,
                                                                         working_dir_path: Path):
    links: list[GithubLink] = [GithubLink(URL("https://github.com/u/r"), GithubUser(GithubUserName("u")),
                                          GithubRepo(GithubUserName("u"), GithubRepoName("r")))]
    addon_infos = AddonInfos([replace(addon_infos[0], page=replace(addon_infos[0].page, github_links=links))])
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    item: dict = envelope["addon_infos"][0]
    item["github"]["github_links"] = item["page"].pop("github_links")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos == addon_infos


def test_addon_infos_dump_reads_legacy_github_block_without_a_repo_as_none(addon_infos: AddonInfos,
                                                                          script_version: ScriptVersion,
                                                                          working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    item: dict = envelope["addon_infos"][0]
    item["github"] = {"github_links": [{"url": "https://github.com/u", "user": {"user_name": "u"}, "repo": None}],
                      "github_repo": None, "languages": [], "stars": 0, "last_commit": None,
                      "action_count": 0, "tests_count": 0}
    item["page"].pop("github_links")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].github is None
    assert read_addon_infos[0].page.github_links == [
        GithubLink(URL("https://github.com/u"), GithubUser(GithubUserName("u")), None)]


def test_addon_infos_dump_round_trip_preserves_the_ai_summary(addon_infos: AddonInfos,
                                                              script_version: ScriptVersion,
                                                              working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].ai == addon_infos[0].ai


def test_addon_infos_dump_round_trip_without_an_ai_summary(addon_info: AddonInfo, script_version: ScriptVersion,
                                                           working_dir_path: Path):
    addon_info = replace(addon_info, ai=None)
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(AddonInfos([addon_info]), script_version, dump_file)

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].ai is None


def test_addon_infos_dump_reads_legacy_dump_without_the_ai_block(addon_infos: AddonInfos,
                                                                 script_version: ScriptVersion,
                                                                 working_dir_path: Path):
    # A dump written before the `ai` step existed has no `ai` key at all; reading must not raise.
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0].pop("ai", None)
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].ai is None


def test_addon_infos_dump_reads_legacy_dump_without_author_fields(addon_infos: AddonInfos,
                                                                   script_version: ScriptVersion,
                                                                   working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0].pop("author")
    envelope["addon_infos"][0]["page"].pop("other_items_count")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].author is None
    assert read_addon_infos[0].page.other_items_count is None


def test_addon_infos_dump_round_trip_with_package(addon_info: AddonInfo, script_version: ScriptVersion,
                                                  working_dir_path: Path):
    addon_info = replace(addon_info, package=AddonPackages([AddonPackage(
        __PACKAGE_NAME, AnkiPointVersion(45), date(2026, 1, 15), 100, '{"name": "A"}', None,
        2, 300, 1, 10, ["__init__.py", "manifest.json"], {LanguageName("Python"): 280, LanguageName("JSON"): 20})]))
    addon_infos: AddonInfos = AddonInfos([addon_info])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos == addon_infos


def test_addon_infos_dump_round_trip_with_package_scan(addon_info: AddonInfo, script_version: ScriptVersion,
                                                       working_dir_path: Path):
    addon_info = replace(addon_info, package=AddonPackages([AddonPackage(
        __PACKAGE_NAME, AnkiPointVersion(45), date(2026, 1, 15), 100, None, None,
        1, 300, 1, 10, ["__init__.py"], {}, PackageScan("1.5.4", 28181, ["Eicar-Signature"]))]))
    addon_infos: AddonInfos = AddonInfos([addon_info])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos == addon_infos


def test_addon_infos_dump_reads_a_package_without_scan(addon_info: AddonInfo, script_version: ScriptVersion,
                                                       working_dir_path: Path):
    addon_info = replace(addon_info, package=AddonPackages([AddonPackage(
        __PACKAGE_NAME, AnkiPointVersion(45), date(2026, 1, 15), 100, None, None,
        1, 300, 1, 10, ["__init__.py"], {})]))
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(AddonInfos([addon_info]), script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["package"]["branches"][0].pop("scan")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].package.branches[0].scan is None


def test_addon_infos_dump_round_trip_with_package_license(addon_info: AddonInfo, script_version: ScriptVersion,
                                                          working_dir_path: Path):
    addon_info = replace(addon_info, package=AddonPackages([AddonPackage(
        __PACKAGE_NAME, AnkiPointVersion(45), date(2026, 1, 15), 100, None, None,
        1, 300, 1, 10, ["LICENSE"], {}, None, SpdxLicense("MIT"), PackageLicenseSource.FILE, "LICENSE")]))
    addon_infos: AddonInfos = AddonInfos([addon_info])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos == addon_infos


def test_addon_infos_dump_reads_a_package_without_license(addon_info: AddonInfo, script_version: ScriptVersion,
                                                          working_dir_path: Path):
    addon_info = replace(addon_info, package=AddonPackages([AddonPackage(
        __PACKAGE_NAME, AnkiPointVersion(45), date(2026, 1, 15), 100, None, None,
        1, 300, 1, 10, ["__init__.py"], {})]))
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(AddonInfos([addon_info]), script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    for key in ("license", "license_source", "license_file"):
        envelope["addon_infos"][0]["package"]["branches"][0].pop(key)
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos == AddonInfos([addon_info])


def test_addon_infos_dump_reads_legacy_dump_without_package(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                            working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0].pop("package")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].package is None


def test_addon_infos_dump_round_trip_preserves_package_size(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                            working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.package_size_kb == 230


def test_addon_infos_dump_reads_legacy_dump_without_package_size(addon_infos: AddonInfos,
                                                                 script_version: ScriptVersion,
                                                                 working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["page"].pop("package_size_kb")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.package_size_kb is None


def test_addon_infos_dump_round_trip_preserves_releases(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                        working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].github is not None
    assert addon_infos[0].github is not None
    assert read_addon_infos[0].github.releases == addon_infos[0].github.releases


def test_addon_infos_dump_reads_legacy_dump_without_releases(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                             working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["github"].pop("releases")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].github is not None
    assert read_addon_infos[0].github.releases is None


def test_addon_infos_dump_round_trip_preserves_contributors_and_weekly_commits(
        addon_infos: AddonInfos, script_version: ScriptVersion, working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].github is not None
    assert addon_infos[0].github is not None
    assert read_addon_infos[0].github.contributors == addon_infos[0].github.contributors
    assert read_addon_infos[0].github.weekly_commits == addon_infos[0].github.weekly_commits


def test_addon_infos_dump_reads_legacy_dump_without_contributors_and_weekly_commits(
        addon_infos: AddonInfos, script_version: ScriptVersion, working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["github"].pop("contributors")
    envelope["addon_infos"][0]["github"].pop("weekly_commits")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].github is not None
    assert read_addon_infos[0].github.contributors is None
    assert read_addon_infos[0].github.weekly_commits is None


def test_addon_infos_dump_round_trip_preserves_the_issue_history(
        addon_infos: AddonInfos, script_version: ScriptVersion, working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].github is not None
    assert addon_infos[0].github is not None
    assert addon_infos[0].github.issue_history is not None
    assert read_addon_infos[0].github.issue_history == addon_infos[0].github.issue_history


def test_addon_infos_dump_reads_legacy_dump_without_the_issue_history(
        addon_infos: AddonInfos, script_version: ScriptVersion, working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["github"].pop("issue_history")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].github is not None
    assert read_addon_infos[0].github.issue_history is None


def test_addon_infos_dump_round_trip_preserves_the_ai_tags(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                           working_dir_path: Path):
    assert addon_infos[0].ai is not None
    addon_infos = AddonInfos([replace(addon_infos[0], ai=replace(
        addon_infos[0].ai, tags=[AiTag("statistics"), AiTag("beta")]))])
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].ai is not None
    assert read_addon_infos[0].ai.tags == ["statistics", "beta"]


def test_addon_infos_dump_round_trip_preserves_empty_ai_tags(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                             working_dir_path: Path):
    assert addon_infos[0].ai is not None
    addon_infos = AddonInfos([replace(addon_infos[0], ai=replace(addon_infos[0].ai, tags=[]))])
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].ai is not None
    assert read_addon_infos[0].ai.tags == []


def test_addon_infos_dump_reads_legacy_dump_without_ai_tags(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                            working_dir_path: Path):
    assert addon_infos[0].ai is not None
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0]["ai"].pop("tags", None)
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].ai is not None
    assert read_addon_infos[0].ai.summary == addon_infos[0].ai.summary
    assert read_addon_infos[0].ai.tags is None


def test_write_leaves_no_temp_files(addon_infos: AddonInfos, script_version: ScriptVersion,
                                    working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)

    assert list(working_dir_path.iterdir()) == [dump_file]


def test_failed_write_keeps_the_previous_file(addon_infos: AddonInfos, script_version: ScriptVersion,
                                              working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    previous_content: str = dump_file.read_text()
    empty_addon_infos: AddonInfos = AddonInfos([])
    other_version: ScriptVersion = ScriptVersion("9.9.9")

    with patch("os.replace", Mock(side_effect=OSError("No space left on device"))):
        with pytest.raises(OSError):
            JsonHelper.write_addon_infos_dump(empty_addon_infos, other_version, dump_file)

    assert dump_file.read_text() == previous_content
    assert list(working_dir_path.iterdir()) == [dump_file]


def test_concurrent_reader_never_sees_a_partial_file(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                     working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    writes_finished: threading.Event = threading.Event()

    def write_repeatedly() -> None:
        for _ in range(200):
            JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
        writes_finished.set()

    writer: threading.Thread = threading.Thread(target=write_repeatedly)
    writer.start()
    read_count: int = 0
    while not writes_finished.is_set():
        _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)
        assert read_addon_infos == addon_infos
        read_count += 1
    writer.join()

    assert read_count > 0


def test_addon_infos_dump_round_trip_preserves_reviews(addon_infos: AddonInfos, script_version: ScriptVersion,
                                                       working_dir_path: Path):
    reviews: list[AddonReview] = [AddonReview(ReviewVote.DISLIKE, date(2026, 7, 5), "Produces errors"),
                                  AddonReview(ReviewVote.LIKE, date(2025, 6, 6), "Works\nfine", "Thank you!")]
    addon_infos = AddonInfos([replace(addon_infos[0], page=replace(addon_infos[0].page, reviews=reviews))])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.reviews == reviews


def test_addon_infos_dump_without_reviews(addon_infos: AddonInfos, script_version: ScriptVersion,
                                          working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    for item in envelope["addon_infos"]:
        del item["page"]["reviews"]
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].page.reviews == []


def test_addon_infos_dump_round_trip_with_license(addon_info: AddonInfo, script_version: ScriptVersion,
                                                  working_dir_path: Path):
    addon_infos: AddonInfos = AddonInfos([replace(addon_info, license=AddonLicense(SpdxLicense("MIT"),
                                                                                   LicenseSource.README))])
    dump_file: Path = working_dir_path / "addon-infos.json"

    JsonHelper.write_addon_infos_dump(addon_infos, script_version, dump_file)
    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos == addon_infos


def test_addon_infos_dump_reads_an_addon_without_license(addon_info: AddonInfo, script_version: ScriptVersion,
                                                         working_dir_path: Path):
    dump_file: Path = working_dir_path / "addon-infos.json"
    JsonHelper.write_addon_infos_dump(AddonInfos([addon_info]), script_version, dump_file)
    envelope: dict = json.loads(dump_file.read_text())
    envelope["addon_infos"][0].pop("license")
    dump_file.write_text(json.dumps(envelope))

    _, read_addon_infos = JsonHelper.read_addon_infos_dump(dump_file)

    assert read_addon_infos[0].license is None
