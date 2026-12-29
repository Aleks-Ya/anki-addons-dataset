import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest
from pydiscourse import DiscourseClient

from anki_addons_dataset.collector.ankiforum.ankiforum_enricher import AnkiForumEnricher
from anki_addons_dataset.collector.ankiforum.ankiforum_topic_selector import AnkiForumTopicSelector
from anki_addons_dataset.collector.ankiforum.ankiforum_service import TopicSlug, TopicId, AnkiForumService
from anki_addons_dataset.collector.ankiweb.addon_page_downloader import AddonPageDownloader
from anki_addons_dataset.collector.ankiweb.addon_page_parser import AddonPageParser
from anki_addons_dataset.collector.ankiweb.addons_page_downloader import AddonsPageDownloader
from anki_addons_dataset.collector.ankiweb.ankiweb_service import AnkiWebService
from anki_addons_dataset.collector.ankiweb.author_page_downloader import AuthorPageDownloader
from anki_addons_dataset.collector.ankiweb.page_downloader import PageDownloader
from anki_addons_dataset.collector.collector_facade import CollectorFacade
from anki_addons_dataset.collector.dataset_metadata import DatasetMetadata
from anki_addons_dataset.collector.github.github_enricher import GithubEnricher
from anki_addons_dataset.collector.github.github_repo_selector import GithubRepoSelector
from anki_addons_dataset.collector.github.github_rest_client import GithubRestClient
from anki_addons_dataset.collector.github.github_service import GithubService
from anki_addons_dataset.collector.overrider.overrider import Overrider
from anki_addons_dataset.common.data_types import AddonId, GithubRepo, GithubUserName, GithubRepoName, LastPostedAt, \
    URL, PostsCount, AddonInfo, AddonHeader, AddonPage, GithubInfo, AnkiForumInfo, LanguageName, AddonInfos, \
    DatasetSnapshotMetadata, RawMetadata, AnkiVersion, AnkiPointVersion, AnkiVersionKind, AddonBranch, HtmlStr, \
    SnapshotDate, ReportDate, ScriptVersion, AddonRating, UpdateDate, AddonTitle, AddonDescription, PageLoadTimeout, \
    ElementWaitTimeout, AiInfo, AiSummary, AiTag, AiModel, AuthorInfo, AuthorId, AnkiForumTopicSource, GithubRelease, \
    GithubReleaseAsset, GithubContributor, GithubIssueHistory
from anki_addons_dataset.common.working_dir import WorkingDir, SnapshotDir
from anki_addons_dataset.config.app_config import AppConfig, AiConfig, GithubConfig, HuggingFaceConfig
from anki_addons_dataset.exporter.xlsx.xlsx_exporter import XlsxExporter
from anki_addons_dataset.facade.facade import Facade
from anki_addons_dataset.huggingface.hugging_face_client import HuggingFaceClient
from anki_addons_dataset.initializer.working_dir_backup import WorkingDirBackup
from anki_addons_dataset.initializer.working_dir_initializer import WorkingDirInitializer


@pytest.fixture
def working_dir_path() -> Path:
    return Path(tempfile.mkdtemp())


@pytest.fixture
def working_dir(working_dir_path: Path) -> WorkingDir:
    return WorkingDir(working_dir_path)


@pytest.fixture
def github_token_file(working_dir_path: Path) -> Path:
    token_file: Path = working_dir_path / ".github" / "token.txt"
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text("secret-token\n")
    return token_file


@pytest.fixture
def ai_api_key_file(working_dir_path: Path) -> Path:
    api_key_file: Path = working_dir_path / ".config" / "ai-api-key.txt"
    api_key_file.parent.mkdir(parents=True, exist_ok=True)
    api_key_file.write_text("secret-ai-key\n")
    return api_key_file


@pytest.fixture
def app_config(working_dir_path: Path, github_token_file: Path, ai_api_key_file: Path) -> AppConfig:
    defaults: AppConfig = AppConfig.defaults()
    return AppConfig(
        working_dir=working_dir_path,
        github=GithubConfig(token_file=github_token_file),
        ai=AiConfig(endpoint="https://ai.example.com", api_key_file=ai_api_key_file, model="test-model",
                    readme_max_chars=defaults.ai.readme_max_chars),
        huggingface=HuggingFaceConfig(repo_id=defaults.huggingface.repo_id,
                                      synced_dirs=defaults.huggingface.synced_dirs),
        logging=defaults.logging,
        sample=defaults.sample)


@pytest.fixture
def snapshot_date() -> SnapshotDate:
    return SnapshotDate(date.fromisoformat("2025-01-25"))


@pytest.fixture
def snapshot_dir(working_dir: WorkingDir, snapshot_date: SnapshotDate) -> SnapshotDir:
    return working_dir.get_snapshot_dir(snapshot_date).create()


@pytest.fixture
def overrider(snapshot_dir: SnapshotDir) -> Overrider:
    return Overrider(snapshot_dir)


@pytest.fixture
def note_size_addon_id() -> AddonId:
    return AddonId(1188705668)


@pytest.fixture
def hyper_tts_addon_id() -> AddonId:
    return AddonId(111623432)


@pytest.fixture
def page_load_timeout() -> PageLoadTimeout:
    return PageLoadTimeout(60)


@pytest.fixture
def element_wait_timeout() -> ElementWaitTimeout:
    return ElementWaitTimeout(10)


@pytest.fixture
def page_downloader() -> PageDownloader:
    return Mock()


@pytest.fixture
def addon_page_parser() -> AddonPageParser:
    return AddonPageParser()


@pytest.fixture
def offline() -> bool:
    return False


@pytest.fixture
def addons_page_downloader(page_downloader: PageDownloader, snapshot_dir: SnapshotDir,
                           offline: bool) -> AddonsPageDownloader:
    return AddonsPageDownloader(page_downloader, snapshot_dir, offline)


@pytest.fixture
def addon_page_downloader(page_downloader: PageDownloader, snapshot_dir: SnapshotDir,
                          addon_page_parser: AddonPageParser, offline: bool) -> AddonPageDownloader:
    return AddonPageDownloader(page_downloader, snapshot_dir, addon_page_parser, offline)


@pytest.fixture
def author_page_downloader(page_downloader: PageDownloader, snapshot_dir: SnapshotDir,
                           offline: bool) -> AuthorPageDownloader:
    return AuthorPageDownloader(page_downloader, snapshot_dir, offline)


@pytest.fixture
def ankiweb_service(addons_page_downloader: AddonsPageDownloader, addon_page_downloader: AddonPageDownloader,
                    author_page_downloader: AuthorPageDownloader) -> AnkiWebService:
    return AnkiWebService(addons_page_downloader, addon_page_downloader, author_page_downloader)


@pytest.fixture
def collector_facade(working_dir: WorkingDir, app_config: AppConfig, page_load_timeout: PageLoadTimeout,
                     element_wait_timeout: ElementWaitTimeout) -> CollectorFacade:
    return CollectorFacade(working_dir, app_config, page_load_timeout, element_wait_timeout)


@pytest.fixture
def github_rest_client() -> GithubRestClient:
    return Mock(**{"is_graphql_limited.return_value": False})


@pytest.fixture
def topic_slug() -> TopicSlug:
    return TopicSlug("note-size-addon-support")


@pytest.fixture
def topic_id() -> TopicId:
    return TopicId(46001)


@pytest.fixture
def anki_forum_url(topic_slug: TopicSlug, topic_id: TopicId) -> URL:
    return URL(f"https://forums.ankiweb.net/t/{topic_slug}/{topic_id}")


@pytest.fixture
def last_posted_at() -> LastPostedAt:
    return LastPostedAt(datetime(2023, 9, 10, 12, 0, 0, 0, tzinfo=timezone.utc))


@pytest.fixture
def posts_count() -> PostsCount:
    return PostsCount(42)


@pytest.fixture
def addon_header(note_size_addon_id: AddonId) -> AddonHeader:
    return AddonHeader(
        id=note_size_addon_id,
        title=AddonTitle("NoteSize"),
        addon_page_url=URL("https://ankiweb.net/shared/info/1188705668"),
        rating=AddonRating(4),
        update_date=UpdateDate(date(2023, 3, 15)),
        anki_version=AnkiVersion("25.09.2~"),
        anki_point_version=AnkiPointVersion(250902),
        anki_version_kind=AnkiVersionKind.TESTED
    )


@pytest.fixture
def addon_info(addon_header: AddonHeader, github_repo: GithubRepo, topic_slug: TopicSlug, topic_id: TopicId,
               last_posted_at: LastPostedAt, posts_count: PostsCount) -> AddonInfo:
    return AddonInfo(
        header=addon_header,
        page=AddonPage(
            content=HtmlStr("<html><body><h1>Sample addon page content</h1></body></html>"),
            like_number=0,
            dislike_number=0,
            branches=[AddonBranch(min_anki_version=AnkiVersion("24.04.1"),
                                  max_anki_version=AnkiVersion("25.09.2+"),
                                  updated=date(2023, 3, 15),
                                  min_point_version=AnkiPointVersion(240401),
                                  max_point_version=AnkiPointVersion(250902),
                                  max_version_kind=AnkiVersionKind.TESTED)],
            links=[],
            description=AddonDescription("Sample addon description for full text search"),
            ai_declaration_markers=["chatgpt"],
            description_html=HtmlStr("<p>Sample addon <b>description</b> for full text search</p>"),
            description_pre_wrap=True,
            other_items_count=2,
            package_size_kb=230
        ),
        github=GithubInfo(
            github_repo=github_repo,
            language_bytes={LanguageName("Python"): 5, LanguageName("Rust"): 2},
            stars=3,
            last_commit=datetime(2023, 3, 15, 12, 0, 0, 0),
            action_count=5,
            tests_count=7,
            ai_tooling_markers=["claude-code", "cursor"],
            releases=[GithubRelease("v1.1-beta", None, datetime(2023, 3, 10, 9, 0, 0), True,
                                    [GithubReleaseAsset("note_size.ankiaddon", 2048, 3)]),
                      GithubRelease("v1.0", "First release", datetime(2023, 3, 1, 8, 0, 0), False,
                                    [GithubReleaseAsset("note_size.ankiaddon", 1024, 9)])],
            contributors=[GithubContributor("John", 40), GithubContributor("Jane", 2)],
            weekly_commits=[0] * 50 + [3, 1],
            issue_history=GithubIssueHistory(True, 2, 5, 1, 1, 3, datetime(2023, 3, 14, 10, 0, 0), 6.5, 4, 1, 2),
            owner_anki_contributions=12,
            owner_is_organization=False
        ),
        forum=AnkiForumInfo(
            anki_forum_url=URL("https://forums.ankiweb.net/t/note-size-addon-support/46001"),
            topic_slug=topic_slug,
            topic_id=topic_id,
            last_posted_at=last_posted_at,
            posts_count=posts_count,
            topic_source=AnkiForumTopicSource.CONTACT_AUTHOR,
            created_by="author"
        ),
        ai=AiInfo(
            summary=AiSummary("Shows the size of the collection and of individual notes."),
            model=AiModel("test-model"),
            tags=[AiTag("statistics")]
        ),
        author=AuthorInfo(
            author_id=AuthorId(1188705668),
            addon_ids=[AddonId(1188705668), AddonId(1312127886), AddonId(1956435337)],
            anki_contributions=12,
            github_account=GithubUserName("John")
        )
    )


@pytest.fixture
def addon_infos(addon_info: AddonInfo) -> AddonInfos:
    return AddonInfos([addon_info])


@pytest.fixture
def discourse_client() -> DiscourseClient:
    return DiscourseClient(host="", api_username=None, api_key=None)


@pytest.fixture
def anki_forum_service(discourse_client: DiscourseClient, snapshot_dir: SnapshotDir, offline: bool) -> AnkiForumService:
    return AnkiForumService(discourse_client, snapshot_dir, offline)


@pytest.fixture
def github_service(snapshot_dir: SnapshotDir, github_rest_client: GithubRestClient,
                   offline: bool) -> GithubService:
    return GithubService(snapshot_dir, github_rest_client, offline=offline)


@pytest.fixture
def github_enricher(snapshot_dir: SnapshotDir, github_service: GithubService) -> GithubEnricher:
    return GithubEnricher(snapshot_dir, github_service, GithubRepoSelector(Overrider(snapshot_dir), None))


@pytest.fixture
def anki_forum_enricher(snapshot_dir: SnapshotDir, anki_forum_service: AnkiForumService) -> AnkiForumEnricher:
    return AnkiForumEnricher(snapshot_dir, anki_forum_service, AnkiForumTopicSelector(Overrider(snapshot_dir)))


@pytest.fixture
def github_repo() -> GithubRepo:
    return GithubRepo(GithubUserName("John"), GithubRepoName("app"))


@pytest.fixture
def xlsx_exporter(snapshot_dir: SnapshotDir) -> XlsxExporter:
    return XlsxExporter(snapshot_dir.get_final_dir())


@pytest.fixture
def working_dir_backup(working_dir: WorkingDir) -> WorkingDirBackup:
    return WorkingDirBackup(working_dir)


@pytest.fixture
def hugging_face_client() -> HuggingFaceClient:
    return Mock()


@pytest.fixture
def working_dir_initializer(working_dir: WorkingDir, hugging_face_client: HuggingFaceClient,
                            working_dir_backup: WorkingDirBackup) -> WorkingDirInitializer:
    return WorkingDirInitializer(working_dir, hugging_face_client, working_dir_backup)


@pytest.fixture
def facade(working_dir: WorkingDir, hugging_face_client: HuggingFaceClient, app_config: AppConfig,
           page_load_timeout: PageLoadTimeout, element_wait_timeout: ElementWaitTimeout) -> Facade:
    return Facade(working_dir, hugging_face_client, app_config, page_load_timeout, element_wait_timeout)


@pytest.fixture
def script_version() -> ScriptVersion:
    return ScriptVersion("0.12.0")


@pytest.fixture
def raw_metadata(script_version: ScriptVersion) -> RawMetadata:
    return RawMetadata(start_timestamp=datetime(2025, 10, 25), script_version=script_version)


@pytest.fixture
def dataset_snapshot_metadata(snapshot_dir: SnapshotDir, script_version: ScriptVersion,
                              report_date: ReportDate) -> DatasetSnapshotMetadata:
    return DatasetMetadata.create_dataset_snapshot_metadata(snapshot_dir, script_version, report_date)


@pytest.fixture
def report_date() -> ReportDate:
    return ReportDate(datetime(2026, 4, 25, 14, 25, 45))
