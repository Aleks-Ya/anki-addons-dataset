import base64
import json
import logging
import time
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from typing import Optional
from unittest.mock import Mock, patch

import pytest
from requests import Response

from anki_addons_dataset.collector.github.github_rest_client import GithubRestClient
from anki_addons_dataset.collector.github.github_service import GithubService
from anki_addons_dataset.collector.github.handler.repo_info_repo_handler import GithubRepoMeta
from anki_addons_dataset.common.data_types import AddonManifest, DependencyName, GithubRepo, LanguageName, \
    SnapshotDate, SpdxLicense, Topic, GithubRepoName, GithubUserName, GithubRelease, GithubReleaseAsset, \
    GithubContributor, GithubIssueHistory, GithubManifestFile
from anki_addons_dataset.common.working_dir import SnapshotDir, WorkingDir


__issue_history_content: str = """{"data":{"repository":{
    "hasIssuesEnabled":true,
    "openIssues":{"totalCount":2},"closedIssues":{"totalCount":3},
    "openPullRequests":{"totalCount":0},"closedPullRequests":{"totalCount":1},"mergedPullRequests":{"totalCount":4},
    "recentlyClosedIssues":{"nodes":[{"closedAt":"2026-01-02T00:00:00Z"}]},
    "recentIssues":{"nodes":[]},"recentPullRequests":{"nodes":[]}}}}"""
__issue_history: GithubIssueHistory = GithubIssueHistory(True, 2, 3, 0, 1, 4, datetime(2026, 1, 2), None, 0, 0, 0)


def test_get_languages_200(github_service: GithubService, github_rest_client: GithubRestClient,
                           github_repo: GithubRepo):
    content: str = """{"Python":145190,"Shell":1154}"""
    github_rest_client.get_from_url = __mock_content(content)
    exp: dict[LanguageName, int] = {LanguageName("Python"): 145190, LanguageName("Shell"): 1154}
    assert github_service.get_languages(github_repo) == exp
    assert github_service.get_languages(github_repo) == exp  # cached
    github_rest_client.get_from_url.assert_called_once()


def test_get_languages_404(github_service: GithubService, github_rest_client: GithubRestClient,
                           github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=404)
    exp: dict[LanguageName, int] = {}
    assert github_service.get_languages(github_repo) == exp
    assert github_service.get_languages(github_repo) == exp  # cached
    github_rest_client.get_from_url.assert_called_once()


def test_get_languages_409(github_service: GithubService, github_rest_client: GithubRestClient,
                           github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=409)
    with pytest.raises(RuntimeError) as ex_info:
        github_service.get_languages(github_repo)
    assert "Error status 409 for John/app: " in ex_info.value.args
    github_rest_client.get_from_url.assert_called_once()


def test_get_tag_names_200(github_service: GithubService, github_rest_client: GithubRestClient,
                           github_repo: GithubRepo):
    content: str = ('[{"ref":"refs/tags/2.1.66","object":{"sha":"a"}},'
                    '{"ref":"refs/tags/25.09.2","object":{"sha":"b"}}]')
    github_rest_client.get_from_url = __mock_content(content)
    exp: list[str] = ["2.1.66", "25.09.2"]
    assert github_service.get_tag_names(github_repo) == exp
    assert github_service.get_tag_names(github_repo) == exp  # cached
    github_rest_client.get_from_url.assert_called_once_with(
        "https://api.github.com/repos/John/app/git/matching-refs/tags", None)


def test_get_tag_names_404(github_service: GithubService, github_rest_client: GithubRestClient,
                           github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=404)
    assert github_service.get_tag_names(github_repo) == []


def test_get_issue_history_200(github_service: GithubService, github_rest_client: GithubRestClient,
                               snapshot_dir: SnapshotDir, github_repo: GithubRepo):
    github_rest_client.post_graphql = __mock_content(__issue_history_content)
    assert github_service.get_issue_history(github_repo) == __issue_history
    assert github_service.get_issue_history(github_repo) == __issue_history  # cached
    github_rest_client.post_graphql.assert_called_once()
    assert github_rest_client.post_graphql.call_args.args[1] == {"owner": "John", "name": "app"}
    assert json.loads(__issue_history_file(snapshot_dir).read_text()) == json.loads(__issue_history_content)
    stage_file: Path = snapshot_dir.get_stage_dir() / "2-github" / "John" / "app" / "issue-history.json"
    assert json.loads(stage_file.read_text())["open_issue_count"] == 2


def test_get_issue_history_not_found_is_stored_without_marker(github_service: GithubService,
                                                              github_rest_client: GithubRestClient,
                                                              snapshot_dir: SnapshotDir,
                                                              github_repo: GithubRepo):
    content: str = """{"data":{"repository":null},"errors":[{"type":"NOT_FOUND"}]}"""
    github_rest_client.post_graphql = __mock_content(content)
    assert github_service.get_issue_history(github_repo) is None
    assert json.loads(__issue_history_file(snapshot_dir).read_text()) == json.loads(content)
    assert not (__issue_history_file(snapshot_dir).parent / "NOT_FOUND_404").exists()


def test_get_issue_history_retries_incomplete_answers(github_service: GithubService,
                                                      github_rest_client: GithubRestClient,
                                                      github_repo: GithubRepo):
    github_rest_client.post_graphql = Mock(side_effect=[
        __response("""{"data":{"repository":{}},"errors":[{"type":"FORBIDDEN"}]}""", 200),
        __response("<html>Bad Gateway</html>", 502),
        __response("not json", 200),
        __response(__issue_history_content, 200)])
    with patch("anki_addons_dataset.collector.github.github_service.time.sleep") as sleep:
        assert github_service.get_issue_history(github_repo) == __issue_history
    assert [call.args[0] for call in sleep.call_args_list] == [2, 5, 10]


def test_get_issue_history_gives_up_without_file(github_service: GithubService,
                                                 github_rest_client: GithubRestClient,
                                                 snapshot_dir: SnapshotDir, github_repo: GithubRepo):
    github_rest_client.post_graphql = Mock(side_effect=lambda _query, _variables: __response("", 502))
    with patch("anki_addons_dataset.collector.github.github_service.time.sleep"):
        assert github_service.get_issue_history(github_repo) is None
    assert github_rest_client.post_graphql.call_count == 4
    assert not __issue_history_file(snapshot_dir).exists()


def test_get_issue_history_stops_on_rate_limited_answer(github_service: GithubService,
                                                        github_rest_client: GithubRestClient,
                                                        snapshot_dir: SnapshotDir, github_repo: GithubRepo):
    github_rest_client.post_graphql = __mock_content("""{"errors":[{"type":"RATE_LIMITED"}]}""")
    github_rest_client.is_graphql_limited = Mock(return_value=True)
    with patch("anki_addons_dataset.collector.github.github_service.time.sleep") as sleep:
        assert github_service.get_issue_history(github_repo) is None
    github_rest_client.post_graphql.assert_called_once()
    sleep.assert_not_called()
    assert not __issue_history_file(snapshot_dir).exists()


def test_get_issue_history_skips_repo_marked_as_not_found(github_service: GithubService,
                                                          github_rest_client: GithubRestClient,
                                                          snapshot_dir: SnapshotDir, github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=404)
    github_rest_client.post_graphql = Mock()
    github_service.get_languages(github_repo)
    assert github_service.get_issue_history(github_repo) is None
    github_rest_client.post_graphql.assert_not_called()
    assert not __issue_history_file(snapshot_dir).exists()


def test_get_issue_history_offline_without_file(snapshot_dir: SnapshotDir, github_rest_client: GithubRestClient,
                                                github_repo: GithubRepo):
    github_rest_client.post_graphql = Mock()
    assert GithubService(snapshot_dir, github_rest_client, offline=True).get_issue_history(github_repo) is None
    github_rest_client.post_graphql.assert_not_called()


def test_get_issue_history_offline_reads_the_file(snapshot_dir: SnapshotDir, github_rest_client: GithubRestClient,
                                                  github_repo: GithubRepo):
    github_rest_client.post_graphql = Mock()
    __issue_history_file(snapshot_dir).parent.mkdir(parents=True, exist_ok=True)
    __issue_history_file(snapshot_dir).write_text(__issue_history_content)
    offline_service: GithubService = GithubService(snapshot_dir, github_rest_client, offline=True)
    assert offline_service.get_issue_history(github_repo) == __issue_history
    github_rest_client.post_graphql.assert_not_called()


def test_stars_count_200(github_service: GithubService, github_rest_client: GithubRestClient, github_repo: GithubRepo):
    content: str = """{"stargazers_count":5}"""
    github_rest_client.get_from_url = __mock_content(content)
    exp: int = 5
    assert github_service.get_stars_count(github_repo) == exp
    assert github_service.get_stars_count(github_repo) == exp  # cached
    github_rest_client.get_from_url.assert_called_once()


def test_has_repo_data_after_200(github_service: GithubService, github_rest_client: GithubRestClient,
                                 github_repo: GithubRepo):
    assert not github_service.has_repo_data(github_repo)
    github_rest_client.get_from_url = __mock_content("""{"stargazers_count":5}""")
    github_service.get_stars_count(github_repo)
    assert github_service.has_repo_data(github_repo)


def test_has_repo_data_after_404(github_service: GithubService, github_rest_client: GithubRestClient,
                                 github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=404)
    github_service.get_languages(github_repo)
    github_service.get_stars_count(github_repo)
    assert not github_service.has_repo_data(github_repo)


def test_has_repo_data_offline_without_download(snapshot_dir: SnapshotDir, github_rest_client: GithubRestClient,
                                                github_repo: GithubRepo):
    offline_service: GithubService = GithubService(snapshot_dir, github_rest_client, offline=True)
    offline_service.get_stars_count(github_repo)
    assert not offline_service.has_repo_data(github_repo)


def test_get_last_commit_200(github_service: GithubService, github_rest_client: GithubRestClient,
                             github_repo: GithubRepo):
    content: str = """[{"commit":{"committer":{"date":"2023-02-05T19:55:48Z"}}}]"""
    github_rest_client.get_from_url = __mock_content(content)
    exp: datetime = datetime(2023, 2, 5, 19, 55, 48)
    assert github_service.get_last_commit(github_repo) == exp
    assert github_service.get_last_commit(github_repo) == exp  # cached
    github_rest_client.get_from_url.assert_called_once()


def test_get_releases_200(github_service: GithubService, github_rest_client: GithubRestClient,
                          github_repo: GithubRepo):
    content: str = """[
        {"tag_name":"v2.0","name":"","draft":true,"prerelease":false,"published_at":null,"assets":[]},
        {"tag_name":"v1.1","name":"Beta","draft":false,"prerelease":true,"published_at":"2023-03-10T09:00:00Z",
         "assets":[]},
        {"tag_name":"v1.0","name":"","draft":false,"prerelease":false,"published_at":"2023-03-01T08:00:00Z",
         "assets":[{"name":"app.ankiaddon","size":1024,"download_count":9}]}]"""
    github_rest_client.get_from_url = __mock_content(content)
    exp: list[GithubRelease] = [
        GithubRelease("v1.1", "Beta", datetime(2023, 3, 10, 9, 0, 0), True, []),
        GithubRelease("v1.0", None, datetime(2023, 3, 1, 8, 0, 0), False,
                      [GithubReleaseAsset("app.ankiaddon", 1024, 9)])]
    assert github_service.get_releases(github_repo) == exp
    assert github_service.get_releases(github_repo) == exp  # cached
    github_rest_client.get_from_url.assert_called_once_with(
        "https://api.github.com/repos/John/app/releases?per_page=100", None)


def test_get_releases_none_published(github_service: GithubService, github_rest_client: GithubRestClient,
                                     github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("[]")
    assert github_service.get_releases(github_repo) == []


def test_get_releases_404(github_service: GithubService, github_rest_client: GithubRestClient,
                          github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=404)
    assert github_service.get_releases(github_repo) is None


def test_get_contributors_200(github_service: GithubService, github_rest_client: GithubRestClient,
                              github_repo: GithubRepo):
    content: str = """[{"login":"John","type":"User","contributions":40},
                       {"login":"Jane","type":"User","contributions":2}]"""
    github_rest_client.get_from_url = __mock_content(content)
    exp: list[GithubContributor] = [GithubContributor("John", 40), GithubContributor("Jane", 2)]
    assert github_service.get_contributors(github_repo) == exp
    assert github_service.get_contributors(github_repo) == exp  # cached
    github_rest_client.get_from_url.assert_called_once_with(
        "https://api.github.com/repos/John/app/contributors?per_page=100", None)


def test_get_contributors_of_an_empty_repo(github_service: GithubService, github_rest_client: GithubRestClient,
                                           github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=204)
    assert github_service.get_contributors(github_repo) == []
    assert github_service.get_contributors(github_repo) == []  # cached
    github_rest_client.get_from_url.assert_called_once()


def test_get_contributors_404(github_service: GithubService, github_rest_client: GithubRestClient,
                              github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=404)
    assert github_service.get_contributors(github_repo) is None


def test_get_weekly_commits_200(github_service: GithubService, github_rest_client: GithubRestClient,
                                github_repo: GithubRepo):
    weekly_commits: list[int] = [0] * 50 + [3, 1]
    github_rest_client.get_from_url = __mock_content(f'{{"all":{weekly_commits},"owner":{[0] * 52}}}')
    assert github_service.get_weekly_commits(github_repo) == weekly_commits
    assert github_service.get_weekly_commits(github_repo) == weekly_commits  # cached
    github_rest_client.get_from_url.assert_called_once_with(
        "https://api.github.com/repos/John/app/stats/participation", None)


def test_get_weekly_commits_retries_while_github_computes(github_service: GithubService,
                                                         github_rest_client: GithubRestClient,
                                                         github_repo: GithubRepo):
    github_rest_client.get_from_url = Mock(side_effect=[
        __response("{}", 202), __response("{}", 202), __response(f'{{"all":{[1] * 52}}}', 200)])
    with patch("anki_addons_dataset.collector.github.github_service.time.sleep") as sleep:
        assert github_service.get_weekly_commits(github_repo) == [1] * 52
    assert [call.args[0] for call in sleep.call_args_list] == [2, 5]
    assert github_rest_client.get_from_url.call_count == 3


def test_get_weekly_commits_gives_up_while_github_computes(github_service: GithubService,
                                                          github_rest_client: GithubRestClient,
                                                          github_repo: GithubRepo):
    github_rest_client.get_from_url = Mock(side_effect=lambda _url, _etag=None: __response("{}", 202))
    with patch("anki_addons_dataset.collector.github.github_service.time.sleep"):
        assert github_service.get_weekly_commits(github_repo) is None
        assert github_rest_client.get_from_url.call_count == 4
        assert github_service.get_weekly_commits(github_repo) is None
    assert github_rest_client.get_from_url.call_count == 8


def test_get_weekly_commits_404(github_service: GithubService, github_rest_client: GithubRestClient,
                                github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=404)
    assert github_service.get_weekly_commits(github_repo) is None


def test_get_action_count_200(github_service: GithubService, github_rest_client: GithubRestClient,
                              github_repo: GithubRepo):
    content: str = """{"total_count":7}"""
    github_rest_client.get_from_url = __mock_content(content)
    exp: int = 7
    assert github_service.get_action_count(github_repo) == exp
    assert github_service.get_action_count(github_repo) == exp  # cached
    github_rest_client.get_from_url.assert_called_once()


def test_get_tests_count_200(github_service: GithubService, github_rest_client: GithubRestClient,
                             github_repo: GithubRepo):
    content: str = """{"tree":[{"path":"src/app/service.py"},{"path":"test/app/service_test.py"}],"truncated":false}"""
    github_rest_client.get_from_url = __mock_content(content)
    exp: int = 1
    assert github_service.get_tests_count(github_repo) == exp
    assert github_service.get_tests_count(github_repo) == exp  # cached
    github_rest_client.get_from_url.assert_called_once()


def test_get_repo_info_200(github_service: GithubService, github_rest_client: GithubRestClient,
                           github_repo: GithubRepo):
    content: str = """{"stargazers_count":5,"license":{"spdx_id":"MIT"},"forks_count":4,"open_issues_count":2,
        "size":128,"topics":["anki","flashcards"],"description":"An addon","homepage":"https://example.com",
        "archived":false,"pushed_at":"2023-03-16T10:00:00Z","created_at":"2020-01-01T09:00:00Z"}"""
    github_rest_client.get_from_url = __mock_content(content)
    meta: GithubRepoMeta = github_service.get_repo_info(github_repo)
    assert meta == GithubRepoMeta(license=SpdxLicense("MIT"), fork_count=4, open_issues=2, size_kb=128,
                                  topics=[Topic("anki"), Topic("flashcards")], repo_description="An addon",
                                  homepage="https://example.com", archived=False,
                                  pushed_at=datetime(2023, 3, 16, 10, 0, 0), created_at=datetime(2020, 1, 1, 9, 0, 0))


def test_get_repo_info_reads_the_fork_source(github_service: GithubService, github_rest_client: GithubRestClient,
                                             github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content(
        """{"fork":true,"parent":{"name":"mid","owner":{"login":"middle"}},
        "source":{"name":"Pokemanki","owner":{"login":"origin"}}}""")
    assert github_service.get_repo_info(github_repo).fork_source == GithubRepo(GithubUserName("origin"),
                                                                              GithubRepoName("Pokemanki"))


def test_get_repo_info_reads_the_canonical_repo(github_service: GithubService, github_rest_client: GithubRestClient,
                                                github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("""{"name":"Pokemanki","owner":{"login":"NewOrg"}}""")
    assert github_service.get_repo_info(github_repo).canonical_repo == GithubRepo(GithubUserName("NewOrg"),
                                                                                 GithubRepoName("Pokemanki"))


def test_get_repo_info_reads_an_organization_owner(github_service: GithubService, github_rest_client: GithubRestClient,
                                                   github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content(
        """{"name":"Pokemanki","owner":{"login":"NewOrg","type":"Organization"}}""")
    assert github_service.get_repo_info(github_repo).owner_is_organization is True


def test_get_repo_info_reads_a_user_owner(github_service: GithubService, github_rest_client: GithubRestClient,
                                          github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("""{"name":"Pokemanki","owner":{"login":"Me","type":"User"}}""")
    assert github_service.get_repo_info(github_repo).owner_is_organization is False


def test_get_repo_info_without_an_owner_type_has_no_owner_kind(github_service: GithubService,
                                                               github_rest_client: GithubRestClient,
                                                               github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("""{"name":"Pokemanki","owner":{"login":"Me"}}""")
    assert github_service.get_repo_info(github_repo).owner_is_organization is None


def test_get_repo_info_without_an_owner_has_no_canonical_repo(github_service: GithubService,
                                                               github_rest_client: GithubRestClient,
                                                               github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("""{"name":"Pokemanki"}""")
    assert github_service.get_repo_info(github_repo).canonical_repo is None


def test_get_repo_info_ignores_the_source_of_a_non_fork(github_service: GithubService,
                                                        github_rest_client: GithubRestClient, github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content(
        """{"fork":false,"source":{"name":"r","owner":{"login":"u"}}}""")
    assert github_service.get_repo_info(github_repo).fork_source is None


def test_get_repo_info_reuses_stars_info_cache(github_service: GithubService, github_rest_client: GithubRestClient,
                                               github_repo: GithubRepo):
    content: str = """{"stargazers_count":5,"license":{"spdx_id":"MIT"}}"""
    github_rest_client.get_from_url = __mock_content(content)
    assert github_service.get_stars_count(github_repo) == 5
    assert github_service.get_repo_info(github_repo).license == SpdxLicense("MIT")  # extracted from cached info.json
    github_rest_client.get_from_url.assert_called_once()  # no extra API call for repo info


def test_get_repo_info_keeps_noassertion_license(github_service: GithubService,
                                                  github_rest_client: GithubRestClient, github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("""{"license":{"spdx_id":"NOASSERTION"}}""")
    assert github_service.get_repo_info(github_repo).license == "NOASSERTION"


def test_get_readme_200(github_service: GithubService, github_rest_client: GithubRestClient, github_repo: GithubRepo):
    encoded: str = base64.b64encode(b"# NoteSize\nExample").decode("ascii")
    github_rest_client.get_from_url = __mock_content(f'{{"encoding":"base64","content":"{encoded}"}}')
    assert github_service.get_readme(github_repo) == "# NoteSize\nExample"


def test_get_readme_404(github_service: GithubService, github_rest_client: GithubRestClient, github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("", status_code=404)
    assert github_service.get_readme(github_repo) is None


def test_get_manifest_files(github_service: GithubService, github_rest_client: GithubRestClient,
                            github_repo: GithubRepo):
    manifest_json: str = """{"package":"note_size","name":"Note Size","conflicts":["123"],
        "min_point_version":45,"homepage":"https://example.com","mod":1678900000}"""
    encoded: str = base64.b64encode(manifest_json.encode()).decode("ascii")
    tree: str = """{"tree":[{"path":"README.md"},{"path":"src/note_size/manifest.json"}],"truncated":false}"""
    github_rest_client.get_from_url = __mock_by_url({
        "https://api.github.com/repos/John/app/git/trees/HEAD?recursive=1": tree,
        "https://api.github.com/repos/John/app/contents/src/note_size/manifest.json":
            f'{{"encoding":"base64","content":"{encoded}"}}',
    })
    assert github_service.get_manifest_files(github_repo) == [GithubManifestFile(
        "src/note_size/manifest.json",
        AddonManifest(package="note_size", name="Note Size", conflicts=["123"], min_point_version=45,
                      max_point_version=None, homepage="https://example.com", mod=1678900000),
        ["manifest.json"])]


def test_get_manifest_files_malformed(github_service: GithubService, github_rest_client: GithubRestClient,
                                      github_repo: GithubRepo, caplog: pytest.LogCaptureFixture):
    encoded: str = base64.b64encode(b'{"package":{"name":"x"}}').decode("ascii")
    github_rest_client.get_from_url = __mock_by_url({
        "https://api.github.com/repos/John/app/git/trees/HEAD?recursive=1":
            """{"tree":[{"path":"src/manifest.json"}],"truncated":false}""",
        "https://api.github.com/repos/John/app/contents/src/manifest.json":
            f'{{"encoding":"base64","content":"{encoded}"}}',
    })
    with caplog.at_level(logging.INFO):
        assert github_service.get_manifest_files(github_repo) == [
            GithubManifestFile("src/manifest.json", None, ["manifest.json"])]
    assert "Ignoring malformed manifest.json (GitHub John/app: src/manifest.json): 'package' is not a string" \
           in caplog.messages


def test_get_manifest_files_absent(github_service: GithubService, github_rest_client: GithubRestClient,
                                   github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_content("""{"tree":[{"path":"README.md"}],"truncated":false}""")
    assert github_service.get_manifest_files(github_repo) == []


def test_get_manifest_files_of_a_monorepo(github_service: GithubService, github_rest_client: GithubRestClient,
                                          github_repo: GithubRepo, snapshot_dir: SnapshotDir):
    def contents(package: str) -> str:
        encoded: str = base64.b64encode(f'{{"package":"{package}"}}'.encode()).decode("ascii")
        return f'{{"encoding":"base64","content":"{encoded}"}}'

    tree: str = """{"tree":[{"path":"README.md"},{"path":"b/manifest.json"},{"path":"b/main.py"},
        {"path":"a/manifest.json"},{"path":"a/main.py"},{"path":"a/inner/manifest.json"},{"path":"a/inner/x.py"},
        {"path":"manifest.json"}],"truncated":false}"""
    github_rest_client.get_from_url = __mock_by_url({
        "https://api.github.com/repos/John/app/git/trees/HEAD?recursive=1": tree,
        "https://api.github.com/repos/John/app/contents/manifest.json": contents("root"),
        "https://api.github.com/repos/John/app/contents/a/manifest.json": contents("a"),
        "https://api.github.com/repos/John/app/contents/b/manifest.json": contents("b"),
        "https://api.github.com/repos/John/app/contents/a/inner/manifest.json": contents("inner"),
    })

    assert github_service.get_manifest_files(github_repo) == [
        GithubManifestFile("manifest.json", AddonManifest(package="root"), ["README.md", "manifest.json"]),
        GithubManifestFile("a/manifest.json", AddonManifest(package="a"), ["manifest.json", "main.py"]),
        GithubManifestFile("b/manifest.json", AddonManifest(package="b"), ["manifest.json", "main.py"]),
        GithubManifestFile("a/inner/manifest.json", AddonManifest(package="inner"), ["manifest.json", "x.py"])]
    repo_raw_dir: Path = snapshot_dir.get_raw_dir() / "2-github" / "John" / "app"
    assert (repo_raw_dir / "manifest.json").exists()
    assert len(list(repo_raw_dir.glob("manifest-*.json"))) == 3


def test_get_manifest_files_is_capped(github_service: GithubService, github_rest_client: GithubRestClient,
                                      github_repo: GithubRepo):
    paths: str = ",".join(f'{{"path":"addon{index:02}/manifest.json"}}' for index in range(60))
    github_rest_client.get_from_url = __mock_by_url({
        "https://api.github.com/repos/John/app/git/trees/HEAD?recursive=1": f'{{"tree":[{paths}],"truncated":false}}'})

    manifest_files: list[GithubManifestFile] = github_service.get_manifest_files(github_repo)

    assert [manifest_file.path for manifest_file in manifest_files] == \
           [f"addon{index:02}/manifest.json" for index in range(50)]


def test_get_manifest_files_offline_without_downloaded_contents(snapshot_dir: SnapshotDir,
                                                                github_rest_client: GithubRestClient,
                                                                github_repo: GithubRepo):
    github_rest_client.get_from_url = __mock_by_url({
        "https://api.github.com/repos/John/app/git/trees/HEAD?recursive=1":
            """{"tree":[{"path":"a/manifest.json"},{"path":"b/manifest.json"}],"truncated":false}"""})
    online_service: GithubService = GithubService(snapshot_dir, github_rest_client)
    online_service.get_tests_count(github_repo)
    github_rest_client.get_from_url = Mock()
    offline_service: GithubService = GithubService(snapshot_dir, github_rest_client, offline=True)

    assert offline_service.get_manifest_files(github_repo) == [
        GithubManifestFile("a/manifest.json", None, ["manifest.json"]),
        GithubManifestFile("b/manifest.json", None, ["manifest.json"])]
    github_rest_client.get_from_url.assert_not_called()


def test_get_dependencies(github_service: GithubService, github_rest_client: GithubRestClient, github_repo: GithubRepo):
    requirements: str = base64.b64encode(b"requests>=2.0\n# comment\nbeautifulsoup4==4.12\n").decode("ascii")
    tree: str = """{"tree":[{"path":"requirements.txt"}],"truncated":false}"""
    github_rest_client.get_from_url = __mock_by_url({
        "https://api.github.com/repos/John/app/git/trees/HEAD?recursive=1": tree,
        "https://api.github.com/repos/John/app/contents/requirements.txt":
            f'{{"encoding":"base64","content":"{requirements}"}}',
    })
    assert github_service.get_dependencies(github_repo) == [DependencyName("requests"),
                                                            DependencyName("beautifulsoup4")]


def test_offline_returns_empties_without_downloading(snapshot_dir: SnapshotDir,
                                                     github_rest_client: GithubRestClient, github_repo: GithubRepo):
    github_rest_client.get_from_url = Mock()
    offline_service: GithubService = GithubService(snapshot_dir, github_rest_client, offline=True)

    assert offline_service.get_stars_count(github_repo) == 0
    assert offline_service.get_languages(github_repo) == {}
    assert offline_service.get_last_commit(github_repo) is None
    assert offline_service.get_action_count(github_repo) is None
    assert offline_service.get_tests_count(github_repo) is None
    assert offline_service.get_repo_info(github_repo) == GithubRepoMeta()
    assert offline_service.get_readme(github_repo) is None
    assert offline_service.get_manifest_files(github_repo) == []
    assert offline_service.get_dependencies(github_repo) == []
    assert offline_service.get_releases(github_repo) is None
    assert offline_service.get_contributors(github_repo) is None
    assert offline_service.get_weekly_commits(github_repo) is None
    github_rest_client.get_from_url.assert_not_called()


def test_conditional_get_304_copies_previous_snapshot(working_dir: WorkingDir,
                                                       github_rest_client: GithubRestClient, github_repo: GithubRepo):
    prev_snapshot: SnapshotDir = working_dir.get_snapshot_dir(SnapshotDate(date.fromisoformat("2025-01-01"))).create()
    curr_snapshot: SnapshotDir = working_dir.get_snapshot_dir(SnapshotDate(date.fromisoformat("2025-01-02"))).create()

    # Previous snapshot: a 200 response carrying an ETag persists an .etag sidecar next to the raw file.
    prev_service: GithubService = GithubService(prev_snapshot, github_rest_client)
    github_rest_client.get_from_url = __mock_content("""{"stargazers_count":5}""", etag='W/"abc"')
    assert prev_service.get_stars_count(github_repo) == 5
    etag_file = prev_snapshot.get_raw_dir() / "2-github" / github_repo.user / github_repo.repo_name / "info.etag"
    assert etag_file.read_text() == 'W/"abc"'

    # Current snapshot: the prior ETag is sent, GitHub answers 304, and the value is copied forward.
    curr_service: GithubService = GithubService(curr_snapshot, github_rest_client, prev_snapshot)
    mock_304: Mock = __mock_content("", status_code=304)
    github_rest_client.get_from_url = mock_304
    assert curr_service.get_stars_count(github_repo) == 5
    mock_304.assert_called_once_with("https://api.github.com/repos/John/app", 'W/"abc"')
    curr_raw = curr_snapshot.get_raw_dir() / "2-github" / github_repo.user / github_repo.repo_name / "info.json"
    assert curr_raw.exists()


def test_concurrent_calls_for_the_same_repo_download_once(github_service: GithubService,
                                                          github_rest_client: GithubRestClient,
                                                          github_repo: GithubRepo):
    content: str = """{"Python":145190,"Shell":1154}"""
    github_rest_client.get_from_url = __mock_slow_content(content)
    exp: dict[LanguageName, int] = {LanguageName("Python"): 145190, LanguageName("Shell"): 1154}

    with ThreadPoolExecutor(max_workers=3) as executor:
        futures: list[Future[dict[LanguageName, int]]] = [
            executor.submit(github_service.get_languages, github_repo) for _ in range(3)]
        results: list[dict[LanguageName, int]] = [future.result() for future in futures]

    assert results == [exp, exp, exp]
    github_rest_client.get_from_url.assert_called_once()


def __mock_slow_content(content: str) -> Mock:
    def side_effect(_url: str, _etag: Optional[str] = None) -> Response:
        response: Response = Response()
        response.status_code = 200
        response._content = content.encode("utf-8")
        time.sleep(0.1)
        return response

    return Mock(side_effect=side_effect)


def __issue_history_file(snapshot_dir: SnapshotDir) -> Path:
    return snapshot_dir.get_raw_dir() / "2-github" / "John" / "app" / "issue-history.json"


def __response(content: str, status_code: int) -> Response:
    response: Response = Response()
    response.status_code = status_code
    response._content = content.encode("utf-8")
    return response


def __mock_content(content: str, status_code: int = 200, etag: Optional[str] = None) -> Mock:
    response: Response = Response()
    response.status_code = status_code
    response._content = content.encode("utf-8")
    if etag:
        response.headers["ETag"] = etag
    return Mock(return_value=response)


def __mock_by_url(url_to_content: dict[str, str]) -> Mock:
    def side_effect(url: str, _etag: Optional[str] = None) -> Response:
        response: Response = Response()
        if url in url_to_content:
            response.status_code = 200
            response._content = url_to_content[url].encode("utf-8")
        else:
            response.status_code = 404
            response._content = b""
        return response

    return Mock(side_effect=side_effect)
