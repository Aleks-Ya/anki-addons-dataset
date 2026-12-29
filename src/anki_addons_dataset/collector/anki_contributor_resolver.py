import copy
from typing import Optional

from anki_addons_dataset.common.data_types import AddonInfo, AddonInfos, AuthorId, GithubInfo, GithubUserName


class AnkiContributorResolver:
    @staticmethod
    def resolve(addon_infos: AddonInfos, contributions: Optional[dict[GithubUserName, int]]) -> AddonInfos:
        if contributions is None:
            return addon_infos
        with_github: list[AddonInfo] = [AnkiContributorResolver.__with_github(addon_info, contributions)
                                        for addon_info in addon_infos]
        group_contributions: dict[AuthorId, int] = {}
        for addon_info in with_github:
            if addon_info.author is None or addon_info.github is None:
                continue
            owner_contributions: int = addon_info.github.owner_anki_contributions or 0
            author_id: AuthorId = addon_info.author.author_id
            group_contributions[author_id] = max(group_contributions.get(author_id, 0), owner_contributions)
        return AddonInfos([AnkiContributorResolver.__with_author(addon_info, group_contributions)
                           for addon_info in with_github])

    @staticmethod
    def __with_github(addon_info: AddonInfo, contributions: dict[GithubUserName, int]) -> AddonInfo:
        github: Optional[GithubInfo] = addon_info.github
        if github is None:
            return addon_info
        owner: str = (github.canonical_repo or github.github_repo).user.lower()
        return copy.replace(addon_info, github=copy.replace(
            github, owner_anki_contributions=contributions.get(GithubUserName(owner), 0)))

    @staticmethod
    def __with_author(addon_info: AddonInfo, group_contributions: dict[AuthorId, int]) -> AddonInfo:
        if addon_info.author is None:
            return addon_info
        return copy.replace(addon_info, author=copy.replace(
            addon_info.author, anki_contributions=group_contributions.get(addon_info.author.author_id)))
