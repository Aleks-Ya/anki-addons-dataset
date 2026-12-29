from pathlib import Path

from anki_addons_dataset.collector.github.handler.contributors_repo_handler import ContributorsRepoHandler
from anki_addons_dataset.common.data_types import GithubRepo


def test_first_page(tmp_path: Path, github_repo: GithubRepo):
    handler: ContributorsRepoHandler = ContributorsRepoHandler(github_repo, tmp_path / "raw", tmp_path / "stage")
    assert handler.get_url() == "https://api.github.com/repos/John/app/contributors?per_page=100"
    assert handler.get_raw_file() == tmp_path / "raw" / "John" / "app" / "contributors.json"
    assert handler.get_etag_file() == tmp_path / "raw" / "John" / "app" / "contributors.etag"
    assert handler.get_stage_file() == tmp_path / "stage" / "John" / "app" / "contributors.json"


def test_next_page(tmp_path: Path, github_repo: GithubRepo):
    handler: ContributorsRepoHandler = ContributorsRepoHandler(github_repo, tmp_path / "raw", tmp_path / "stage",
                                                               page=3)
    assert handler.get_url() == "https://api.github.com/repos/John/app/contributors?per_page=100&page=3"
    assert handler.get_raw_file() == tmp_path / "raw" / "John" / "app" / "contributors-page-3.json"
    assert handler.get_etag_file() == tmp_path / "raw" / "John" / "app" / "contributors-page-3.etag"
    assert handler.get_stage_file() == tmp_path / "stage" / "John" / "app" / "contributors-page-3.json"
