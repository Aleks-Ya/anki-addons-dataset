from dataclasses import replace
from typing import Optional

from anki_addons_dataset.collector.anki_contributor_resolver import AnkiContributorResolver
from anki_addons_dataset.common.data_types import AddonId, AddonInfo, AddonInfos, AuthorId, AuthorInfo, GithubRepo, \
    GithubRepoName, GithubUserName

__contributions: dict[GithubUserName, int] = {GithubUserName("dae"): 7573, GithubUserName("hgiesel"): 1230}


def __member(addon_info: AddonInfo, addon_id: int, author_id: Optional[int], owner: Optional[str],
             canonical_owner: Optional[str] = None) -> AddonInfo:
    assert addon_info.github is not None
    author: Optional[AuthorInfo] = AuthorInfo(AuthorId(author_id), []) if author_id is not None else None
    github = replace(addon_info.github, github_repo=GithubRepo(GithubUserName(owner), GithubRepoName("app")),
                     owner_anki_contributions=None,
                     canonical_repo=GithubRepo(GithubUserName(canonical_owner), GithubRepoName("app"))
                     if canonical_owner else None) if owner else None
    return replace(addon_info, header=replace(addon_info.header, id=AddonId(addon_id)), github=github, author=author)


def __owner_contributions(addon_infos: AddonInfos) -> list[Optional[int]]:
    return [addon_info.github.owner_anki_contributions if addon_info.github else None for addon_info in addon_infos]


def __author_contributions(addon_infos: AddonInfos) -> list[Optional[int]]:
    return [addon_info.author.anki_contributions if addon_info.author else None for addon_info in addon_infos]


def test_owner_contributions(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __member(addon_info, 1, 1, "Dae"),
        __member(addon_info, 2, 2, "stranger"),
        __member(addon_info, 3, 3, None)])
    act: AddonInfos = AnkiContributorResolver.resolve(addon_infos, __contributions)
    assert __owner_contributions(act) == [7573, 0, None]
    assert __author_contributions(act) == [7573, 0, None]


def test_canonical_owner_wins(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__member(addon_info, 1, 1, "old-name", canonical_owner="HGiesel")])
    act: AddonInfos = AnkiContributorResolver.resolve(addon_infos, __contributions)
    assert __owner_contributions(act) == [1230]


def test_author_group_takes_the_largest_owner_count(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __member(addon_info, 1, 1, "stranger"),
        __member(addon_info, 2, 1, "hgiesel"),
        __member(addon_info, 3, 1, None),
        __member(addon_info, 4, 4, None),
        __member(addon_info, 5, None, "dae")])
    act: AddonInfos = AnkiContributorResolver.resolve(addon_infos, __contributions)
    assert __owner_contributions(act) == [0, 1230, None, None, 7573]
    assert __author_contributions(act) == [1230, 1230, 1230, None, None]


def test_unknown_contributors_leave_addons_unchanged(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__member(addon_info, 1, 1, "dae")])
    assert AnkiContributorResolver.resolve(addon_infos, None) is addon_infos
