import dataclasses
from dataclasses import replace
from datetime import date
from typing import Any, Optional

from anki_addons_dataset.common.data_types import GithubIssueHistory, AddonInfos, AddonInfo, AnkiForumInfo, \
    PostsCount, AddonManifest, SpdxLicense, Topic, DependencyName, LanguageName, URL, GithubReadme, PageLink, \
    PageLinkSection, AddonId, ForkRelation, ForkEvidence, AddonPackage, AddonPackages, AnkiPointVersion, AuthorInfo, \
    AuthorId, GithubRepo, GithubUserName, GithubRepoName, DuplicateRelation, DuplicateEvidence, PackageScan, \
    PackageLicenseSource, AddonLicense, LicenseSource, TopicId
from anki_addons_dataset.exporter.json_addon_info import JsonAddonInfo


__BRANCH_45_NAME: str = f"45-2024-01-15-{'a' * 64}.ankiaddon"
__BRANCH_231000_NAME: str = f"231000-2023-05-15-{'b' * 64}.ankiaddon"


def to_dicts(addon_infos: AddonInfos) -> list[dict[str, Any]]:
    return [dataclasses.asdict(details) for details in JsonAddonInfo.addon_infos_to_json(addon_infos)]


def test_addon_infos_to_json(addon_infos: AddonInfos):
    act_json: list[dict[str, Any]] = to_dicts(addon_infos)
    assert act_json == [{'id': 1188705668,
                         'anki_web': {'addon_page_url': 'https://ankiweb.net/shared/info/1188705668',
                                      'contact_author_url': None,
                                      'ai_declaration_markers': ['chatgpt'],
                                      'description': 'Sample addon description for full text search',
                                      'description_language': None,
                                      'description_language_confidence': None,
                                      'description_html': '<p>Sample addon <b>description</b> for full text search</p>',
                                      'description_pre_wrap': True,
                                      'other_items_count': 2,
                                      'package_size_kb': 230,
                                      'anki_version': '25.09.2~',
                                      'anki_point_version': 250902,
                                      'anki_version_kind': 'tested',
                                      'branches': [{'max_version': '25.09.2+',
                                                    'min_version': '24.04.1',
                                                    'updated': '2023-03-15',
                                                    'min_point_version': 240401,
                                                    'max_point_version': 250902,
                                                    'max_version_kind': 'tested'}],
                                      'dislikes': 0,
                                      'likes': 0,
                                      'links': [],
                                      'title': 'NoteSize',
                                      'rating': 4,
                                      'update_date': '2023-03-15'},
                         'github': {'action_count': 5,
                                    'languages': ['Python', 'Rust'],
                                    'last_commit': '2023-03-15T12:00:00',
                                    'links': [],
                                    'repo': 'app',
                                    'stars': 3,
                                    'tests_count': 7,
                                    'user': 'John',
                                    'license': None,
                                    'fork_count': None,
                                    'open_issues': None,
                                    'size_kb': None,
                                    'topics': [],
                                    'repo_description': None,
                                    'homepage': None,
                                    'archived': None,
                                    'pushed_at': None,
                                    'created_at': None,
                                    'primary_language': None,
                                    'language_bytes': [{'name': 'Python', 'bytes': 5}, {'name': 'Rust', 'bytes': 2}],
                                    'manifest': None, 'manifest_path': None,
                                    'dependencies': [],
                                    'readme': None,
                                    'ai_tooling_markers': ['claude-code', 'cursor'], 'repo_source': None,
                                    'fork_source': None,
                                    'shared_with': [], 'repo_sharing': None,
                                    'release_count': 2,
                                    'latest_release_tag': 'v1.0',
                                    'latest_release_at': '2023-03-01T08:00:00',
                                    'release_downloads': 12,
                                    'releases': [
                                        {'tag_name': 'v1.1-beta', 'name': None,
                                         'published_at': '2023-03-10T09:00:00', 'prerelease': True,
                                         'assets': [{'name': 'note_size.ankiaddon', 'size': 2048,
                                                     'download_count': 3}]},
                                        {'tag_name': 'v1.0', 'name': 'First release',
                                         'published_at': '2023-03-01T08:00:00', 'prerelease': False,
                                         'assets': [{'name': 'note_size.ankiaddon', 'size': 1024,
                                                     'download_count': 9}]}],
                                    'contributor_count': 2,
                                    'contributors': [{'login': 'John', 'contributions': 40},
                                                     {'login': 'Jane', 'contributions': 2}],
                                    'owner_anki_contributions': 12,
                                    'commits_last_year': 4,
                                    'weekly_commits': [0] * 50 + [3, 1],
                                    'has_issues_enabled': True,
                                    'open_issue_count': 2,
                                    'closed_issue_count': 5,
                                    'open_pr_count': 1,
                                    'closed_pr_count': 1,
                                    'merged_pr_count': 3,
                                    'last_issue_closed_at': '2023-03-14T10:00:00',
                                    'median_first_response_hours': 6.5,
                                    'first_response_sample': 4,
                                    'outside_pr_merge_share': 0.5,
                                    'outside_prs_merged': 1,
                                    'outside_prs_decided': 2},
                         'forum': {'anki_forum_url': 'https://forums.ankiweb.net/t/note-size-addon-support/46001',
                                   'topic_slug': 'note-size-addon-support',
                                   'topic_id': 46001,
                                   'last_posted_at': '2023-09-10 12:00:00+00:00',
                                   'posts_count': 42, 'topic_source': 'contact_author',
                                   'created_by': 'author', 'shared_with': []},
                         'ai': {'summary': 'Shows the size of the collection and of individual notes.',
                                'model': 'test-model',
                                'tags': ['statistics']},
                         'author': {'id': 1188705668, 'addon_count': 3},
                         'forked_from': None,
                         'forks': [],
                         'duplicate_of': None,
                         'duplicates': [],
                         'package': None,
                         'license': None
                         }]


def test_addon_infos_to_json_empty_forum(addon_info: AddonInfo):
    forum: Optional[AnkiForumInfo] = None
    addon_info = replace(addon_info, forum=forum)
    addon_infos: AddonInfos = AddonInfos([addon_info])

    act_json: list[dict[str, Any]] = to_dicts(addon_infos)
    assert act_json == [{'id': 1188705668,
                         'anki_web': {'addon_page_url': 'https://ankiweb.net/shared/info/1188705668',
                                      'contact_author_url': None,
                                      'ai_declaration_markers': ['chatgpt'],
                                      'description': 'Sample addon description for full text search',
                                      'description_language': None,
                                      'description_language_confidence': None,
                                      'description_html': '<p>Sample addon <b>description</b> for full text search</p>',
                                      'description_pre_wrap': True,
                                      'other_items_count': 2,
                                      'package_size_kb': 230,
                                      'anki_version': '25.09.2~',
                                      'anki_point_version': 250902,
                                      'anki_version_kind': 'tested',
                                      'branches': [{'max_version': '25.09.2+',
                                                    'min_version': '24.04.1',
                                                    'updated': '2023-03-15',
                                                    'min_point_version': 240401,
                                                    'max_point_version': 250902,
                                                    'max_version_kind': 'tested'}],
                                      'dislikes': 0,
                                      'likes': 0,
                                      'links': [],
                                      'title': 'NoteSize',
                                      'rating': 4,
                                      'update_date': '2023-03-15'},
                         'github': {'action_count': 5,
                                    'languages': ['Python', 'Rust'],
                                    'last_commit': '2023-03-15T12:00:00',
                                    'links': [],
                                    'repo': 'app',
                                    'stars': 3,
                                    'tests_count': 7,
                                    'user': 'John',
                                    'license': None,
                                    'fork_count': None,
                                    'open_issues': None,
                                    'size_kb': None,
                                    'topics': [],
                                    'repo_description': None,
                                    'homepage': None,
                                    'archived': None,
                                    'pushed_at': None,
                                    'created_at': None,
                                    'primary_language': None,
                                    'language_bytes': [{'name': 'Python', 'bytes': 5}, {'name': 'Rust', 'bytes': 2}],
                                    'manifest': None, 'manifest_path': None,
                                    'dependencies': [],
                                    'readme': None,
                                    'ai_tooling_markers': ['claude-code', 'cursor'], 'repo_source': None,
                                    'fork_source': None,
                                    'shared_with': [], 'repo_sharing': None,
                                    'release_count': 2,
                                    'latest_release_tag': 'v1.0',
                                    'latest_release_at': '2023-03-01T08:00:00',
                                    'release_downloads': 12,
                                    'releases': [
                                        {'tag_name': 'v1.1-beta', 'name': None,
                                         'published_at': '2023-03-10T09:00:00', 'prerelease': True,
                                         'assets': [{'name': 'note_size.ankiaddon', 'size': 2048,
                                                     'download_count': 3}]},
                                        {'tag_name': 'v1.0', 'name': 'First release',
                                         'published_at': '2023-03-01T08:00:00', 'prerelease': False,
                                         'assets': [{'name': 'note_size.ankiaddon', 'size': 1024,
                                                     'download_count': 9}]}],
                                    'contributor_count': 2,
                                    'contributors': [{'login': 'John', 'contributions': 40},
                                                     {'login': 'Jane', 'contributions': 2}],
                                    'owner_anki_contributions': 12,
                                    'commits_last_year': 4,
                                    'weekly_commits': [0] * 50 + [3, 1],
                                    'has_issues_enabled': True,
                                    'open_issue_count': 2,
                                    'closed_issue_count': 5,
                                    'open_pr_count': 1,
                                    'closed_pr_count': 1,
                                    'merged_pr_count': 3,
                                    'last_issue_closed_at': '2023-03-14T10:00:00',
                                    'median_first_response_hours': 6.5,
                                    'first_response_sample': 4,
                                    'outside_pr_merge_share': 0.5,
                                    'outside_prs_merged': 1,
                                    'outside_prs_decided': 2},
                         'forum': None,
                         'ai': {'summary': 'Shows the size of the collection and of individual notes.',
                                'model': 'test-model',
                                'tags': ['statistics']},
                         'author': {'id': 1188705668, 'addon_count': 3},
                         'forked_from': None,
                         'forks': [],
                         'duplicate_of': None,
                         'duplicates': [],
                         'package': None, 'license': None}]


def test_addon_infos_to_json_empty_posts_count(addon_info: AddonInfo):
    posts_count: Optional[PostsCount] = None
    addon_info = replace(addon_info, forum=replace(addon_info.forum, posts_count=posts_count))
    addon_infos: AddonInfos = AddonInfos([addon_info])

    act_json: list[dict[str, Any]] = to_dicts(addon_infos)
    assert act_json == [{'id': 1188705668,
                         'anki_web': {'addon_page_url': 'https://ankiweb.net/shared/info/1188705668',
                                      'contact_author_url': None,
                                      'ai_declaration_markers': ['chatgpt'],
                                      'description': 'Sample addon description for full text search',
                                      'description_language': None,
                                      'description_language_confidence': None,
                                      'description_html': '<p>Sample addon <b>description</b> for full text search</p>',
                                      'description_pre_wrap': True,
                                      'other_items_count': 2,
                                      'package_size_kb': 230,
                                      'anki_version': '25.09.2~',
                                      'anki_point_version': 250902,
                                      'anki_version_kind': 'tested',
                                      'branches': [{'max_version': '25.09.2+',
                                                    'min_version': '24.04.1',
                                                    'updated': '2023-03-15',
                                                    'min_point_version': 240401,
                                                    'max_point_version': 250902,
                                                    'max_version_kind': 'tested'}],
                                      'dislikes': 0,
                                      'likes': 0,
                                      'links': [],
                                      'title': 'NoteSize',
                                      'rating': 4,
                                      'update_date': '2023-03-15'},
                         'github': {'action_count': 5,
                                    'languages': ['Python', 'Rust'],
                                    'last_commit': '2023-03-15T12:00:00',
                                    'links': [],
                                    'repo': 'app',
                                    'stars': 3,
                                    'tests_count': 7,
                                    'user': 'John',
                                    'license': None,
                                    'fork_count': None,
                                    'open_issues': None,
                                    'size_kb': None,
                                    'topics': [],
                                    'repo_description': None,
                                    'homepage': None,
                                    'archived': None,
                                    'pushed_at': None,
                                    'created_at': None,
                                    'primary_language': None,
                                    'language_bytes': [{'name': 'Python', 'bytes': 5}, {'name': 'Rust', 'bytes': 2}],
                                    'manifest': None, 'manifest_path': None,
                                    'dependencies': [],
                                    'readme': None,
                                    'ai_tooling_markers': ['claude-code', 'cursor'], 'repo_source': None,
                                    'fork_source': None,
                                    'shared_with': [], 'repo_sharing': None,
                                    'release_count': 2,
                                    'latest_release_tag': 'v1.0',
                                    'latest_release_at': '2023-03-01T08:00:00',
                                    'release_downloads': 12,
                                    'releases': [
                                        {'tag_name': 'v1.1-beta', 'name': None,
                                         'published_at': '2023-03-10T09:00:00', 'prerelease': True,
                                         'assets': [{'name': 'note_size.ankiaddon', 'size': 2048,
                                                     'download_count': 3}]},
                                        {'tag_name': 'v1.0', 'name': 'First release',
                                         'published_at': '2023-03-01T08:00:00', 'prerelease': False,
                                         'assets': [{'name': 'note_size.ankiaddon', 'size': 1024,
                                                     'download_count': 9}]}],
                                    'contributor_count': 2,
                                    'contributors': [{'login': 'John', 'contributions': 40},
                                                     {'login': 'Jane', 'contributions': 2}],
                                    'owner_anki_contributions': 12,
                                    'commits_last_year': 4,
                                    'weekly_commits': [0] * 50 + [3, 1],
                                    'has_issues_enabled': True,
                                    'open_issue_count': 2,
                                    'closed_issue_count': 5,
                                    'open_pr_count': 1,
                                    'closed_pr_count': 1,
                                    'merged_pr_count': 3,
                                    'last_issue_closed_at': '2023-03-14T10:00:00',
                                    'median_first_response_hours': 6.5,
                                    'first_response_sample': 4,
                                    'outside_pr_merge_share': 0.5,
                                    'outside_prs_merged': 1,
                                    'outside_prs_decided': 2},
                         'forum': {'anki_forum_url': 'https://forums.ankiweb.net/t/note-size-addon-support/46001',
                                   'topic_slug': 'note-size-addon-support',
                                   'topic_id': 46001,
                                   'last_posted_at': '2023-09-10 12:00:00+00:00',
                                   'posts_count': None, 'topic_source': 'contact_author',
                                   'created_by': 'author', 'shared_with': []},
                         'ai': {'summary': 'Shows the size of the collection and of individual notes.',
                                'model': 'test-model',
                                'tags': ['statistics']},
                         'author': {'id': 1188705668, 'addon_count': 3},
                         'forked_from': None,
                         'forks': [],
                         'duplicate_of': None,
                         'duplicates': [],
                         'package': None, 'license': None}]


def test_addon_infos_to_json_empty_last_posted_at(addon_info: AddonInfo):
    addon_info = replace(addon_info, forum=replace(addon_info.forum, last_posted_at=None))
    addon_infos: AddonInfos = AddonInfos([addon_info])

    act_json: list[dict[str, Any]] = to_dicts(addon_infos)
    assert act_json[0]['forum'] == {'anki_forum_url': 'https://forums.ankiweb.net/t/note-size-addon-support/46001',
                                    'topic_slug': 'note-size-addon-support',
                                    'topic_id': 46001,
                                    'last_posted_at': None,
                                    'posts_count': 42, 'topic_source': 'contact_author',
                                    'created_by': 'author', 'shared_with': []}


def test_addon_infos_to_json_with_enrichment_fields(addon_info: AddonInfo):
    # Populates every enrichment field so the exported JSON is validated against schema.json with real data.
    assert addon_info.github is not None
    addon_info = replace(addon_info, github=replace(
        addon_info.github,
        license=SpdxLicense("MIT"),
        fork_count=4,
        topics=[Topic("anki")],
        homepage=URL("https://example.com"),
        archived=False,
        language_bytes={LanguageName("Python"): 5, LanguageName("Rust"): 2},
        primary_language=LanguageName("Python"),
        manifest=AddonManifest(package="note_size", name="Note Size", conflicts=["123"],
                               min_point_version=45, max_point_version=-250900,
                               homepage="https://example.com", mod=1678900000),
        dependencies=[DependencyName("requests")],
        readme=GithubReadme("# NoteSize")), page=replace(addon_info.page, links=[
        PageLink(URL("https://forums.ankiweb.net/t/support/1"), PageLinkSection.DESCRIPTION, 2, ["Forum", "Support"]),
        PageLink(URL("https://github.com/u/r/issues"), PageLinkSection.CONTACT_AUTHOR, 1, ["Contact Author"])]))

    act_json: dict[str, Any] = to_dicts(AddonInfos([addon_info]))[0]
    assert act_json["anki_web"]["links"] == [
        {"url": "https://forums.ankiweb.net/t/support/1", "section": "description", "count": 2,
         "texts": ["Forum", "Support"]},
        {"url": "https://github.com/u/r/issues", "section": "contact_author", "count": 1, "texts": ["Contact Author"]}]
    assert act_json["anki_web"]["contact_author_url"] == "https://github.com/u/r/issues"
    github: dict[str, Any] = act_json["github"]
    assert github["license"] == "MIT"
    assert github["topics"] == ["anki"]
    assert github["primary_language"] == "Python"
    assert github["language_bytes"] == [{"name": "Python", "bytes": 5}, {"name": "Rust", "bytes": 2}]
    assert github["manifest"]["package"] == "note_size"
    assert github["manifest"]["min_version"] == "2.1.45"
    assert github["manifest"]["max_version"] == "25.09"
    assert github["manifest"]["max_version_kind"] == "hard"
    assert github["dependencies"] == ["requests"]
    assert github["readme"] == "# NoteSize"


def test_addon_infos_to_json_releases_not_collected(addon_info: AddonInfo):
    assert addon_info.github is not None
    addon_info = replace(addon_info, github=replace(addon_info.github, releases=None))
    github: dict[str, Any] = to_dicts(AddonInfos([addon_info]))[0]["github"]
    assert [github[key] for key in ("release_count", "latest_release_tag", "latest_release_at",
                                    "release_downloads", "releases")] == [None] * 5


def test_addon_infos_to_json_activity_not_collected(addon_info: AddonInfo):
    assert addon_info.github is not None
    addon_info = replace(addon_info, github=replace(addon_info.github, contributors=None, weekly_commits=None))
    github: dict[str, Any] = to_dicts(AddonInfos([addon_info]))[0]["github"]
    assert [github[key] for key in ("contributor_count", "contributors", "commits_last_year",
                                    "weekly_commits")] == [None] * 4


def test_addon_infos_to_json_issue_history_not_collected(addon_info: AddonInfo):
    assert addon_info.github is not None
    addon_info = replace(addon_info, github=replace(addon_info.github, issue_history=None))
    github: dict[str, Any] = to_dicts(AddonInfos([addon_info]))[0]["github"]
    assert [github[key] for key in ("has_issues_enabled", "open_issue_count", "closed_issue_count", "open_pr_count",
                                    "closed_pr_count", "merged_pr_count", "last_issue_closed_at",
                                    "median_first_response_hours", "first_response_sample",
                                    "outside_pr_merge_share", "outside_prs_merged",
                                    "outside_prs_decided")] == [None] * 12


def test_addon_infos_to_json_no_decided_outside_prs(addon_info: AddonInfo):
    assert addon_info.github is not None
    addon_info = replace(addon_info, github=replace(
        addon_info.github, issue_history=GithubIssueHistory(True, 0, 0, 0, 0, 0, None, None, 0, 0, 0)))
    github: dict[str, Any] = to_dicts(AddonInfos([addon_info]))[0]["github"]
    assert github["outside_pr_merge_share"] is None
    assert github["last_issue_closed_at"] is None


def test_addon_infos_to_json_only_prereleases(addon_info: AddonInfo):
    assert addon_info.github is not None
    assert addon_info.github.releases is not None
    addon_info = replace(addon_info, github=replace(addon_info.github, releases=[addon_info.github.releases[0]]))
    github: dict[str, Any] = to_dicts(AddonInfos([addon_info]))[0]["github"]
    assert github["release_count"] == 1
    assert github["latest_release_tag"] is None
    assert github["latest_release_at"] is None
    assert github["release_downloads"] == 3


def test_addon_infos_to_json_one_parent_with_several_forks(addon_info: AddonInfo):
    def addon(addon_id: int, forked_from: Optional[ForkRelation]) -> AddonInfo:
        return replace(addon_info, header=replace(addon_info.header, id=AddonId(addon_id)), forked_from=forked_from)

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([
        addon(10, None),
        addon(20, ForkRelation(AddonId(10), ForkEvidence.GITHUB_FORK)),
        addon(30, ForkRelation(AddonId(10), ForkEvidence.AI))]))
    assert [(item["id"], item["forked_from"], item["forks"]) for item in act_json] == [
        (10, None, [20, 30]),
        (20, {"id": 10, "evidence": "github_fork"}, []),
        (30, {"id": 10, "evidence": "ai"}, [])]


def test_addon_infos_to_json_duplicates(addon_info: AddonInfo):
    def addon(addon_id: int, duplicate_of: Optional[DuplicateRelation]) -> AddonInfo:
        return replace(addon_info, header=replace(addon_info.header, id=AddonId(addon_id)), duplicate_of=duplicate_of)

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([
        addon(10, None),
        addon(20, DuplicateRelation(AddonId(10), DuplicateEvidence.SAME_PACKAGE)),
        addon(30, DuplicateRelation(AddonId(10), DuplicateEvidence.OVERRIDE))]))
    assert [(item["id"], item["duplicate_of"], item["duplicates"]) for item in act_json] == [
        (10, None, [20, 30]),
        (20, {"id": 10, "evidence": "same_package"}, []),
        (30, {"id": 10, "evidence": "override"}, [])]


def test_addon_infos_to_json_shared_repo(addon_info: AddonInfo):
    def addon(addon_id: int, user: str, repo: str, author_id: Optional[int],
              canonical: Optional[tuple[str, str]] = None) -> AddonInfo:
        assert addon_info.github is not None
        author: Optional[AuthorInfo] = AuthorInfo(AuthorId(author_id), []) if author_id is not None else None
        canonical_repo: Optional[GithubRepo] = GithubRepo(GithubUserName(canonical[0]), GithubRepoName(
            canonical[1])) if canonical is not None else None
        return replace(addon_info, header=replace(addon_info.header, id=AddonId(addon_id)), author=author,
                       github=replace(addon_info.github, canonical_repo=canonical_repo,
                                      github_repo=GithubRepo(GithubUserName(user), GithubRepoName(repo))))

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([
        addon(30, "user1", "misc", 1),
        addon(10, "User1", "Misc", 1),
        addon(20, "user1", "misc", 1),
        addon(40, "user1", "other", 1),
        addon(50, "user2", "fork", 2),
        addon(60, "user2", "fork", 3),
        addon(70, "user3", "old", None),
        addon(80, "user3", "old", None),
        addon(90, "oldorg", "renamed", 4, ("NewOrg", "Current")),
        addon(100, "neworg", "current", 4, ("NewOrg", "Current")),
        addon(110, "neworg", "renamed", 4)]))
    assert [(item["id"], item["github"]["shared_with"], item["github"]["repo_sharing"]) for item in act_json] == [
        (30, [10, 20], "same_author"),
        (10, [20, 30], "same_author"),
        (20, [10, 30], "same_author"),
        (40, [], None),
        (50, [60], "cross_author"),
        (60, [50], "cross_author"),
        (70, [80], None),
        (80, [70], None),
        (90, [100], "same_author"),
        (100, [90], "same_author"),
        (110, [], None)]


def test_addon_infos_to_json_shared_topic(addon_info: AddonInfo):
    def addon(addon_id: int, topic_id: Optional[int]) -> AddonInfo:
        assert addon_info.forum is not None
        forum: Optional[AnkiForumInfo] = replace(addon_info.forum, topic_id=TopicId(topic_id)) \
            if topic_id is not None else None
        return replace(addon_info, header=replace(addon_info.header, id=AddonId(addon_id)), forum=forum)

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([
        addon(30, 1), addon(10, 1), addon(20, 1), addon(40, 2), addon(50, None)]))
    assert [(item["id"], item["forum"]["shared_with"] if item["forum"] else None) for item in act_json] == [
        (30, [10, 20]), (10, [20, 30]), (20, [10, 30]), (40, []), (50, None)]


def test_addon_infos_to_json_package_summarizes_the_newest_branch(addon_info: AddonInfo):
    addon_info = replace(addon_info, package=AddonPackages([
        AddonPackage(__BRANCH_45_NAME, AnkiPointVersion(45), date(2024, 1, 15), 10,
                     None, None, 1, 20, 1, 3, ["__init__.py"], {LanguageName("Python"): 20}),
        AddonPackage(__BRANCH_231000_NAME, AnkiPointVersion(231000), date(2023, 5, 15), 100,
                     '{"name": "A"}', "{}", 3, 200, 2, 30, ["__init__.py", "config.json", "manifest.json"],
                     {LanguageName("Python"): 180, LanguageName("JSON"): 20})]))

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([addon_info]))

    assert act_json[0]["package"] == {"file_name": __BRANCH_231000_NAME, "updated": "2023-05-15",
                                      "size_bytes": 100, "file_count": 3, "uncompressed_bytes": 200,
                                      "python_file_count": 2, "python_lines": 30, "primary_language": "Python",
                                      "language_bytes": [{"name": "Python", "bytes": 180},
                                                         {"name": "JSON", "bytes": 20}],
                                      "clamav_signatures": None, "license": None, "license_source": None}


def test_addon_infos_to_json_package_takes_the_scan_of_the_newest_branch(addon_info: AddonInfo):
    addon_info = replace(addon_info, package=AddonPackages([
        AddonPackage(__BRANCH_45_NAME, AnkiPointVersion(45), date(2024, 1, 15), 10,
                     None, None, 1, 20, 1, 3, ["__init__.py"], {}, PackageScan("1.5.4", 28181, ["Eicar-Signature"])),
        AddonPackage(__BRANCH_231000_NAME, AnkiPointVersion(231000), date(2023, 5, 15), 100,
                     None, None, 1, 20, 1, 3, ["__init__.py"], {}, PackageScan("1.5.4", 28181, []))]))

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([addon_info]))

    assert act_json[0]["package"]["clamav_signatures"] == []


def test_addon_infos_to_json_package_takes_the_license_of_the_newest_branch(addon_info: AddonInfo):
    addon_info = replace(addon_info, package=AddonPackages([
        AddonPackage(__BRANCH_45_NAME, AnkiPointVersion(45), date(2024, 1, 15), 10,
                     None, None, 1, 20, 1, 3, ["__init__.py"], {}, None, SpdxLicense("MIT"),
                     PackageLicenseSource.FILE, "LICENSE"),
        AddonPackage(__BRANCH_231000_NAME, AnkiPointVersion(231000), date(2023, 5, 15), 100,
                     None, None, 1, 20, 1, 3, ["__init__.py"], {}, None, SpdxLicense("AGPL-3.0"),
                     PackageLicenseSource.HEADER)]))

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([addon_info]))

    assert (act_json[0]["package"]["license"], act_json[0]["package"]["license_source"]) == ("AGPL-3.0", "header")


def test_addon_infos_to_json_license(addon_info: AddonInfo):
    addon_info = replace(addon_info, license=AddonLicense(SpdxLicense("GPL-3.0"), LicenseSource.PACKAGE_HEADER))

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([addon_info]))

    assert act_json[0]["license"] == {"spdx_id": "GPL-3.0", "source": "package_header"}


def test_addon_infos_to_json_package_without_languages(addon_info: AddonInfo):
    addon_info = replace(addon_info, package=AddonPackages([
        AddonPackage(__BRANCH_45_NAME, AnkiPointVersion(45), date(2024, 1, 15), 10,
                     None, None, 1, 20, 0, 0, ["image.png"], {})]))

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([addon_info]))

    assert act_json[0]["package"]["primary_language"] is None
    assert act_json[0]["package"]["language_bytes"] == []


def test_addon_infos_to_json_package_primary_language_skips_data_formats(addon_info: AddonInfo):
    addon_info = replace(addon_info, package=AddonPackages([
        AddonPackage(__BRANCH_45_NAME, AnkiPointVersion(45), date(2024, 1, 15), 10,
                     None, None, 4, 1000, 1, 3, ["__init__.py", "data.json", "words.csv", "web.js"],
                     {LanguageName("JSON"): 500, LanguageName("CSV"): 300, LanguageName("JavaScript"): 150,
                      LanguageName("Python"): 50})]))

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([addon_info]))

    assert act_json[0]["package"]["primary_language"] == "JavaScript"


def test_addon_infos_to_json_package_with_only_data_formats_has_no_primary_language(addon_info: AddonInfo):
    addon_info = replace(addon_info, package=AddonPackages([
        AddonPackage(__BRANCH_45_NAME, AnkiPointVersion(45), date(2024, 1, 15), 10,
                     None, None, 1, 500, 0, 0, ["data.json"], {LanguageName("JSON"): 500})]))

    act_json: list[dict[str, Any]] = to_dicts(AddonInfos([addon_info]))

    assert act_json[0]["package"]["primary_language"] is None
