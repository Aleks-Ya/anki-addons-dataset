from datetime import date, datetime
from typing import Optional
import logging
from logging import Logger
from unittest.mock import Mock

from anki_addons_dataset.collector.ai.question.ai_repo_selector import AiRepoSelector, AiRepoAnswer
from anki_addons_dataset.collector.github.github_enricher import GithubEnricher
from anki_addons_dataset.collector.github.github_repo_selector import GithubRepoSelector
from anki_addons_dataset.collector.github.github_service import GithubService
from anki_addons_dataset.collector.github.handler.repo_info_repo_handler import GithubRepoMeta
from anki_addons_dataset.collector.overrider.overrider import Overrider
from anki_addons_dataset.collector.url_parser import UrlParser
from anki_addons_dataset.common.data_types import AddonInfo, AddonHeader, AddonId, AddonPage, GithubRepo, \
    LanguageName, GithubInfo, AddonInfos, AnkiForumInfo, TopicSlug, TopicId, LastPostedAt, PostsCount, AnkiVersion, \
    HtmlStr, URL, AddonRating, UpdateDate, AddonTitle, AddonManifest, SpdxLicense, Topic, DependencyName, \
    GithubReadme, GithubUserName, GithubRepoName, GithubLink, GithubRepoSource, GithubRelease, GithubReleaseAsset, \
    GithubContributor, GithubIssueHistory, PageLink, PageLinkSection, AnkiForumTopicSource, \
    GithubManifestFile
from anki_addons_dataset.common.working_dir import SnapshotDir

log: Logger = logging.getLogger(__name__)


def test_enrich(github_enricher: GithubEnricher, github_service: GithubService, note_size_addon_id: AddonId,
                topic_slug: TopicSlug, topic_id: TopicId, last_posted_at: LastPostedAt, posts_count: PostsCount,
                github_repo: GithubRepo):
    contact_author_links: list[PageLink] = [PageLink(github_repo.get_url(), PageLinkSection.CONTACT_AUTHOR)]
    decided_repo: GithubRepo = UrlParser.parse_github_url(github_repo.get_url()).repo
    addon_info: AddonInfo = AddonInfo(
        header=AddonHeader(
            id=note_size_addon_id,
            title=AddonTitle("NoteSize"),
            addon_page_url=URL("https://ankiweb.net/shared/info/1188705668"),
            rating=AddonRating(4),
            update_date=UpdateDate(date(2023, 3, 15)),
            anki_version=AnkiVersion("1.0.0")
        ),
        page=AddonPage(
            content=HtmlStr("<html><body><h1>Sample addon page content</h1></body></html>"),
            like_number=0,
            dislike_number=0,
            branches=[],
            links=contact_author_links
        ),
        github=None,
        forum=AnkiForumInfo(
            anki_forum_url=URL("https://forums.ankiweb.net/t/note-size-addon-support/46001"),
            topic_slug=topic_slug,
            topic_id=topic_id,
            last_posted_at=last_posted_at,
            posts_count=posts_count,
            topic_source=AnkiForumTopicSource.CONTACT_AUTHOR,
            created_by="author"
        )
    )

    last_commit: datetime = datetime(2023, 3, 15, 12, 0, 0, 0)
    pushed_at: datetime = datetime(2023, 3, 16, 10, 0, 0)
    created_at: datetime = datetime(2020, 1, 1, 9, 0, 0)
    manifest: AddonManifest = AddonManifest(package="note_size", name="Note Size", conflicts=["1234567"],
                                             min_point_version=45, max_point_version=None,
                                             homepage="https://example.com", mod=1678900000)
    github_service.get_languages = Mock(return_value={LanguageName("Python"): 5, LanguageName("Rust"): 2})
    github_service.get_stars_count = Mock(return_value=3)
    github_service.get_last_commit = Mock(return_value=last_commit)
    github_service.get_action_count = Mock(return_value=5)
    github_service.get_tests_count = Mock(return_value=7)
    github_service.get_repo_info = Mock(return_value=GithubRepoMeta(
        license=SpdxLicense("MIT"), fork_count=4, open_issues=2, size_kb=128, topics=[Topic("anki")],
        repo_description="A NoteSize addon", homepage=URL("https://example.com"), archived=False,
        pushed_at=pushed_at, created_at=created_at))
    github_service.get_manifest_files = Mock(
        return_value=[GithubManifestFile("manifest.json", manifest, ["manifest.json"])])
    github_service.get_dependencies = Mock(return_value=[DependencyName("requests"), DependencyName("beautifulsoup4")])
    github_service.get_readme = Mock(return_value=GithubReadme("# NoteSize\nExample readme"))
    github_service.get_ai_tooling_markers = Mock(return_value=["claude-code"])
    releases: list[GithubRelease] = [GithubRelease("v1.0", "First", datetime(2023, 3, 1, 8, 0, 0), False,
                                                   [GithubReleaseAsset("note_size.ankiaddon", 1024, 9)])]
    github_service.get_releases = Mock(return_value=releases)
    contributors: list[GithubContributor] = [GithubContributor("John", 12)]
    github_service.get_contributors = Mock(return_value=contributors)
    github_service.get_weekly_commits = Mock(return_value=[1] * 52)
    issue_history: GithubIssueHistory = GithubIssueHistory(True, 2, 3, 0, 1, 4, None, 6.5, 2, 1, 1)
    github_service.get_issue_history = Mock(return_value=issue_history)

    github_enricher.start()
    github_enricher.download_in_background(addon_info)
    github_enricher.wait_download_finish()
    act_addon_infos: AddonInfos = github_enricher.enrich(AddonInfos([addon_info]))

    exp_addon_info: AddonInfo = AddonInfo(
        header=AddonHeader(
            id=note_size_addon_id,
            title=AddonTitle("NoteSize"),
            addon_page_url=URL("https://ankiweb.net/shared/info/1188705668"),
            rating=AddonRating(4),
            update_date=UpdateDate(date(2023, 3, 15)),
            anki_version=AnkiVersion("1.0.0")
        ),
        page=AddonPage(
            content=HtmlStr("<html><body><h1>Sample addon page content</h1></body></html>"),
            like_number=0,
            dislike_number=0,
            branches=[],
            links=contact_author_links
        ),
        github=GithubInfo(
            github_repo=decided_repo,
            stars=3,
            last_commit=last_commit,
            action_count=5,
            tests_count=7,
            license=SpdxLicense("MIT"),
            fork_count=4,
            open_issues=2,
            size_kb=128,
            topics=[Topic("anki")],
            repo_description="A NoteSize addon",
            homepage=URL("https://example.com"),
            archived=False,
            pushed_at=pushed_at,
            created_at=created_at,
            primary_language=LanguageName("Python"),
            language_bytes={LanguageName("Python"): 5, LanguageName("Rust"): 2},
            manifest=manifest,
            manifest_path="manifest.json",
            dependencies=[DependencyName("requests"), DependencyName("beautifulsoup4")],
            readme=GithubReadme("# NoteSize\nExample readme"),
            ai_tooling_markers=["claude-code"],
            releases=releases,
            contributors=contributors,
            weekly_commits=[1] * 52,
            issue_history=issue_history,
            repo_source=GithubRepoSource.CONTACT_AUTHOR
        ),
        forum=AnkiForumInfo(
            anki_forum_url=URL("https://forums.ankiweb.net/t/note-size-addon-support/46001"),
            topic_slug=topic_slug,
            topic_id=topic_id,
            last_posted_at=last_posted_at,
            posts_count=posts_count,
            topic_source=AnkiForumTopicSource.CONTACT_AUTHOR,
            created_by="author"
        )
    )

    assert act_addon_infos == [exp_addon_info]


def test_enrich_fetches_every_candidate_and_keeps_the_selected(snapshot_dir: SnapshotDir,
                                                               github_service: GithubService):
    own_repo: GithubRepo = GithubRepo(GithubUserName("author"), GithubRepoName("my-addon"))
    library_repo: GithubRepo = GithubRepo(GithubUserName("kerrickstaley"), GithubRepoName("genanki"))
    github_links: list[GithubLink] = UrlParser.find_github_links(
        [URL("https://github.com/kerrickstaley/genanki"), URL("https://github.com/author/my-addon")])
    addon_info: AddonInfo = AddonInfo(
        AddonHeader(AddonId(1), AddonTitle("My Addon"), URL("https://ankiweb.net/shared/info/1"), AddonRating(0),
                    UpdateDate(date(2026, 1, 1)), AnkiVersion("25.09")),
        AddonPage(HtmlStr(""), 0, 0, [], [], github_links=github_links), None, None)
    github_service.get_languages = Mock(return_value={})
    github_service.get_stars_count = Mock(return_value=0)
    github_service.get_last_commit = Mock(return_value=None)
    github_service.get_action_count = Mock(return_value=None)
    github_service.get_tests_count = Mock(return_value=None)
    github_service.get_repo_info = Mock(return_value=GithubRepoMeta())
    github_service.get_manifest_files = Mock(return_value=[])
    github_service.get_dependencies = Mock(return_value=[])
    github_service.get_readme = Mock(side_effect=lambda repo: GithubReadme(f"README of {repo.get_id()}"))
    github_service.get_ai_tooling_markers = Mock(return_value=[])
    github_service.get_releases = Mock(return_value=[])
    github_service.get_contributors = Mock(return_value=[])
    github_service.get_weekly_commits = Mock(return_value=None)
    github_service.get_issue_history = Mock(return_value=None)
    github_service.has_repo_data = Mock(return_value=True)
    ai_repo_selector: Mock = Mock(spec=AiRepoSelector)
    ai_repo_selector.select.return_value = AiRepoAnswer(own_repo)
    github_enricher: GithubEnricher = GithubEnricher(
        snapshot_dir, github_service, GithubRepoSelector(Overrider(snapshot_dir), ai_repo_selector), offline=True)

    github_enricher.start()
    github_enricher.download_in_background(addon_info)
    github_enricher.wait_download_finish()
    act_github: GithubInfo = github_enricher.enrich(AddonInfos([addon_info]))[0].github

    assert [call.args[0] for call in github_service.get_readme.call_args_list] == [library_repo, own_repo]
    assert [call.args[0] for call in github_service.get_issue_history.call_args_list] == [library_repo, own_repo]
    assert [candidate.github_repo for candidate in ai_repo_selector.select.call_args.args[1]] == [library_repo,
                                                                                                  own_repo]
    assert act_github.github_repo == own_repo
    assert act_github.readme == "README of author/my-addon"
    assert act_github.repo_source == GithubRepoSource.AI


def test_enrich_drops_candidates_without_data(snapshot_dir: SnapshotDir, github_service: GithubService):
    own_repo: GithubRepo = GithubRepo(GithubUserName("author"), GithubRepoName("my-addon"))
    gone_repo: GithubRepo = GithubRepo(GithubUserName("gone"), GithubRepoName("deleted"))
    github_links: list[GithubLink] = UrlParser.find_github_links(
        [URL("https://github.com/gone/deleted"), URL("https://github.com/gone/deleted/issues"),
         URL("https://github.com/author/my-addon")])
    addon_info: AddonInfo = AddonInfo(
        AddonHeader(AddonId(1), AddonTitle("My Addon"), URL("https://ankiweb.net/shared/info/1"), AddonRating(0),
                    UpdateDate(date(2026, 1, 1)), AnkiVersion("25.09")),
        AddonPage(HtmlStr(""), 0, 0, [], [], github_links=github_links), None, None)
    github_service.get_languages = Mock(return_value={})
    github_service.get_stars_count = Mock(return_value=0)
    github_service.get_last_commit = Mock(return_value=None)
    github_service.get_action_count = Mock(return_value=None)
    github_service.get_tests_count = Mock(return_value=None)
    github_service.get_repo_info = Mock(return_value=GithubRepoMeta())
    github_service.get_manifest_files = Mock(return_value=[])
    github_service.get_dependencies = Mock(return_value=[])
    github_service.get_readme = Mock(return_value=None)
    github_service.get_ai_tooling_markers = Mock(return_value=[])
    github_service.get_releases = Mock(return_value=[])
    github_service.get_contributors = Mock(return_value=[])
    github_service.get_weekly_commits = Mock(return_value=None)
    github_service.get_issue_history = Mock(return_value=None)
    github_service.has_repo_data = Mock(side_effect=lambda repo: repo != gone_repo)
    github_enricher: GithubEnricher = GithubEnricher(
        snapshot_dir, github_service, GithubRepoSelector(Overrider(snapshot_dir), None), offline=True)

    github_enricher.start()
    github_enricher.download_in_background(addon_info)
    github_enricher.wait_download_finish()
    act_github: GithubInfo = github_enricher.enrich(AddonInfos([addon_info]))[0].github

    assert act_github.github_repo == own_repo
    assert act_github.repo_source == GithubRepoSource.MOST_LINKED


def test_enrich_keeps_the_manifest_files_of_a_monorepo(snapshot_dir: SnapshotDir, github_service: GithubService):
    own_repo: GithubRepo = GithubRepo(GithubUserName("author"), GithubRepoName("monorepo"))
    addon_info: AddonInfo = AddonInfo(
        AddonHeader(AddonId(1), AddonTitle("My Addon"), URL("https://ankiweb.net/shared/info/1"), AddonRating(0),
                    UpdateDate(date(2026, 1, 1)), AnkiVersion("25.09")),
        AddonPage(HtmlStr(""), 0, 0, [], [],
                  github_links=UrlParser.find_github_links([URL("https://github.com/author/monorepo")])), None, None)
    manifest_files: list[GithubManifestFile] = [
        GithubManifestFile("a/manifest.json", AddonManifest(package="a"), ["manifest.json"]),
        GithubManifestFile("b/manifest.json", AddonManifest(package="b"), ["manifest.json"])]
    github_service.get_languages = Mock(return_value={})
    github_service.get_stars_count = Mock(return_value=0)
    github_service.get_last_commit = Mock(return_value=None)
    github_service.get_action_count = Mock(return_value=None)
    github_service.get_tests_count = Mock(return_value=None)
    github_service.get_repo_info = Mock(return_value=GithubRepoMeta())
    github_service.get_manifest_files = Mock(return_value=manifest_files)
    github_service.get_dependencies = Mock(return_value=[])
    github_service.get_readme = Mock(return_value=None)
    github_service.get_ai_tooling_markers = Mock(return_value=[])
    github_service.get_releases = Mock(return_value=[])
    github_service.get_contributors = Mock(return_value=[])
    github_service.get_weekly_commits = Mock(return_value=None)
    github_service.get_issue_history = Mock(return_value=None)
    github_service.has_repo_data = Mock(return_value=True)
    github_enricher: GithubEnricher = GithubEnricher(
        snapshot_dir, github_service, GithubRepoSelector(Overrider(snapshot_dir), None), offline=True)

    github_enricher.start()
    github_enricher.download_in_background(addon_info)
    github_enricher.wait_download_finish()
    act_github: GithubInfo = github_enricher.enrich(AddonInfos([addon_info]))[0].github

    assert act_github.github_repo == own_repo
    assert act_github.manifest == AddonManifest(package="a")
    assert act_github.manifest_path == "a/manifest.json"
    assert act_github.manifest_files == manifest_files


def test_enrich_without_a_usable_repo_leaves_no_github(snapshot_dir: SnapshotDir, github_service: GithubService):
    github_links: list[GithubLink] = UrlParser.find_github_links(
        [URL("https://github.com/author"), URL("https://github.com/ankitects/anki")])
    addon_info: AddonInfo = AddonInfo(
        AddonHeader(AddonId(1), AddonTitle("My Addon"), URL("https://ankiweb.net/shared/info/1"), AddonRating(0),
                    UpdateDate(date(2026, 1, 1)), AnkiVersion("25.09")),
        AddonPage(HtmlStr(""), 0, 0, [], [], github_links=github_links), None, None)
    github_enricher: GithubEnricher = GithubEnricher(
        snapshot_dir, github_service, GithubRepoSelector(Overrider(snapshot_dir), None), offline=True)

    github_enricher.start()
    github_enricher.download_in_background(addon_info)
    github_enricher.wait_download_finish()

    assert github_enricher.enrich(AddonInfos([addon_info]))[0].github is None


def __linked_addon_info(github_urls: list[str], contact_author_url: Optional[str] = None) -> AddonInfo:
    page_links: list[PageLink] = [PageLink(URL(contact_author_url), PageLinkSection.CONTACT_AUTHOR)] \
        if contact_author_url else []
    return AddonInfo(
        AddonHeader(AddonId(1), AddonTitle("My Addon"), URL("https://ankiweb.net/shared/info/1"), AddonRating(0),
                    UpdateDate(date(2026, 1, 1)), AnkiVersion("25.09")),
        AddonPage(HtmlStr(""), 0, 0, [], page_links,
                  github_links=UrlParser.find_github_links([URL(url) for url in github_urls])), None, None)


def test_linked_repos_are_the_candidate_repos(github_enricher: GithubEnricher):
    addon_info: AddonInfo = __linked_addon_info(
        ["https://github.com/kerrickstaley/genanki", "https://github.com/author/my-addon",
         "https://github.com/author/my-addon/issues"])

    assert github_enricher.linked_repos(addon_info) == [
        GithubRepo(GithubUserName("kerrickstaley"), GithubRepoName("genanki")),
        GithubRepo(GithubUserName("author"), GithubRepoName("my-addon"))]


def test_linked_repos_are_the_contact_author_repo_alone(github_enricher: GithubEnricher):
    addon_info: AddonInfo = __linked_addon_info(["https://github.com/kerrickstaley/genanki"],
                                                "https://github.com/author/my-addon")

    assert github_enricher.linked_repos(addon_info) == [GithubRepo(GithubUserName("author"),
                                                                   GithubRepoName("my-addon"))]
