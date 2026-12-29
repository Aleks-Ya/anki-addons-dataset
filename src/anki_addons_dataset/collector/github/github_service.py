import hashlib
import time
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any, Optional
import logging
from logging import Logger

from requests import Response

from anki_addons_dataset.collector.github.github_rest_client import GithubRestClient
from anki_addons_dataset.collector.github.handler.actions_repo_handler import ActionsRepoHandler
from anki_addons_dataset.collector.github.handler.ai_tooling_detector import AiToolingDetector
from anki_addons_dataset.collector.github.handler.contents_repo_handler import ContentsRepoHandler
from anki_addons_dataset.collector.github.handler.contributors_repo_handler import ContributorsRepoHandler
from anki_addons_dataset.collector.github.handler.dependencies_parser import DependenciesParser
from anki_addons_dataset.collector.github.handler.issue_history_repo_handler import IssueHistoryRepoHandler
from anki_addons_dataset.collector.github.handler.languages_repo_handler import LanguagesRepoHandler
from anki_addons_dataset.collector.github.handler.last_commit_repo_handler import LastCommitRepoHandler
from anki_addons_dataset.collector.github.handler.manifest_parser import MalformedManifestError, ManifestParser
from anki_addons_dataset.collector.github.handler.participation_repo_handler import ParticipationRepoHandler
from anki_addons_dataset.collector.github.handler.readme_repo_handler import ReadmeRepoHandler
from anki_addons_dataset.collector.github.handler.releases_repo_handler import ReleasesRepoHandler
from anki_addons_dataset.collector.github.handler.repo_handler import RepoHandler
from anki_addons_dataset.collector.github.handler.repo_info_repo_handler import GithubRepoMeta, RepoInfoRepoHandler
from anki_addons_dataset.collector.github.handler.stars_repo_handler import StarsRepoHandler
from anki_addons_dataset.collector.github.handler.tag_names_repo_handler import TagNamesRepoHandler
from anki_addons_dataset.collector.github.handler.tests_repo_handler import TestsRepoHandler
from anki_addons_dataset.collector.github.handler.tree_entries_repo_handler import TreeEntriesRepoHandler
from anki_addons_dataset.common.data_types import AddonManifest, DependencyName, GithubReadme, GithubRepo, \
    GithubRepoId, LanguageName, GithubRelease, GithubContributor, GithubIssueHistory, GithubManifestFile
from anki_addons_dataset.common.working_dir import SnapshotDir

log: Logger = logging.getLogger(__name__)


class GithubService:
    __computing_retry_delays: tuple[int, ...] = (2, 5, 10)
    __max_manifest_files: int = 50

    def __init__(self, snapshot_dir: SnapshotDir, github_rest_client: GithubRestClient,
                 prev_snapshot_dir: Optional[SnapshotDir] = None, offline: bool = False):
        self.__raw_dir: Path = snapshot_dir.get_github_dir()
        self.__stage_dir: Path = snapshot_dir.get_stage_dir() / "2-github"
        self.__prev_raw_dir: Optional[Path] = \
            prev_snapshot_dir.get_github_dir() if prev_snapshot_dir else None
        self.__github_rest_client: GithubRestClient = github_rest_client
        self.__offline: bool = offline
        self.__repo_locks: dict[GithubRepoId, Lock] = {}
        self.__repo_locks_lock: Lock = Lock()

    def has_repo_data(self, repo: GithubRepo) -> bool:
        handler: RepoHandler = StarsRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return handler.is_downloaded() and not handler.is_repo_marked_as_not_found()

    def get_languages(self, repo: GithubRepo) -> dict[LanguageName, int]:
        handler: RepoHandler = LanguagesRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        languages: Optional[dict[LanguageName, int]] = self.__get_value(handler)
        if languages is None:
            return {}
        return languages

    def get_stars_count(self, repo: GithubRepo) -> int:
        handler: RepoHandler = StarsRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        stars_count: Optional[int] = self.__get_value(handler)
        if stars_count is None:
            raise ValueError(f"Stars count is None for repo: {repo}")
        return stars_count

    def get_last_commit(self, repo: GithubRepo) -> Optional[datetime]:
        handler: RepoHandler = LastCommitRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return self.__get_value(handler)

    def get_action_count(self, repo: GithubRepo) -> Optional[int]:
        handler: RepoHandler = ActionsRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return self.__get_value(handler)

    def get_tests_count(self, repo: GithubRepo) -> Optional[int]:
        handler: RepoHandler = TestsRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return self.__get_value(handler)

    def get_repo_info(self, repo: GithubRepo) -> GithubRepoMeta:
        # Shares the cached `info.json` with StarsRepoHandler, so no extra API call is made.
        handler: RepoHandler = RepoInfoRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        meta: Optional[GithubRepoMeta] = self.__get_value(handler)
        return meta if meta is not None else GithubRepoMeta()

    def get_readme(self, repo: GithubRepo) -> Optional[GithubReadme]:
        handler: RepoHandler = ReadmeRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return self.__get_value(handler)

    def get_releases(self, repo: GithubRepo) -> Optional[list[GithubRelease]]:
        handler: RepoHandler = ReleasesRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return self.__get_value(handler)

    def get_contributors(self, repo: GithubRepo, page: int = 1) -> Optional[list[GithubContributor]]:
        handler: RepoHandler = ContributorsRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir,
                                                       page)
        return self.__get_value(handler)

    def get_weekly_commits(self, repo: GithubRepo) -> Optional[list[int]]:
        handler: RepoHandler = ParticipationRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return self.__get_value(handler)

    def get_tag_names(self, repo: GithubRepo) -> list[str]:
        handler: RepoHandler = TagNamesRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return self.__get_value(handler) or []

    def get_issue_history(self, repo: GithubRepo) -> Optional[GithubIssueHistory]:
        handler: IssueHistoryRepoHandler = IssueHistoryRepoHandler(
            repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        with self.__repo_lock(handler.get_repo_id()):
            self.__download_issue_history(handler)
            if not handler.is_downloaded():
                return None
            issue_history: Optional[GithubIssueHistory] = handler.extract_return_value()
            handler.write_stage(issue_history)
            return issue_history

    def get_manifest_files(self, repo: GithubRepo) -> list[GithubManifestFile]:
        file_paths: list[str] = self.__get_file_paths(repo)
        paths: list[str] = self.__find_files(file_paths, "manifest.json")[:self.__max_manifest_files]
        manifest_files: list[GithubManifestFile] = []
        for index, path in enumerate(paths):
            raw_name: str = "manifest" if index == 0 else \
                f"manifest-{hashlib.sha1(path.encode()).hexdigest()[:12]}"
            manifest: Optional[AddonManifest] = GithubService.__parse_manifest(
                self.__get_contents(repo, path, raw_name), repo, path)
            manifest_files.append(GithubManifestFile(path, manifest, self.__dir_files(file_paths, path, paths)))
        return manifest_files

    @staticmethod
    def __parse_manifest(content: Optional[str], repo: GithubRepo, path: str) -> Optional[AddonManifest]:
        try:
            return ManifestParser.parse(content)
        except MalformedManifestError as e:
            log.info(f"Ignoring malformed manifest.json (GitHub {repo.get_id()}: {path}): {e}")
            return None

    def get_dependencies(self, repo: GithubRepo) -> list[DependencyName]:
        dependencies: list[DependencyName] = []
        requirements_path: Optional[str] = self.__find_file(repo, "requirements.txt")
        if requirements_path is not None:
            requirements_content: Optional[str] = self.__get_contents(repo, requirements_path, "requirements")
            dependencies.extend(DependenciesParser.parse_requirements(requirements_content))
        pyproject_path: Optional[str] = self.__find_file(repo, "pyproject.toml")
        if pyproject_path is not None:
            pyproject_content: Optional[str] = self.__get_contents(repo, pyproject_path, "pyproject")
            dependencies.extend(DependenciesParser.parse_pyproject(pyproject_content))
        return list(dict.fromkeys(dependencies))

    def get_ai_tooling_markers(self, repo: GithubRepo, readme: Optional[GithubReadme]) -> list[str]:
        # Reuses the cached repo tree (shared with tests/manifest lookup, no extra call) plus the fetched README.
        return AiToolingDetector.detect(self.__get_file_paths(repo), readme)

    def __get_file_paths(self, repo: GithubRepo) -> list[str]:
        handler: RepoHandler = TreeEntriesRepoHandler(repo, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return self.__get_value(handler) or []

    def __find_file(self, repo: GithubRepo, basename: str) -> Optional[str]:
        paths: list[str] = self.__find_files(self.__get_file_paths(repo), basename)
        return paths[0] if paths else None

    @staticmethod
    def __find_files(file_paths: list[str], basename: str) -> list[str]:
        return sorted((path for path in file_paths if path.rsplit("/", 1)[-1] == basename),
                      key=lambda path: (path.count("/"), path))

    @staticmethod
    def __dir_files(file_paths: list[str], manifest_path: str, manifest_paths: list[str]) -> list[str]:
        def directory(path: str) -> str:
            return path.rsplit("/", 1)[0] + "/" if "/" in path else ""

        prefix: str = directory(manifest_path)
        deeper: list[str] = [directory(path) for path in manifest_paths
                             if directory(path) != prefix and directory(path).startswith(prefix)]
        return [path[len(prefix):] for path in file_paths
                if path.startswith(prefix) and not any(path.startswith(other) for other in deeper)]

    def __get_contents(self, repo: GithubRepo, path: str, raw_name: str) -> Optional[str]:
        handler: RepoHandler = ContentsRepoHandler(
            repo, path, raw_name, self.__raw_dir, self.__stage_dir, self.__prev_raw_dir)
        return self.__get_value(handler)

    def __repo_lock(self, repo_id: GithubRepoId) -> Lock:
        with self.__repo_locks_lock:
            return self.__repo_locks.setdefault(repo_id, Lock())

    def __get_value(self, handler: RepoHandler) -> Optional[Any]:
        with self.__repo_lock(handler.get_repo_id()):
            return self.__get_value_unlocked(handler)

    def __get_value_unlocked(self, handler: RepoHandler) -> Optional[Any]:
        if not handler.is_downloaded():
            if handler.is_repo_marked_as_not_found():
                return handler.get_not_found_return_value()
            if self.__offline:
                log.debug(f"Offline mode is enabled. Skip fetching {handler.get_url()}")
                return handler.get_not_found_return_value()
            url: str = handler.get_url()
            etag: Optional[str] = handler.get_prev_etag()
            response: Response = self.__get_computed(url, etag)
            if response.status_code == 200:
                handler.status_200(response)
            elif response.status_code == 202:
                handler.status_202()
                return handler.get_not_found_return_value()
            elif response.status_code == 204:
                handler.status_204(response)
            elif response.status_code == 304:
                handler.status_304()
            elif response.status_code == 404:
                handler.status_404()
            elif response.status_code == 409:
                handler.status_409(response)
            else:
                handler.status_other(response)
        return_value: Optional[Any] = handler.extract_return_value()
        handler.write_stage(return_value)
        return return_value

    def __get_computed(self, url: str, etag: Optional[str]) -> Response:
        # GitHub answers 202 while it computes repository statistics in the background.
        response: Response = self.__github_rest_client.get_from_url(url, etag)
        for delay in self.__computing_retry_delays:
            if response.status_code != 202:
                break
            log.info(f"GitHub is computing {url}, retrying in {delay}s")
            time.sleep(delay)
            response = self.__github_rest_client.get_from_url(url, etag)
        return response

    def __download_issue_history(self, handler: IssueHistoryRepoHandler) -> None:
        if handler.is_downloaded() or handler.is_repo_marked_as_not_found() or self.__offline:
            return
        response: Response = self.__post_issue_history(handler)
        if handler.is_complete(response):
            handler.status_200(response)
        else:
            log.warning(f"No issue history for {handler.get_repo_id()}: "
                        f"status {response.status_code}: {response.text}")

    def __post_issue_history(self, handler: IssueHistoryRepoHandler) -> Response:
        response: Response = self.__github_rest_client.post_graphql(handler.query, handler.get_variables())
        for delay in self.__computing_retry_delays:
            if handler.is_complete(response) or self.__github_rest_client.is_graphql_limited(response):
                break
            log.info(f"Incomplete issue history for {handler.get_repo_id()}, retrying in {delay}s")
            time.sleep(delay)
            response = self.__github_rest_client.post_graphql(handler.query, handler.get_variables())
        return response
