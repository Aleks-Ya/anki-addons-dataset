from typing import Optional

from anki_addons_dataset.collector.anki_contributors_collector import AnkiContributorsCollector
from anki_addons_dataset.collector.github.github_rest_client import GithubRestClient
from anki_addons_dataset.collector.github.github_service import GithubService
from anki_addons_dataset.common.data_types import GithubUserName
from anki_addons_dataset.common.working_dir import SnapshotDir


def test_download_and_read(snapshot_dir: SnapshotDir, github_rest_client: GithubRestClient,
                           github_rate_limit_guard: int) -> None:
    AnkiContributorsCollector(GithubService(snapshot_dir, github_rest_client)).download()

    contributions: Optional[dict[GithubUserName, int]] = AnkiContributorsCollector.read(snapshot_dir)

    assert contributions is not None
    assert len(contributions) > 300
    assert contributions[GithubUserName("dae")] > 7000
