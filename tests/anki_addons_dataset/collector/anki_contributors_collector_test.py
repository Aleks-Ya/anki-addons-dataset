import json
from pathlib import Path
from unittest.mock import Mock, call

from anki_addons_dataset.collector.anki_contributors_collector import AnkiContributorsCollector
from anki_addons_dataset.collector.anki_versions_collector import AnkiVersionsCollector
from anki_addons_dataset.collector.github.github_service import GithubService
from anki_addons_dataset.common.data_types import GithubContributor, GithubUserName
from anki_addons_dataset.common.working_dir import SnapshotDir


def test_download_stops_after_a_short_page():
    github_service: GithubService = Mock()
    github_service.get_contributors = Mock(side_effect=[__contributors(100), __contributors(100), __contributors(7)])
    AnkiContributorsCollector(github_service).download()
    assert github_service.get_contributors.call_args_list == [
        call(AnkiVersionsCollector.anki_repo, 1), call(AnkiVersionsCollector.anki_repo, 2),
        call(AnkiVersionsCollector.anki_repo, 3)]


def test_download_stops_after_a_missing_page():
    github_service: GithubService = Mock()
    github_service.get_contributors = Mock(return_value=None)
    AnkiContributorsCollector(github_service).download()
    github_service.get_contributors.assert_called_once_with(AnkiVersionsCollector.anki_repo, 1)


def test_download_stops_at_the_page_limit():
    github_service: GithubService = Mock()
    github_service.get_contributors = Mock(return_value=__contributors(100))
    AnkiContributorsCollector(github_service).download()
    assert github_service.get_contributors.call_count == AnkiContributorsCollector.max_pages


def test_read_missing_raw(snapshot_dir: SnapshotDir):
    assert AnkiContributorsCollector.read(snapshot_dir) is None


def test_read_merges_pages_and_lowercases_logins(snapshot_dir: SnapshotDir):
    first_page: list[dict] = [{"login": "Dae", "contributions": 7573}] + \
                             [{"login": f"user{index}", "contributions": 1} for index in range(99)]
    __write_raw(snapshot_dir, "contributors", first_page)
    __write_raw(snapshot_dir, "contributors-page-2", [{"login": "hgiesel", "contributions": 1230}])
    act: dict[GithubUserName, int] = AnkiContributorsCollector.read(snapshot_dir)
    assert len(act) == 101
    assert act[GithubUserName("dae")] == 7573
    assert act[GithubUserName("hgiesel")] == 1230


def test_read_one_short_page(snapshot_dir: SnapshotDir):
    __write_raw(snapshot_dir, "contributors", [{"login": "dae", "contributions": 7573}])
    assert AnkiContributorsCollector.read(snapshot_dir) == {GithubUserName("dae"): 7573}


def test_read_incomplete_list(snapshot_dir: SnapshotDir):
    __write_raw(snapshot_dir, "contributors", [{"login": f"user{index}", "contributions": 1} for index in range(100)])
    assert AnkiContributorsCollector.read(snapshot_dir) is None


def __contributors(count: int) -> list[GithubContributor]:
    return [GithubContributor(GithubUserName(f"user{index}"), 1) for index in range(count)]


def __write_raw(snapshot_dir: SnapshotDir, filename: str, content: object) -> None:
    raw_file: Path = snapshot_dir.get_raw_dir() / "2-github" / "ankitects" / "anki" / f"{filename}.json"
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_file.write_text(json.dumps(content))
