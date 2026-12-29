from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from anki_addons_dataset.common.anki_version import AnkiVersionCodec
from anki_addons_dataset.common.data_types import AddonInfos, AddonInfo, AddonDescription, GithubInfo, AddonManifest, \
    HtmlStr, AddonId, AddonPackage, GithubRelease, GithubContributor, GithubIssueHistory, AiTag, \
    TopicId


@dataclass
class Link:
    url: str
    user: Optional[str]
    repo: Optional[str]


@dataclass
class AnkiWebLink:
    url: str
    section: str
    count: int
    texts: list[str]


@dataclass
class LanguageBytes:
    name: str
    bytes: int


@dataclass
class Manifest:
    package: Optional[str]
    name: Optional[str]
    conflicts: list[str]
    min_point_version: Optional[int]
    max_point_version: Optional[int]
    homepage: Optional[str]
    mod: Optional[int]
    min_version: Optional[str]
    max_version: Optional[str]
    max_version_kind: str


@dataclass
class ReleaseAsset:
    name: str
    size: int
    download_count: int


@dataclass
class Release:
    tag_name: str
    name: Optional[str]
    published_at: Optional[str]
    prerelease: bool
    assets: list[ReleaseAsset]


@dataclass
class Contributor:
    login: str
    contributions: int


@dataclass
class GitHub:
    user: Optional[str]
    repo: Optional[str]
    languages: list[str]
    stars: int
    last_commit: Optional[str]
    links: list[Link]
    action_count: Optional[int]
    tests_count: Optional[int]
    license: Optional[str]
    fork_count: Optional[int]
    open_issues: Optional[int]
    size_kb: Optional[int]
    topics: list[str]
    repo_description: Optional[str]
    homepage: Optional[str]
    archived: Optional[bool]
    pushed_at: Optional[str]
    created_at: Optional[str]
    primary_language: Optional[str]
    language_bytes: list[LanguageBytes]
    manifest: Optional[Manifest]
    manifest_path: Optional[str]
    dependencies: list[str]
    readme: Optional[str]
    ai_tooling_markers: list[str]
    repo_source: Optional[str]
    fork_source: Optional[str]
    shared_with: list[int]
    repo_sharing: Optional[str]
    release_count: Optional[int]
    latest_release_tag: Optional[str]
    latest_release_at: Optional[str]
    release_downloads: Optional[int]
    releases: Optional[list[Release]]
    contributor_count: Optional[int]
    contributors: Optional[list[Contributor]]
    owner_anki_contributions: Optional[int]
    commits_last_year: Optional[int]
    weekly_commits: Optional[list[int]]
    has_issues_enabled: Optional[bool]
    open_issue_count: Optional[int]
    closed_issue_count: Optional[int]
    open_pr_count: Optional[int]
    closed_pr_count: Optional[int]
    merged_pr_count: Optional[int]
    last_issue_closed_at: Optional[str]
    median_first_response_hours: Optional[float]
    first_response_sample: Optional[int]
    outside_pr_merge_share: Optional[float]
    outside_prs_merged: Optional[int]
    outside_prs_decided: Optional[int]


@dataclass
class Forum:
    anki_forum_url: Optional[str]
    topic_slug: Optional[str]
    topic_id: Optional[int]
    last_posted_at: Optional[str]
    posts_count: Optional[int]
    topic_source: Optional[str]
    created_by: Optional[str]
    shared_with: list[int]


@dataclass
class Ai:
    summary: Optional[str]
    model: Optional[str]
    tags: Optional[list[AiTag]]


@dataclass
class Author:
    id: int
    addon_count: int


@dataclass
class ForkedFrom:
    id: int
    evidence: str


@dataclass
class DuplicateOf:
    id: int
    evidence: str


@dataclass
class License:
    spdx_id: str
    source: str


@dataclass
class Branch:
    min_version: Optional[str]
    max_version: Optional[str]
    updated: Optional[str]
    min_point_version: Optional[int]
    max_point_version: Optional[int]
    max_version_kind: str


@dataclass
class AnkiWeb:
    title: str
    addon_page_url: str
    contact_author_url: Optional[str]
    description: AddonDescription
    rating: int
    update_date: str
    anki_version: str
    anki_point_version: Optional[int]
    anki_version_kind: str
    branches: list[Branch]
    links: list[AnkiWebLink]
    likes: int
    dislikes: int
    ai_declaration_markers: list[str]
    description_language: Optional[str]
    description_language_confidence: Optional[float]
    description_html: Optional[HtmlStr]
    description_pre_wrap: bool
    other_items_count: Optional[int]
    package_size_kb: Optional[int]


@dataclass
class Package:
    file_name: str
    updated: str
    size_bytes: int
    file_count: int
    uncompressed_bytes: int
    python_file_count: int
    python_lines: int
    primary_language: Optional[str]
    language_bytes: list[LanguageBytes]
    clamav_signatures: Optional[list[str]]
    license: Optional[str]
    license_source: Optional[str]


@dataclass
class Details:
    id: int
    anki_web: AnkiWeb
    github: Optional[GitHub]
    forum: Optional[Forum]
    ai: Optional[Ai]
    author: Optional[Author]
    forked_from: Optional[ForkedFrom]
    forks: list[int]
    duplicate_of: Optional[DuplicateOf]
    duplicates: list[int]
    package: Optional[Package]
    license: Optional[License]


class JsonAddonInfo:
    __data_languages: frozenset[str] = frozenset({
        "ApacheConf", "CSV", "Git Attributes", "Git Config", "Ignore List", "JSON", "MHTML",
        "Protocol Buffer Text Format", "TSV", "XML", "YAML"})

    @staticmethod
    def addon_infos_to_json(addon_infos: AddonInfos) -> list[Details]:
        json_list: list[Details] = []
        forks: dict[AddonId, list[int]] = JsonAddonInfo.__forks(addon_infos)
        duplicates: dict[AddonId, list[int]] = JsonAddonInfo.__duplicates(addon_infos)
        repo_addons: dict[str, list[AddonInfo]] = JsonAddonInfo.__repo_addons(addon_infos)
        topic_addons: dict[TopicId, list[int]] = JsonAddonInfo.__topic_addons(addon_infos)
        for addon in addon_infos:
            github: Optional[GitHub] = JsonAddonInfo.__github(addon, repo_addons)
            forum: Optional[Forum] = JsonAddonInfo.__forum(addon, topic_addons)
            branches: list[Branch] = JsonAddonInfo.__branches(addon)
            anki_web: AnkiWeb = AnkiWeb(addon.header.title, addon.header.addon_page_url,
                                        addon.page.contact_author_url, addon.page.description, addon.header.rating,
                                        addon.header.update_date.isoformat(), addon.header.anki_version,
                                        addon.header.anki_point_version, str(addon.header.anki_version_kind), branches,
                                        JsonAddonInfo.__anki_web_links(addon), addon.page.like_number,
                                        addon.page.dislike_number,
                                        list(addon.page.ai_declaration_markers), addon.page.description_language,
                                        addon.page.description_language_confidence, addon.page.description_html,
                                        addon.page.description_pre_wrap, addon.page.other_items_count,
                                        addon.page.package_size_kb)
            forked_from: Optional[ForkedFrom] = \
                ForkedFrom(addon.forked_from.addon_id, str(addon.forked_from.evidence)) \
                if addon.forked_from is not None else None
            duplicate_of: Optional[DuplicateOf] = \
                DuplicateOf(addon.duplicate_of.addon_id, str(addon.duplicate_of.evidence)) \
                if addon.duplicate_of is not None else None
            json_obj: Details = Details(addon.header.id, anki_web, github, forum, JsonAddonInfo.__ai(addon),
                                        JsonAddonInfo.__author(addon), forked_from, forks.get(addon.header.id, []),
                                        duplicate_of, duplicates.get(addon.header.id, []),
                                        JsonAddonInfo.__package(addon),
                                        License(addon.license.spdx_id, str(addon.license.source))
                                        if addon.license is not None else None)
            json_list.append(json_obj)
        return json_list

    @staticmethod
    def __forks(addon_infos: AddonInfos) -> dict[AddonId, list[int]]:
        forks: dict[AddonId, list[int]] = {}
        for addon in sorted(addon_infos, key=lambda addon_info: addon_info.header.id):
            if addon.forked_from is not None:
                forks.setdefault(addon.forked_from.addon_id, []).append(addon.header.id)
        return forks

    @staticmethod
    def __duplicates(addon_infos: AddonInfos) -> dict[AddonId, list[int]]:
        duplicates: dict[AddonId, list[int]] = {}
        for addon in sorted(addon_infos, key=lambda addon_info: addon_info.header.id):
            if addon.duplicate_of is not None:
                duplicates.setdefault(addon.duplicate_of.addon_id, []).append(addon.header.id)
        return duplicates

    @staticmethod
    def __repo_addons(addon_infos: AddonInfos) -> dict[str, list[AddonInfo]]:
        repo_addons: dict[str, list[AddonInfo]] = {}
        for addon in sorted(addon_infos, key=lambda addon_info: addon_info.header.id):
            if addon.github is not None:
                repo_addons.setdefault(addon.github.get_canonical_id(), []).append(addon)
        return repo_addons

    @staticmethod
    def __topic_addons(addon_infos: AddonInfos) -> dict[TopicId, list[int]]:
        topic_addons: dict[TopicId, list[int]] = {}
        for addon in sorted(addon_infos, key=lambda addon_info: addon_info.header.id):
            if addon.forum is not None:
                topic_addons.setdefault(addon.forum.topic_id, []).append(addon.header.id)
        return topic_addons

    @staticmethod
    def __repo_sharing(addons: list[AddonInfo]) -> Optional[str]:
        author_ids: set[Optional[int]] = {addon.author.author_id if addon.author else None for addon in addons}
        if len(addons) < 2 or None in author_ids:
            return None
        return "same_author" if len(author_ids) == 1 else "cross_author"

    @staticmethod
    def __package(addon: AddonInfo) -> Optional[Package]:
        if addon.package is None:
            return None
        newest: AddonPackage = max(addon.package.branches, key=lambda branch: branch.min_point_version)
        language_bytes: list[LanguageBytes] = [LanguageBytes(name, count)
                                               for name, count in newest.language_bytes.items()]
        return Package(newest.file_name, newest.updated.isoformat(), newest.size_bytes, newest.file_count,
                       newest.uncompressed_bytes, newest.python_file_count, newest.python_lines,
                       JsonAddonInfo.__primary_language(language_bytes), language_bytes,
                       newest.scan.signatures if newest.scan is not None else None, newest.license,
                       str(newest.license_source) if newest.license_source is not None else None)

    @staticmethod
    def __primary_language(language_bytes: list[LanguageBytes]) -> Optional[str]:
        return next((language.name for language in language_bytes
                     if language.name not in JsonAddonInfo.__data_languages), None)

    @staticmethod
    def __anki_web_links(addon: AddonInfo) -> list[AnkiWebLink]:
        return [AnkiWebLink(link.url, str(link.section), link.count, list(link.texts)) for link in addon.page.links]

    @staticmethod
    def __github(addon: AddonInfo, repo_addons: dict[str, list[AddonInfo]]) -> Optional[GitHub]:
        if not addon.github:
            return None
        github: GithubInfo = addon.github
        sharing_addons: list[AddonInfo] = repo_addons[github.get_canonical_id()]
        user: str = github.github_repo.user
        repo_str: str = github.github_repo.repo_name
        links: list[Link] = [Link(link.url, link.user.user_name, link.repo.repo_name if link.repo else None)
                             for link in addon.page.github_links]
        last_commit_str: Optional[str] = github.last_commit.isoformat() if github.last_commit else None
        pushed_at_str: Optional[str] = github.pushed_at.isoformat() if github.pushed_at else None
        created_at_str: Optional[str] = github.created_at.isoformat() if github.created_at else None
        manifest: Optional[Manifest] = JsonAddonInfo.__manifest(github.manifest)
        language_bytes: list[LanguageBytes] = [LanguageBytes(name, count)
                                               for name, count in github.language_bytes.items()]
        releases: Optional[list[GithubRelease]] = github.releases
        latest_release: Optional[GithubRelease] = JsonAddonInfo.__latest_release(releases)
        return GitHub(user, repo_str, list(github.language_bytes), github.stars, last_commit_str, links,
                      github.action_count,
                      github.tests_count, github.license, github.fork_count, github.open_issues, github.size_kb,
                      list(github.topics), github.repo_description, github.homepage, github.archived, pushed_at_str,
                      created_at_str, github.primary_language, language_bytes, manifest, github.manifest_path,
                      list(github.dependencies), github.readme, list(github.ai_tooling_markers),
                      str(github.repo_source) if github.repo_source else None,
                      github.fork_source.get_id() if github.fork_source else None,
                      [other.header.id for other in sharing_addons if other.header.id != addon.header.id],
                      JsonAddonInfo.__repo_sharing(sharing_addons),
                      JsonAddonInfo.__optional_len(releases),
                      latest_release.tag_name if latest_release else None,
                      JsonAddonInfo.__published_at(latest_release),
                      JsonAddonInfo.__release_downloads(releases),
                      JsonAddonInfo.__releases(releases),
                      JsonAddonInfo.__optional_len(github.contributors),
                      JsonAddonInfo.__contributors(github.contributors),
                      github.owner_anki_contributions,
                      sum(github.weekly_commits) if github.weekly_commits is not None else None,
                      github.weekly_commits,
                      *JsonAddonInfo.__issue_history_fields(github.issue_history))

    @staticmethod
    def __issue_history_fields(history: Optional[GithubIssueHistory]) -> tuple[Any, ...]:
        if history is None:
            return (None,) * 12
        closed_at: Optional[datetime] = history.last_issue_closed_at
        merge_share: Optional[float] = history.outside_prs_merged / history.outside_prs_decided \
            if history.outside_prs_decided else None
        return (history.has_issues_enabled, history.open_issue_count, history.closed_issue_count,
                history.open_pr_count, history.closed_pr_count, history.merged_pr_count,
                closed_at.isoformat() if closed_at else None, history.median_first_response_hours,
                history.first_response_sample, merge_share, history.outside_prs_merged,
                history.outside_prs_decided)

    @staticmethod
    def __optional_len(items: Optional[list[Any]]) -> Optional[int]:
        return len(items) if items is not None else None

    @staticmethod
    def __published_at(release: Optional[GithubRelease]) -> Optional[str]:
        return release.published_at.isoformat() if release and release.published_at else None

    @staticmethod
    def __release_downloads(releases: Optional[list[GithubRelease]]) -> Optional[int]:
        if releases is None:
            return None
        return sum(asset.download_count for release in releases for asset in release.assets)

    @staticmethod
    def __contributors(contributors: Optional[list[GithubContributor]]) -> Optional[list[Contributor]]:
        if contributors is None:
            return None
        return [Contributor(contributor.login, contributor.contributions) for contributor in contributors]

    @staticmethod
    def __latest_release(releases: Optional[list[GithubRelease]]) -> Optional[GithubRelease]:
        stable: list[tuple[datetime, GithubRelease]] = [
            (release.published_at, release) for release in releases or []
            if not release.prerelease and release.published_at is not None]
        return max(stable, key=lambda pair: pair[0])[1] if stable else None

    @staticmethod
    def __releases(releases: Optional[list[GithubRelease]]) -> Optional[list[Release]]:
        if releases is None:
            return None
        return [Release(release.tag_name, release.name,
                        release.published_at.isoformat() if release.published_at else None, release.prerelease,
                        [ReleaseAsset(asset.name, asset.size, asset.download_count) for asset in release.assets])
                for release in releases]

    @staticmethod
    def __manifest(manifest: Optional[AddonManifest]) -> Optional[Manifest]:
        if manifest is None:
            return None
        min_version: Optional[str] = AnkiVersionCodec.to_str(manifest.min_point_version) \
            if manifest.min_point_version is not None and manifest.min_point_version > 0 else None
        max_point_version, max_version_kind = AnkiVersionCodec.from_manifest_max(manifest.max_point_version)
        max_version: Optional[str] = AnkiVersionCodec.to_str(max_point_version) if max_point_version else None
        return Manifest(manifest.package, manifest.name, list(manifest.conflicts), manifest.min_point_version,
                        manifest.max_point_version, manifest.homepage, manifest.mod, min_version, max_version,
                        str(max_version_kind))

    @staticmethod
    def __forum(addon: AddonInfo, topic_addons: dict[TopicId, list[int]]) -> Optional[Forum]:
        if not addon or not addon.forum:
            return None
        anki_forum_url: Optional[str] = addon.forum.anki_forum_url
        slug: Optional[str] = addon.forum.topic_slug
        topic_id: Optional[int] = addon.forum.topic_id
        last_posted_at: Optional[str] = str(addon.forum.last_posted_at) if addon.forum.last_posted_at else None
        posts_count: Optional[int] = addon.forum.posts_count
        topic_source: Optional[str] = str(addon.forum.topic_source)
        return Forum(anki_forum_url, slug, topic_id, last_posted_at, posts_count, topic_source,
                     addon.forum.created_by,
                     [other for other in topic_addons[addon.forum.topic_id] if other != addon.header.id])

    @staticmethod
    def __ai(addon: AddonInfo) -> Optional[Ai]:
        if not addon.ai:
            return None
        return Ai(addon.ai.summary, addon.ai.model, addon.ai.tags)

    @staticmethod
    def __author(addon: AddonInfo) -> Optional[Author]:
        if not addon.author:
            return None
        return Author(addon.author.author_id, len(addon.author.addon_ids))

    @staticmethod
    def __branches(addon: AddonInfo) -> list[Branch]:
        return [Branch(branch.min_anki_version, branch.max_anki_version, str(branch.updated), branch.min_point_version,
                       branch.max_point_version, str(branch.max_version_kind))
                for branch in addon.page.branches]
