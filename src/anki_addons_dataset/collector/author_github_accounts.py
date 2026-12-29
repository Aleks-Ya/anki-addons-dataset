from typing import Optional

from anki_addons_dataset.collector.url_parser import UrlParser
from anki_addons_dataset.common.data_types import AddonInfo, AddonInfos, GithubInfo, GithubRepoId, \
    GithubRepoSource, GithubUserName, URL


class AuthorGithubAccounts:
    def __init__(self, addon_infos: AddonInfos) -> None:
        self.__organization_logins: dict[str, bool] = {}
        for addon_info in addon_infos:
            github: Optional[GithubInfo] = addon_info.github
            if github is not None and github.owner_is_organization is not None:
                for login in [AuthorGithubAccounts.__owner(github), github.github_repo.user]:
                    self.__organization_logins[login.lower()] = github.owner_is_organization

    def accounts(self, groups: list[list[AddonInfo]]) -> list[Optional[GithubUserName]]:
        repo_groups: dict[GithubRepoId, set[int]] = {}
        for index, members in enumerate(groups):
            for member in members:
                if member.github is not None:
                    repo_groups.setdefault(member.github.get_canonical_id(), set()).add(index)
        shared_repos: set[GithubRepoId] = {repo_id for repo_id, indexes in repo_groups.items() if len(indexes) > 1}
        return [self.__account(members, shared_repos) for members in groups]

    def __account(self, members: list[AddonInfo], shared_repos: set[GithubRepoId]) -> Optional[GithubUserName]:
        evidence: list[GithubInfo] = [member.github for member in members
                                      if member.github is not None and self.__is_evidence(member.github, shared_repos)]
        if len({AuthorGithubAccounts.__owner(github).lower() for github in evidence}) != 1:
            return None
        own_logins: set[str] = {login.lower() for github in evidence
                                for login in [AuthorGithubAccounts.__owner(github), github.github_repo.user]}
        organizations: set[str] = {login for login, is_organization in self.__organization_logins.items()
                                   if is_organization}
        if AuthorGithubAccounts.__contact_logins(members) - own_logins - organizations:
            return None
        served: list[GithubInfo] = [github for github in evidence if github.canonical_repo is not None]
        return AuthorGithubAccounts.__owner((served or evidence)[0])

    def __is_evidence(self, github: GithubInfo, shared_repos: set[GithubRepoId]) -> bool:
        return (github.repo_source == GithubRepoSource.CONTACT_AUTHOR
                and self.__is_organization(github) is False
                and github.fork_source is None
                and github.get_canonical_id() not in shared_repos)

    def __is_organization(self, github: GithubInfo) -> Optional[bool]:
        if github.owner_is_organization is not None:
            return github.owner_is_organization
        return self.__organization_logins.get(github.github_repo.user.lower())

    @staticmethod
    def __contact_logins(members: list[AddonInfo]) -> set[str]:
        contact_urls: list[Optional[URL]] = [member.page.contact_author_url for member in members]
        return {link.user.user_name.lower()
                for link in UrlParser.find_github_links([url for url in contact_urls if url is not None])}

    @staticmethod
    def __owner(github: GithubInfo) -> GithubUserName:
        return (github.canonical_repo or github.github_repo).user
