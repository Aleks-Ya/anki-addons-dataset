import logging
from datetime import datetime
from logging import Logger
from pathlib import Path
from typing import Optional

from pydiscourse import DiscourseClient

from anki_addons_dataset.collector.addon_infos_collector import AddonInfosCollector
from anki_addons_dataset.collector.ai.cache.ai_cache_index import AiCacheIndex
from anki_addons_dataset.collector.ai.cache.ai_cache_stats import AiCacheStats
from anki_addons_dataset.collector.ai.ai_enricher import AiEnricher
from anki_addons_dataset.collector.ai.question.ai_fork_classifier import AiForkClassifier
from anki_addons_dataset.collector.ai.question.ai_forum_verifier import AiForumVerifier
from anki_addons_dataset.collector.ai.provider.ai_provider import AiProvider
from anki_addons_dataset.collector.ai.provider.ai_provider_factory import AiProviderFactory
from anki_addons_dataset.collector.ai.question.ai_repo_selector import AiRepoSelector
from anki_addons_dataset.collector.ai.question.ai_summarizer import AiSummarizer
from anki_addons_dataset.collector.ai.question.ai_tag_vocabulary import AiTagVocabulary
from anki_addons_dataset.collector.ai.question.ai_tagger import AiTagger
from anki_addons_dataset.collector.ai.cache.cached_ai_provider import CachedAiProvider
from anki_addons_dataset.collector.anki_contributor_resolver import AnkiContributorResolver
from anki_addons_dataset.collector.anki_contributors_collector import AnkiContributorsCollector
from anki_addons_dataset.collector.anki_versions_collector import AnkiVersionsCollector
from anki_addons_dataset.collector.ankiforum.ankiforum_enricher import AnkiForumEnricher
from anki_addons_dataset.collector.ankiforum.ankiforum_service import AnkiForumService
from anki_addons_dataset.collector.ankiforum.ankiforum_topic_discoverer import AnkiForumTopicDiscoverer
from anki_addons_dataset.collector.ankiforum.ankiforum_topic_selector import AnkiForumTopicSelector
from anki_addons_dataset.collector.ankiweb.addon_page_downloader import AddonPageDownloader
from anki_addons_dataset.collector.ankiweb.addon_page_parser import AddonPageParser
from anki_addons_dataset.collector.ankiweb.addons_page_downloader import AddonsPageDownloader
from anki_addons_dataset.collector.ankiweb.ankiweb_service import AnkiWebService
from anki_addons_dataset.collector.ankiweb.author_page_downloader import AuthorPageDownloader
from anki_addons_dataset.collector.ankiweb.page_downloader import PageDownloader
from anki_addons_dataset.collector.author_resolver import AuthorResolver
from anki_addons_dataset.collector.author_row_builder import AuthorRowBuilder
from anki_addons_dataset.collector.dataset_metadata import DatasetMetadata
from anki_addons_dataset.collector.duplicate_resolver import DuplicateResolver
from anki_addons_dataset.collector.fork_resolver import ForkResolver
from anki_addons_dataset.collector.incremental.incremental_seeder import IncrementalSeeder
from anki_addons_dataset.collector.github.github_manifest_selector import GithubManifestSelector
from anki_addons_dataset.collector.github.github_enricher import GithubEnricher
from anki_addons_dataset.collector.github.github_repo_selector import GithubRepoSelector
from anki_addons_dataset.collector.github.github_rest_client import GithubRestClient
from anki_addons_dataset.collector.github.github_service import GithubService
from anki_addons_dataset.collector.license.license_resolver import LicenseResolver
from anki_addons_dataset.collector.overrider.overrider import Overrider
from anki_addons_dataset.collector.package.package_analyzer import PackageAnalyzer
from anki_addons_dataset.collector.package.package_cache_index import PackageCacheIndex, PackageKey
from anki_addons_dataset.collector.package.package_client import PackageClient
from anki_addons_dataset.collector.package.package_collector import PackageCollector
from anki_addons_dataset.collector.package.package_unavailable_list import PackageUnavailableList
from anki_addons_dataset.collector.package.package_enricher import PackageEnricher
from anki_addons_dataset.collector.package.package_forum_links import PackageForumLinks
from anki_addons_dataset.collector.raw_metadata_collector import RawMetadataCollector
from anki_addons_dataset.collector.scan.clamav_scanner import ClamavScanner
from anki_addons_dataset.collector.scan.package_scanner import PackageScanner
from anki_addons_dataset.collector.scan.scan_cache_index import ScanCacheIndex
from anki_addons_dataset.collector.sample_collector import SampleCollector
from anki_addons_dataset.common.data_types import AddonInfos, DatasetSnapshotMetadata, RawMetadata, \
    AnkiRelease, SnapshotDate, ReportDate, ScriptVersion, PageLoadTimeout, ElementWaitTimeout, PackageRow, ReviewRow
from anki_addons_dataset.common.json_helper import JsonHelper
from anki_addons_dataset.common.working_dir import SnapshotDir, WorkingDir
from anki_addons_dataset.config.app_config import AppConfig
from anki_addons_dataset.exporter.exporter_facade import ExporterFacade

log: Logger = logging.getLogger(__name__)


class CollectorFacade:
    def __init__(self, working_dir: WorkingDir, config: AppConfig, page_load_timeout: PageLoadTimeout,
                 element_wait_timeout: ElementWaitTimeout):
        self.__working_dir: WorkingDir = working_dir
        self.__config: AppConfig = config
        self.__page_load_timeout: PageLoadTimeout = page_load_timeout
        self.__element_wait_timeout: ElementWaitTimeout = element_wait_timeout

    def download_snapshot(self, snapshot_date: Optional[SnapshotDate], incremental: bool = False) -> None:
        log.info(f"===== Download dataset for {snapshot_date} =====")
        if not snapshot_date:
            raise ValueError("Snapshot date is required")
        snapshot_dir: SnapshotDir = self.__working_dir.get_snapshot_dir(snapshot_date)
        self.__check_mode(snapshot_dir, incremental)
        prev_snapshot_dir: Optional[SnapshotDir] = self.__newest_finished_snapshot_dir(snapshot_date)
        seeder: Optional[IncrementalSeeder] = self.__seeder(prev_snapshot_dir, snapshot_dir) if incremental else None
        snapshot_dir.create()
        if seeder is not None:
            seeder.mark()
        script_version: ScriptVersion = self.__script_version()
        raw_metadata_collector: RawMetadataCollector = RawMetadataCollector(snapshot_dir)
        if not raw_metadata_collector.read_metadata().start_timestamp:
            raw_metadata_collector.set_script_version(script_version)
            raw_metadata_collector.set_start_datetime(datetime.now().replace(microsecond=0))
        github_rest_client: GithubRestClient = GithubRestClient(False, self.__config.github.token_file)
        anki_github_service: GithubService = GithubService(snapshot_dir, github_rest_client, prev_snapshot_dir)
        AnkiVersionsCollector(anki_github_service).download()
        AnkiContributorsCollector(anki_github_service).download()
        addon_infos: AddonInfos = self.__collect(snapshot_dir, False, prev_snapshot_dir, seeder=seeder)
        cache_index: PackageCacheIndex = PackageCacheIndex.load(self.__working_dir.list_snapshot_dirs())
        known_unavailable: frozenset[PackageKey] = PackageUnavailableList.read(prev_snapshot_dir) \
            if incremental and prev_snapshot_dir is not None else frozenset()
        PackageCollector(snapshot_dir, PackageClient(), cache_index, known_unavailable).collect(addon_infos)
        SampleCollector(snapshot_dir).set_addons(self.__config.sample.addons)
        if not raw_metadata_collector.read_metadata().finish_timestamp:
            raw_metadata_collector.set_finish_datetime(datetime.now().replace(microsecond=0))
        log.info(f"===== Downloaded snapshot for {snapshot_date} =====\n")

    def prune_incremental_snapshots(self) -> None:
        latest_snapshot_dir: Optional[SnapshotDir] = self.__working_dir.get_latest_snapshot_dir()
        if latest_snapshot_dir is None:
            return
        keep: Optional[SnapshotDir] = self.__newest_finished_snapshot_dir(None)
        self.__working_dir.prune_incremental_snapshots(
            latest_snapshot_dir.snapshot_dir_to_snapshot_date(),
            keep.snapshot_dir_to_snapshot_date() if keep is not None else None)

    def __newest_finished_snapshot_dir(self, before: Optional[SnapshotDate]) -> Optional[SnapshotDir]:
        finished: list[SnapshotDir] = [
            snapshot_dir for snapshot_dir in self.__working_dir.list_snapshot_dirs()
            if (before is None or snapshot_dir.snapshot_dir_to_snapshot_date() < before)
            and RawMetadataCollector(snapshot_dir).read_metadata().finish_timestamp is not None]
        return finished[-1] if finished else None

    @staticmethod
    def __check_mode(snapshot_dir: SnapshotDir, incremental: bool) -> None:
        snapshot_date: SnapshotDate = snapshot_dir.snapshot_dir_to_snapshot_date()
        if snapshot_dir.is_incremental():
            if not incremental:
                raise ValueError(f"Snapshot {snapshot_date} is an incremental download: a full one would keep its "
                                 f"copied pages. Resume it with 'download --incremental', "
                                 f"or delete {snapshot_dir.get_path()} first.")
        elif incremental and RawMetadataCollector(snapshot_dir).read_metadata().start_timestamp is not None:
            raise ValueError(f"Snapshot {snapshot_date} is a full download: an incremental one would turn it into "
                             f"an incremental snapshot. Resume it with a full 'download'.")

    @staticmethod
    def __seeder(prev_snapshot_dir: Optional[SnapshotDir], snapshot_dir: SnapshotDir) -> IncrementalSeeder:
        if prev_snapshot_dir is None:
            raise ValueError("An incremental download needs a finished previous snapshot. "
                             "Run a full 'download' first.")
        return IncrementalSeeder(prev_snapshot_dir, snapshot_dir)

    def scan_snapshots(self, snapshot_date: Optional[SnapshotDate]) -> None:
        shared_index: ScanCacheIndex = ScanCacheIndex.load(
            [snapshot_dir.get_scan_cache_file() for snapshot_dir in self.__working_dir.list_snapshot_dirs()])
        log.info(f"Scan cache holds {shared_index.size()} packages across all snapshots")
        PackageScanner(ClamavScanner(), shared_index).scan(self.__selected_snapshot_dirs(snapshot_date))

    def summarize_snapshots(self, snapshot_date: Optional[SnapshotDate]) -> None:
        shared_index: AiCacheIndex = AiCacheIndex.load(
            [snapshot_dir.get_ai_cache_file() for snapshot_dir in self.__working_dir.list_snapshot_dirs()])
        log.info(f"AI cache holds {shared_index.size()} answers across all snapshots")
        total_stats: AiCacheStats = AiCacheStats()
        for snapshot_dir in self.__selected_snapshot_dirs(snapshot_date):
            total_stats = total_stats + self.__summarize_snapshot(snapshot_dir, shared_index)
        log.info(f"Total AI cache hits: {total_stats.hit_count}, misses: {total_stats.miss_count}")

    def __selected_snapshot_dirs(self, snapshot_date: Optional[SnapshotDate]) -> list[SnapshotDir]:
        if not snapshot_date:
            return self.__working_dir.list_snapshot_dirs()
        snapshot_dir: SnapshotDir = self.__working_dir.get_snapshot_dir(snapshot_date)
        if not snapshot_dir.get_path().is_dir():
            raise FileNotFoundError(f"No snapshot for {snapshot_date} in {self.__working_dir.get_history_dir()}. "
                                    f"Run the 'download -d {snapshot_date}' operation first.")
        return [snapshot_dir]

    def __summarize_snapshot(self, snapshot_dir: SnapshotDir, shared_index: AiCacheIndex) -> AiCacheStats:
        snapshot_date: SnapshotDate = snapshot_dir.snapshot_dir_to_snapshot_date()
        log.info(f"===== Summarize snapshot for {snapshot_date} =====")
        ai_provider: CachedAiProvider = self.__ai_provider(snapshot_dir, False, shared_index)
        summary_provider: CachedAiProvider = self.__ai_provider(snapshot_dir, False, shared_index, cache_blank=False)
        fork_verifier: Optional[CachedAiProvider] = self.__fork_verifier(snapshot_dir, False, shared_index)
        # No create(): this step only fills 1-raw, and wiping 3-final would discard an existing report.
        addon_infos: AddonInfos = self.__collect(snapshot_dir, True, ai_provider=ai_provider)
        # The filled cache is the result; PARSE reads it back
        self.__ai_enrich(addon_infos, ai_provider, summary_provider, fork_verifier)
        stats: AiCacheStats = self.__cache_stats(ai_provider, summary_provider, fork_verifier)
        log.info(f"AI cache hits: {stats.hit_count}, misses: {stats.miss_count}")
        log.info(f"===== Summarized snapshot for {snapshot_date} =====\n")
        return stats

    def parse_snapshots(self, snapshot_date: Optional[SnapshotDate]) -> None:
        package_analyzer: PackageAnalyzer = PackageAnalyzer(self.__working_dir.get_cache_dir())
        for snapshot_dir in self.__selected_snapshot_dirs(snapshot_date):
            self.__parse_snapshot(snapshot_dir.snapshot_dir_to_snapshot_date(), package_analyzer)
        log.info(f"Packages analysed (not in the package analysis cache): {package_analyzer.analyzed_count()}")

    def __parse_snapshot(self, snapshot_date: SnapshotDate, package_analyzer: PackageAnalyzer) -> None:
        log.info(f"===== Parse snapshot for {snapshot_date} =====")
        snapshot_dir: SnapshotDir = self.__working_dir.get_snapshot_dir(snapshot_date).create()
        script_version: ScriptVersion = self.__script_version()
        ai_provider: CachedAiProvider = self.__ai_provider(snapshot_dir, True)
        summary_provider: CachedAiProvider = self.__ai_provider(snapshot_dir, True, cache_blank=False)
        fork_verifier: Optional[CachedAiProvider] = self.__fork_verifier(snapshot_dir, True)
        addon_infos: AddonInfos = self.__collect(snapshot_dir, True, ai_provider=ai_provider)
        addon_infos = self.__ai_enrich(addon_infos, ai_provider, summary_provider, fork_verifier)
        addon_infos = ForkResolver(Overrider(snapshot_dir)).resolve(addon_infos)
        addon_infos = PackageEnricher(snapshot_dir, package_analyzer).enrich(addon_infos)
        addon_infos = LicenseResolver.resolve(addon_infos)
        addon_infos = DuplicateResolver(Overrider(snapshot_dir)).resolve(addon_infos)
        addon_infos = GithubManifestSelector.select(addon_infos)
        addon_infos = AnkiContributorResolver.resolve(addon_infos, AnkiContributorsCollector.read(snapshot_dir))
        cache_miss_count: int = self.__cache_stats(ai_provider, summary_provider, fork_verifier).miss_count
        if cache_miss_count:
            log.warning(f"{cache_miss_count} AI answers (repo choices, forum topic checks, summaries, tags or "
                        f"fork labels) are missing from the cache. Run the 'ai' operation to fill the cache.")
        JsonHelper.write_addon_infos_dump(addon_infos, script_version, snapshot_dir.get_addon_infos_dump())
        log.info(f"===== Parsed snapshot for {snapshot_date} =====\n")

    def report_snapshots(self, snapshot_date: Optional[SnapshotDate], report_date: ReportDate) -> None:
        for snapshot_dir in self.__selected_snapshot_dirs(snapshot_date):
            self.__report_snapshot(snapshot_dir.snapshot_dir_to_snapshot_date(), report_date)

    def __report_snapshot(self, snapshot_date: SnapshotDate, report_date: ReportDate) -> None:
        log.info(f"===== Report snapshot for {snapshot_date} =====")
        snapshot_dir: SnapshotDir = self.__working_dir.get_snapshot_dir(snapshot_date).create_final_dir()
        dump_file: Path = snapshot_dir.get_addon_infos_dump()
        if not dump_file.exists():
            raise FileNotFoundError(f"Missing parsed dump {dump_file}. Run the 'parse' operation first.")
        script_version, addon_infos = JsonHelper.read_addon_infos_dump(dump_file)
        current_script_version: ScriptVersion = self.__script_version()
        if script_version != current_script_version:
            log.warning(f"Dump was parsed with script version {script_version}, "
                        f"current version is {current_script_version}. Re-run 'parse' if the parsing logic changed.")
        exporter_facade: ExporterFacade = ExporterFacade(snapshot_dir)
        dataset_snapshot_metadata: DatasetSnapshotMetadata = DatasetMetadata.create_dataset_snapshot_metadata(
            snapshot_dir, script_version, report_date)
        DatasetMetadata.write_snapshot_metadata_to_json(snapshot_dir, dataset_snapshot_metadata)
        raw_metadata_collector: RawMetadataCollector = RawMetadataCollector(snapshot_dir)
        raw_metadata: RawMetadata = raw_metadata_collector.read_metadata()
        anki_versions: Optional[list[AnkiRelease]] = AnkiVersionsCollector.read(snapshot_dir)
        if anki_versions is None:
            log.warning("No Anki tags in the snapshot, the anki_versions table is skipped")
        exporter_facade.export_all(addon_infos, AiTagVocabulary.definitions(), anki_versions,
                                   self.__review_rows(addon_infos), self.__package_rows(addon_infos),
                                   AuthorRowBuilder.rows(addon_infos), dataset_snapshot_metadata, raw_metadata)
        log.info(f"===== Reported snapshot for {snapshot_date} =====\n")

    def __ai_provider(self, snapshot_dir: SnapshotDir, offline: bool, shared_index: Optional[AiCacheIndex] = None,
                      model_name: Optional[str] = None, cache_blank: bool = True) -> CachedAiProvider:
        return CachedAiProvider(AiProviderFactory.create(self.__config.ai, offline, model_name),
                                snapshot_dir.get_ai_cache_file(), shared_index, offline, cache_blank)

    def __fork_verifier(self, snapshot_dir: SnapshotDir, offline: bool,
                        shared_index: Optional[AiCacheIndex] = None) -> Optional[CachedAiProvider]:
        model_name: Optional[str] = self.__config.ai.fork_verify_model
        return self.__ai_provider(snapshot_dir, offline, shared_index, model_name) if model_name else None

    @staticmethod
    def __cache_stats(ai_provider: CachedAiProvider, summary_provider: CachedAiProvider,
                      fork_verifier: Optional[CachedAiProvider]) -> AiCacheStats:
        stats: AiCacheStats = ai_provider.get_cache_stats() + summary_provider.get_cache_stats()
        return stats + fork_verifier.get_cache_stats() if fork_verifier else stats

    def __ai_enrich(self, addon_infos: AddonInfos, ai_provider: CachedAiProvider, summary_provider: CachedAiProvider,
                    fork_verifier: Optional[CachedAiProvider]) -> AddonInfos:
        ai_summarizer: AiSummarizer = AiSummarizer(summary_provider, self.__config.ai.readme_max_chars)
        ai_tagger: AiTagger = AiTagger(ai_provider, self.__config.ai.readme_max_chars)
        ai_fork_classifier: AiForkClassifier = AiForkClassifier(
            ai_provider, {addon_info.header.id: addon_info.header.title for addon_info in addon_infos},
            self.__config.ai.readme_max_chars, fork_verifier, ForkResolver.github_fork_owners(addon_infos))
        ai_enricher: AiEnricher = AiEnricher(ai_summarizer, ai_tagger, ai_fork_classifier, ai_provider.get_model())
        log.info(f"Summarizing, tagging and classifying forks of {len(addon_infos)} addons")
        ai_enricher.start()
        for addon_info in addon_infos:
            ai_enricher.download_in_background(addon_info)
        ai_enricher.wait_download_finish()
        return ai_enricher.enrich(addon_infos)

    @staticmethod
    def __review_rows(addon_infos: AddonInfos) -> list[ReviewRow]:
        rows: list[ReviewRow] = [
            ReviewRow(addon_info.header.id, review)
            for addon_info in addon_infos for review in addon_info.page.reviews]
        return sorted(rows, key=lambda row: (row.addon_id, -row.review.date.toordinal()))

    @staticmethod
    def __package_rows(addon_infos: AddonInfos) -> list[PackageRow]:
        return [PackageRow(addon_info.header.id, branch)
                for addon_info in sorted(addon_infos, key=lambda addon_info: addon_info.header.id)
                if addon_info.package is not None for branch in addon_info.package.branches]

    @staticmethod
    def __script_version() -> ScriptVersion:
        version_file: Path = Path(__file__).parent.parent / "version.txt"
        return ScriptVersion(version_file.read_text().strip())

    def __collect(self, snapshot_dir: SnapshotDir, offline: bool,
                  prev_snapshot_dir: Optional[SnapshotDir] = None,
                  ai_provider: Optional[AiProvider] = None,
                  seeder: Optional[IncrementalSeeder] = None) -> AddonInfos:
        log.info(f"Offline: {offline}")
        overrider: Overrider = Overrider(snapshot_dir)
        addon_page_parser: AddonPageParser = AddonPageParser()
        page_downloader: PageDownloader = PageDownloader(self.__page_load_timeout, self.__element_wait_timeout)
        addons_page_downloader: AddonsPageDownloader = AddonsPageDownloader(page_downloader, snapshot_dir, offline)
        addon_page_downloader: AddonPageDownloader = AddonPageDownloader(
            page_downloader, snapshot_dir, addon_page_parser, offline)
        author_page_downloader: AuthorPageDownloader = AuthorPageDownloader(page_downloader, snapshot_dir, offline)
        ankiweb_service: AnkiWebService = AnkiWebService(addons_page_downloader, addon_page_downloader,
                                                         author_page_downloader)
        github_rest_client: GithubRestClient = GithubRestClient(offline, self.__config.github.token_file)
        github_service: GithubService = GithubService(snapshot_dir, github_rest_client, prev_snapshot_dir, offline)
        discourse_client: DiscourseClient = DiscourseClient(host="https://forums.ankiweb.net",
                                                            api_username=None, api_key=None)
        anki_forum_service: AnkiForumService = AnkiForumService(discourse_client, snapshot_dir, offline)
        ai_repo_selector: Optional[AiRepoSelector] = AiRepoSelector(ai_provider) if ai_provider else None
        github_repo_selector: GithubRepoSelector = GithubRepoSelector(overrider, ai_repo_selector)
        github_enricher: GithubEnricher = GithubEnricher(snapshot_dir, github_service, github_repo_selector, offline)
        ai_forum_verifier: Optional[AiForumVerifier] = AiForumVerifier(ai_provider) if ai_provider else None
        anki_forum_enricher: AnkiForumEnricher = AnkiForumEnricher(
            snapshot_dir, anki_forum_service, AnkiForumTopicSelector(overrider), ai_forum_verifier, offline)
        max_addons: Optional[int] = SampleCollector(snapshot_dir).effective_addons(
            self.__config.sample.addons) if offline else self.__config.sample.addons
        anki_forum_topic_discoverer: AnkiForumTopicDiscoverer = AnkiForumTopicDiscoverer(
            anki_forum_service, ai_forum_verifier, max_addons is None, PackageForumLinks(snapshot_dir))
        addon_infos_collector: AddonInfosCollector = AddonInfosCollector(
            ankiweb_service, github_enricher, anki_forum_enricher, anki_forum_topic_discoverer,
            AuthorResolver(overrider), max_addons, seeder)
        return addon_infos_collector.collect_addons()
