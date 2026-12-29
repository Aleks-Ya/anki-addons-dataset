import dataclasses
import json
import os
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

from anki_addons_dataset.common.data_types import AddonInfo, AddonInfos, AddonHeader, AddonPage, AddonBranch, \
    GithubInfo, GithubLink, GithubUser, GithubRepo, AnkiForumInfo, AddonId, AnkiVersion, HtmlStr, URL, \
    GithubUserName, GithubRepoName, LanguageName, LanguageCode, TopicSlug, TopicId, LastPostedAt, PostsCount, \
    ScriptVersion, AddonRating, UpdateDate, AddonTitle, AddonDescription, AddonManifest, SpdxLicense, Topic, \
    DependencyName, GithubReadme, AiInfo, AiSummary, AiModel, AiTag, AnkiPointVersion, AnkiVersionKind, \
    PageLink, PageLinkSection, GithubRepoSource, AnkiForumTopicSource, AuthorInfo, AuthorId, ForkEvidence, \
    ForkRelation, AddonPackage, AddonPackages, AddonReview, ReviewVote, GithubRelease, GithubReleaseAsset, \
    GithubContributor, GithubIssueHistory, GithubManifestFile, DuplicateRelation, DuplicateEvidence, PackageScan, \
    PackageLicenseSource, AddonLicense, LicenseSource


class JsonHelper:
    __script_version_key: str = "script_version"
    __addon_infos_key: str = "addon_infos"

    @staticmethod
    def write_addon_info_to_file(addon_infos: AddonInfo, file: Path) -> None:
        content_json: str = json.dumps(dataclasses.asdict(addon_infos), indent=2, default=JsonHelper.__date_serializer)
        JsonHelper.__write_atomically(content_json, file)

    @staticmethod
    def write_addon_infos_dump(addon_infos: AddonInfos, script_version: ScriptVersion, file: Path) -> None:
        envelope: dict[str, Any] = {
            JsonHelper.__script_version_key: script_version,
            JsonHelper.__addon_infos_key: [dataclasses.asdict(addon_info) for addon_info in addon_infos],
        }
        content_json: str = json.dumps(envelope, indent=2, default=JsonHelper.__date_serializer)
        JsonHelper.__write_atomically(content_json, file)

    @staticmethod
    def read_addon_infos_dump(file: Path) -> tuple[ScriptVersion, AddonInfos]:
        envelope: dict[str, Any] = json.loads(file.read_text())
        script_version: ScriptVersion = ScriptVersion(envelope[JsonHelper.__script_version_key])
        addon_infos: AddonInfos = AddonInfos(
            [JsonHelper.__addon_info_from_dict(item) for item in envelope[JsonHelper.__addon_infos_key]])
        return script_version, addon_infos

    @staticmethod
    def __addon_info_from_dict(data: dict[str, Any]) -> AddonInfo:
        return AddonInfo(
            header=JsonHelper.__addon_header_from_dict(data["header"]),
            page=JsonHelper.__addon_page_from_dict(data["page"], data["github"]),
            github=JsonHelper.__github_info_from_dict(data["github"]),
            forum=JsonHelper.__anki_forum_info_from_dict(data["forum"]),
            ai=JsonHelper.__ai_info_from_dict(data.get("ai")),  # get(): dumps written before the 'ai' step have none
            author=JsonHelper.__author_info_from_dict(data.get("author")),
            forked_from=JsonHelper.__fork_relation_from_dict(data["forked_from"]) if data.get("forked_from") else None,
            package=JsonHelper.__packages_from_dict(data.get("package")),
            duplicate_of=DuplicateRelation(AddonId(data["duplicate_of"]["addon_id"]),
                                           DuplicateEvidence(data["duplicate_of"]["evidence"]))
            if data.get("duplicate_of") else None,
            license=AddonLicense(SpdxLicense(data["license"]["spdx_id"]), LicenseSource(data["license"]["source"]))
            if data.get("license") else None,
        )

    @staticmethod
    def __packages_from_dict(data: Optional[dict[str, Any]]) -> Optional[AddonPackages]:
        if data is None:
            return None
        return AddonPackages([JsonHelper.__package_from_dict(branch) for branch in data["branches"]])

    @staticmethod
    def __package_from_dict(data: dict[str, Any]) -> AddonPackage:
        return AddonPackage(
            file_name=data["file_name"],
            min_point_version=AnkiPointVersion(data["min_point_version"]),
            updated=date.fromisoformat(data["updated"]),
            size_bytes=data["size_bytes"],
            manifest_json=data["manifest_json"],
            config_json=data["config_json"],
            file_count=data["file_count"],
            uncompressed_bytes=data["uncompressed_bytes"],
            python_file_count=data["python_file_count"],
            python_lines=data["python_lines"],
            files=data["files"],
            language_bytes=data.get("language_bytes", {}),
            scan=PackageScan(data["scan"]["engine"], data["scan"]["database_version"], data["scan"]["signatures"])
            if data.get("scan") else None,
            license=SpdxLicense(data["license"]) if data.get("license") else None,
            license_source=PackageLicenseSource(data["license_source"]) if data.get("license_source") else None,
            license_file=data.get("license_file"),
        )

    @staticmethod
    def __fork_relation_from_dict(data: dict[str, Any]) -> ForkRelation:
        return ForkRelation(addon_id=AddonId(data["addon_id"]), evidence=ForkEvidence(data["evidence"]))

    @staticmethod
    def __ai_info_from_dict(data: Optional[dict[str, Any]]) -> Optional[AiInfo]:
        if data is None:
            return None
        summary: Optional[str] = data.get("summary")
        model: Optional[str] = data.get("model")
        tags: Optional[list[str]] = data.get("tags")
        fork_of: Optional[int] = data.get("fork_of")
        return AiInfo(
            summary=AiSummary(summary) if summary is not None else None,
            model=AiModel(model) if model is not None else None,
            tags=[AiTag(tag) for tag in tags] if tags is not None else None,
            fork_of=AddonId(fork_of) if fork_of is not None else None,
        )

    @staticmethod
    def __author_info_from_dict(data: Optional[dict[str, Any]]) -> Optional[AuthorInfo]:
        if data is None:
            return None
        return AuthorInfo(
            author_id=AuthorId(data["author_id"]),
            addon_ids=[AddonId(addon_id) for addon_id in data["addon_ids"]],
            anki_contributions=data.get("anki_contributions"),
            github_account=GithubUserName(data["github_account"]) if data.get("github_account") is not None else None,
        )

    @staticmethod
    def __addon_header_from_dict(data: dict[str, Any]) -> AddonHeader:
        return AddonHeader(
            id=AddonId(data["id"]),
            title=AddonTitle(data["title"]),
            addon_page_url=URL(data["addon_page_url"]),
            rating=AddonRating(data["rating"]),
            update_date=UpdateDate(date.fromisoformat(data["update_date"])),
            anki_version=AnkiVersion(data["anki_version"]),
            anki_point_version=JsonHelper.__point_version(data.get("anki_point_version")),
            anki_version_kind=AnkiVersionKind(data.get("anki_version_kind", AnkiVersionKind.UNKNOWN)),
        )

    @staticmethod
    def __addon_page_from_dict(data: dict[str, Any], legacy_github: Optional[dict[str, Any]]) -> AddonPage:
        return AddonPage(
            content=HtmlStr(data["content"]),
            like_number=data["like_number"],
            dislike_number=data["dislike_number"],
            branches=[JsonHelper.__addon_branch_from_dict(branch) for branch in data["branches"]],
            links=[JsonHelper.__page_link_from_dict(link) for link in data["links"]],
            description=AddonDescription(data.get("description", "")),
            ai_declaration_markers=list(data.get("ai_declaration_markers", [])),
            description_language=LanguageCode(data["description_language"])
            if data.get("description_language") is not None else None,
            description_language_confidence=data.get("description_language_confidence"),
            description_html=HtmlStr(data["description_html"])
            if data.get("description_html") is not None else None,
            description_pre_wrap=bool(data.get("description_pre_wrap", False)),
            other_items_count=data.get("other_items_count"),
            package_size_kb=data.get("package_size_kb"),
            reviews=[JsonHelper.__addon_review_from_dict(review) for review in data.get("reviews", [])],
            github_links=[JsonHelper.__github_link_from_dict(link) for link in
                          data.get("github_links", (legacy_github or {}).get("github_links", []))],
        )

    @staticmethod
    def __page_link_from_dict(data: dict[str, Any]) -> PageLink:
        return PageLink(
            url=URL(data["url"]),
            section=PageLinkSection(data["section"]),
            count=data["count"],
            texts=list(data["texts"]),
        )

    @staticmethod
    def __addon_review_from_dict(data: dict[str, Any]) -> AddonReview:
        return AddonReview(
            vote=ReviewVote(data["vote"]),
            date=date.fromisoformat(data["date"]),
            text=data["text"],
            author_reply=data["author_reply"],
        )

    @staticmethod
    def __addon_branch_from_dict(data: dict[str, Any]) -> AddonBranch:
        max_anki_version: Optional[str] = data["max_anki_version"]
        return AddonBranch(
            min_anki_version=AnkiVersion(data["min_anki_version"]),
            max_anki_version=AnkiVersion(max_anki_version) if max_anki_version is not None else None,
            updated=date.fromisoformat(data["updated"]),
            min_point_version=JsonHelper.__point_version(data.get("min_point_version")),
            max_point_version=JsonHelper.__point_version(data.get("max_point_version")),
            max_version_kind=AnkiVersionKind(data.get("max_version_kind", AnkiVersionKind.UNKNOWN)),
        )

    @staticmethod
    def __point_version(value: Optional[int]) -> Optional[AnkiPointVersion]:
        return AnkiPointVersion(value) if value is not None else None

    @staticmethod
    def __github_info_from_dict(data: Optional[dict[str, Any]]) -> Optional[GithubInfo]:
        if data is None or data["github_repo"] is None:
            return None
        last_commit: Optional[str] = data["last_commit"]
        homepage: Optional[str] = data.get("homepage")
        primary_language: Optional[str] = data.get("primary_language")
        license_str: Optional[str] = data.get("license")
        readme: Optional[str] = data.get("readme")
        repo_source: Optional[str] = data.get("repo_source")
        return GithubInfo(
            github_repo=JsonHelper.__required_github_repo_from_dict(data["github_repo"]),
            stars=data["stars"],
            last_commit=datetime.fromisoformat(last_commit) if last_commit is not None else None,
            action_count=data["action_count"],
            tests_count=data["tests_count"],
            license=SpdxLicense(license_str) if license_str is not None else None,
            fork_count=data.get("fork_count", data.get("forks")),
            open_issues=data.get("open_issues"),
            size_kb=data.get("size_kb"),
            topics=[Topic(topic) for topic in data.get("topics", [])],
            repo_description=data.get("repo_description"),
            homepage=URL(homepage) if homepage is not None else None,
            archived=data.get("archived"),
            pushed_at=JsonHelper.__parse_datetime(data.get("pushed_at")),
            created_at=JsonHelper.__parse_datetime(data.get("created_at")),
            primary_language=LanguageName(primary_language) if primary_language is not None else None,
            language_bytes={LanguageName(name): count for name, count in data.get("language_bytes", {}).items()},
            manifest=JsonHelper.__manifest_from_dict(data.get("manifest")),
            manifest_path=data.get("manifest_path"),
            manifest_files=[GithubManifestFile(manifest_file["path"],
                                               JsonHelper.__manifest_from_dict(manifest_file["manifest"]),
                                               list(manifest_file["files"]))
                            for manifest_file in data.get("manifest_files", [])],
            dependencies=[DependencyName(dependency) for dependency in data.get("dependencies", [])],
            readme=GithubReadme(readme) if readme is not None else None,
            ai_tooling_markers=list(data.get("ai_tooling_markers", [])),
            repo_source=GithubRepoSource(repo_source) if repo_source is not None else None,
            fork_source=JsonHelper.__github_repo_from_dict(data.get("fork_source")),
            canonical_repo=JsonHelper.__github_repo_from_dict(data.get("canonical_repo")),
            releases=[JsonHelper.__github_release_from_dict(release) for release in data["releases"]]
            if data.get("releases") is not None else None,
            contributors=[GithubContributor(GithubUserName(contributor["login"]), contributor["contributions"])
                          for contributor in data["contributors"]]
            if data.get("contributors") is not None else None,
            weekly_commits=list(data["weekly_commits"]) if data.get("weekly_commits") is not None else None,
            issue_history=JsonHelper.__issue_history_from_dict(data.get("issue_history")),
            owner_anki_contributions=data.get("owner_anki_contributions"),
            owner_is_organization=data.get("owner_is_organization"),
        )

    @staticmethod
    def __issue_history_from_dict(data: Optional[dict[str, Any]]) -> Optional[GithubIssueHistory]:
        if data is None:
            return None
        return GithubIssueHistory(**{**data, "last_issue_closed_at": JsonHelper.__parse_datetime(
            data["last_issue_closed_at"])})

    @staticmethod
    def __github_release_from_dict(data: dict[str, Any]) -> GithubRelease:
        return GithubRelease(
            tag_name=data["tag_name"],
            name=data.get("name"),
            published_at=JsonHelper.__parse_datetime(data.get("published_at")),
            prerelease=data["prerelease"],
            assets=[GithubReleaseAsset(asset["name"], asset["size"], asset["download_count"])
                    for asset in data["assets"]],
        )

    @staticmethod
    def __manifest_from_dict(data: Optional[dict[str, Any]]) -> Optional[AddonManifest]:
        if data is None:
            return None
        return AddonManifest(
            package=data.get("package"),
            name=data.get("name"),
            conflicts=list(data.get("conflicts", [])),
            min_point_version=JsonHelper.__point_version(data.get("min_point_version")),
            max_point_version=JsonHelper.__point_version(data.get("max_point_version")),
            homepage=URL(data["homepage"]) if data.get("homepage") is not None else None,
            mod=data.get("mod"),
        )

    @staticmethod
    def __parse_datetime(value: Optional[str]) -> Optional[datetime]:
        return datetime.fromisoformat(value) if value is not None else None

    @staticmethod
    def __github_link_from_dict(data: dict[str, Any]) -> GithubLink:
        return GithubLink(
            url=URL(data["url"]),
            user=GithubUser(user_name=GithubUserName(data["user"]["user_name"])),
            repo=JsonHelper.__github_repo_from_dict(data["repo"]),
        )

    @staticmethod
    def __github_repo_from_dict(data: Optional[dict[str, Any]]) -> Optional[GithubRepo]:
        if data is None:
            return None
        return JsonHelper.__required_github_repo_from_dict(data)

    @staticmethod
    def __required_github_repo_from_dict(data: dict[str, Any]) -> GithubRepo:
        return GithubRepo(user=GithubUserName(data["user"]), repo_name=GithubRepoName(data["repo_name"]))

    @staticmethod
    def __anki_forum_info_from_dict(data: Optional[dict[str, Any]]) -> Optional[AnkiForumInfo]:
        if data is None:
            return None
        last_posted_at: Optional[str] = data["last_posted_at"]
        posts_count: Optional[int] = data["posts_count"]
        return AnkiForumInfo(
            anki_forum_url=URL(data["anki_forum_url"]),
            topic_slug=TopicSlug(data["topic_slug"]),
            topic_id=TopicId(data["topic_id"]),
            last_posted_at=LastPostedAt(datetime.fromisoformat(last_posted_at)) if last_posted_at is not None else None,
            posts_count=PostsCount(posts_count) if posts_count is not None else None,
            topic_source=AnkiForumTopicSource(data["topic_source"]),
            created_by=data.get("created_by"),
        )

    @staticmethod
    def write_dict_to_file(content: dict[str, Any], file: Path) -> None:
        content_json: str = json.dumps(content, indent=2, default=JsonHelper.__date_serializer)
        JsonHelper.__write_atomically(content_json, file)

    @staticmethod
    def write_content_to_file(content: str, file: Path) -> None:
        JsonHelper.write_dict_to_file(json.loads(content), file)

    @staticmethod
    def __write_atomically(content: str, file: Path) -> None:
        file.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temp_path = tempfile.mkstemp(dir=file.parent, prefix=f"{file.name}.", suffix=".tmp")
        try:
            with os.fdopen(descriptor, "w") as temp_file:
                temp_file.write(content)
            os.replace(temp_path, file)
        except BaseException:
            Path(temp_path).unlink(missing_ok=True)
            raise

    @staticmethod
    def __date_serializer(obj: object):
        if isinstance(obj, date):
            return obj.isoformat()
        raise TypeError(f"Type {type(obj)} not serializable")
