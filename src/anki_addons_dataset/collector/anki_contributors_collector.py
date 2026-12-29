import logging
from logging import Logger
from typing import Optional

from anki_addons_dataset.collector.anki_versions_collector import AnkiVersionsCollector
from anki_addons_dataset.collector.github.github_service import GithubService
from anki_addons_dataset.collector.github.handler.contributors_repo_handler import ContributorsRepoHandler
from anki_addons_dataset.common.data_types import GithubContributor, GithubUserName
from anki_addons_dataset.common.working_dir import SnapshotDir

log: Logger = logging.getLogger(__name__)


class AnkiContributorsCollector:
    max_pages: int = 10

    def __init__(self, github_service: GithubService) -> None:
        self.__github_service: GithubService = github_service

    def download(self) -> None:
        count: int = 0
        for page in range(1, AnkiContributorsCollector.max_pages + 1):
            contributors: list[GithubContributor] = self.__github_service.get_contributors(
                AnkiVersionsCollector.anki_repo, page) or []
            count += len(contributors)
            if len(contributors) < ContributorsRepoHandler.page_size:
                break
        else:
            log.warning(f"Anki repo has more than {AnkiContributorsCollector.max_pages} pages of contributors, "
                        f"the rest are skipped")
        log.info(f"Anki repo has {count} contributors with a GitHub account")

    @staticmethod
    def read(snapshot_dir: SnapshotDir) -> Optional[dict[GithubUserName, int]]:
        contributions: dict[GithubUserName, int] = {}
        for page in range(1, AnkiContributorsCollector.max_pages + 1):
            handler: ContributorsRepoHandler = ContributorsRepoHandler(
                AnkiVersionsCollector.anki_repo, snapshot_dir.get_raw_dir() / "2-github",
                snapshot_dir.get_stage_dir() / "2-github", page=page)
            if not handler.is_downloaded():
                log.info("No complete list of Anki contributors in the snapshot, "
                         "the Anki contributions of addon authors are unknown")
                return None
            contributors: list[GithubContributor] = handler.extract_return_value() or []
            for contributor in contributors:
                login: GithubUserName = GithubUserName(contributor.login.lower())
                contributions[login] = contributions.get(login, 0) + contributor.contributions
            if len(contributors) < ContributorsRepoHandler.page_size:
                break
        return contributions
