from dataclasses import replace
from typing import Optional
from unittest.mock import Mock

from anki_addons_dataset.collector.author_resolver import AuthorResolver
from anki_addons_dataset.collector.overrider.overrider import Overrider
from anki_addons_dataset.common.data_types import AddonId, AddonInfo, AddonInfos, AuthorInfo, AuthorId, \
    GithubRepo, GithubRepoName, GithubRepoSource, GithubUserName, PageLink, PageLinkSection, URL


def __addon_infos(addon_info: AddonInfo, other_items_counts: dict[int, int]) -> AddonInfos:
    return AddonInfos([replace(addon_info, header=replace(addon_info.header, id=AddonId(addon_id)),
                               page=replace(addon_info.page, other_items_count=count), author=None)
                       for addon_id, count in other_items_counts.items()])


def __github_member(addon_info: AddonInfo, addon_id: int, owner: str, repo: str,
                    repo_source: Optional[GithubRepoSource] = GithubRepoSource.CONTACT_AUTHOR,
                    owner_is_organization: Optional[bool] = False, fork_source: Optional[GithubRepo] = None,
                    canonical_owner: Optional[str] = None, contact_author_url: Optional[str] = None) -> AddonInfo:
    assert addon_info.github is not None
    github_repo: GithubRepo = GithubRepo(GithubUserName(owner.lower()), GithubRepoName(repo))
    canonical_repo: GithubRepo = GithubRepo(GithubUserName(canonical_owner or owner), GithubRepoName(repo))
    url: URL = URL(contact_author_url or f"https://github.com/{owner}/{repo}/issues")
    return replace(addon_info, header=replace(addon_info.header, id=AddonId(addon_id)),
                   page=replace(addon_info.page, other_items_count=0,
                                links=[PageLink(url, PageLinkSection.CONTACT_AUTHOR)]),
                   github=replace(addon_info.github, github_repo=github_repo, canonical_repo=canonical_repo,
                                  repo_source=repo_source, owner_is_organization=owner_is_organization,
                                  fork_source=fork_source),
                   author=None)


def __resolver(same_author: Optional[dict[int, int]] = None) -> AuthorResolver:
    overrider: Mock = Mock(spec=Overrider)
    overrider.override_same_author.side_effect = lambda addon_id: (same_author or {}).get(addon_id)
    return AuthorResolver(overrider)


def __authors(addon_infos: AddonInfos) -> dict[int, Optional[AuthorInfo]]:
    return {addon_info.header.id: addon_info.author for addon_info in addon_infos}


def __ids(*addon_ids: int) -> list[AddonId]:
    return [AddonId(addon_id) for addon_id in addon_ids]


def test_groups_chained_pages_under_the_smallest_id(addon_info: AddonInfo):
    addon_infos: AddonInfos = __addon_infos(addon_info, {30: 2, 10: 1, 20: 2, 40: 0})
    author_items: dict[AddonId, list[AddonId]] = {AddonId(30): __ids(20, 30), AddonId(20): __ids(10, 20)}

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, author_items))

    group: AuthorInfo = AuthorInfo(AuthorId(10), __ids(10, 20, 30))
    assert authors == {30: group, 10: group, 20: group, 40: AuthorInfo(AuthorId(40), __ids(40))}


def test_ignores_items_outside_the_catalog(addon_info: AddonInfo):
    addon_infos: AddonInfos = __addon_infos(addon_info, {20: 2})
    author_items: dict[AddonId, list[AddonId]] = {AddonId(20): __ids(5, 20, 99)}

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, author_items))

    assert authors == {20: AuthorInfo(AuthorId(20), __ids(20))}


def test_an_uncovered_addon_with_other_items_is_unknown(addon_info: AddonInfo):
    addon_infos: AddonInfos = __addon_infos(addon_info, {10: 1, 20: 1})

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    assert authors == {10: None, 20: None}


def test_a_snapshot_without_author_pages_has_no_authors(addon_info: AddonInfo):
    addon_infos: AddonInfos = __addon_infos(addon_info, {10: 0, 20: 3})

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, None))

    assert authors == {10: None, 20: None}


def test_the_same_author_override_merges_groups(addon_info: AddonInfo):
    addon_infos: AddonInfos = __addon_infos(addon_info, {10: 0, 20: 0, 30: 0})

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver({30: 20}).resolve(addon_infos, {}))

    group: AuthorInfo = AuthorInfo(AuthorId(20), __ids(20, 30))
    assert authors == {10: AuthorInfo(AuthorId(10), __ids(10)), 20: group, 30: group}


def test_groups_with_the_same_contact_author_account_merge(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__github_member(addon_info, 20, "RumovZ", "find-replace-tags"),
                                          __github_member(addon_info, 10, "RumovZ", "add-field-ids")])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    group: AuthorInfo = AuthorInfo(AuthorId(10), __ids(10, 20), github_account=GithubUserName("RumovZ"))
    assert authors == {10: group, 20: group}


def test_a_group_of_one_account_names_it(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__github_member(addon_info, 10, "RumovZ", "find-replace-tags")])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    assert authors == {10: AuthorInfo(AuthorId(10), __ids(10), github_account=GithubUserName("RumovZ"))}


def test_a_renamed_account_merges_by_its_current_name(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __github_member(addon_info, 10, "old-name", "first", canonical_owner="NewName"),
        __github_member(addon_info, 20, "newname", "second", canonical_owner="NewName")])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    group: AuthorInfo = AuthorInfo(AuthorId(10), __ids(10, 20), github_account=GithubUserName("NewName"))
    assert authors == {10: group, 20: group}


def test_organization_repos_do_not_merge(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __github_member(addon_info, 10, "ankicommunity", "first", owner_is_organization=True),
        __github_member(addon_info, 20, "ankicommunity", "second", owner_is_organization=True)])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    assert authors == {10: AuthorInfo(AuthorId(10), __ids(10)), 20: AuthorInfo(AuthorId(20), __ids(20))}


def test_an_unknown_owner_kind_is_no_evidence(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __github_member(addon_info, 10, "someone", "first", owner_is_organization=None),
        __github_member(addon_info, 20, "someone", "second", owner_is_organization=None)])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    assert authors == {10: AuthorInfo(AuthorId(10), __ids(10)), 20: AuthorInfo(AuthorId(20), __ids(20))}


def test_forks_do_not_merge(addon_info: AddonInfo):
    origin: GithubRepo = GithubRepo(GithubUserName("origin"), GithubRepoName("addon"))
    addon_infos: AddonInfos = AddonInfos([__github_member(addon_info, 10, "forker", "first", fork_source=origin),
                                          __github_member(addon_info, 20, "forker", "second")])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    assert authors == {10: AuthorInfo(AuthorId(10), __ids(10)),
                       20: AuthorInfo(AuthorId(20), __ids(20), github_account=GithubUserName("forker"))}


def test_a_repo_of_another_group_is_no_evidence(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __github_member(addon_info, 10, "glutanimate", "frozen-fields"),
        __github_member(addon_info, 20, "glutanimate", "frozen-fields",
                        contact_author_url="https://github.com/glutanimate/frozen-fields/pull/31")])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    assert authors == {10: AuthorInfo(AuthorId(10), __ids(10)), 20: AuthorInfo(AuthorId(20), __ids(20))}


def test_only_contact_author_repos_are_evidence(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __github_member(addon_info, 10, "someone", "first", repo_source=GithubRepoSource.SELF_REFERENCE,
                        contact_author_url="https://example.com/contact"),
        __github_member(addon_info, 20, "someone", "second")])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    assert authors == {10: AuthorInfo(AuthorId(10), __ids(10)),
                       20: AuthorInfo(AuthorId(20), __ids(20), github_account=GithubUserName("someone"))}


def test_a_group_linking_another_user_does_not_merge(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __github_member(addon_info, 10, "publisher", "own"),
        __github_member(addon_info, 11, "johnpincock", "special-fields"),
        __github_member(addon_info, 20, "johnpincock", "other")])
    author_items: dict[AddonId, list[AddonId]] = {AddonId(10): __ids(10, 11)}

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, author_items))

    publisher: AuthorInfo = AuthorInfo(AuthorId(10), __ids(10, 11))
    assert authors == {10: publisher, 11: publisher,
                       20: AuthorInfo(AuthorId(20), __ids(20), github_account=GithubUserName("johnpincock"))}


def test_a_contact_link_to_an_organization_keeps_the_account(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __github_member(addon_info, 10, "person", "own"),
        __github_member(addon_info, 11, "person-org", "shared", owner_is_organization=True),
        __github_member(addon_info, 20, "person", "other")])
    author_items: dict[AddonId, list[AddonId]] = {AddonId(10): __ids(10, 11)}

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, author_items))

    group: AuthorInfo = AuthorInfo(AuthorId(10), __ids(10, 11, 20), github_account=GithubUserName("person"))
    assert authors == {10: group, 11: group, 20: group}


def test_a_contact_link_to_an_unknown_account_blocks_the_merge(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __github_member(addon_info, 10, "person", "own"),
        replace(__github_member(addon_info, 11, "person", "own2", repo_source=None),
                page=replace(addon_info.page, other_items_count=0, links=[
                    PageLink(URL("https://github.com/stranger"), PageLinkSection.CONTACT_AUTHOR)])),
        __github_member(addon_info, 20, "person", "other")])
    author_items: dict[AddonId, list[AddonId]] = {AddonId(10): __ids(10, 11)}

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, author_items))

    group: AuthorInfo = AuthorInfo(AuthorId(10), __ids(10, 11))
    assert authors == {10: group, 11: group,
                       20: AuthorInfo(AuthorId(20), __ids(20), github_account=GithubUserName("person"))}


def test_an_addon_of_an_unknown_author_takes_no_part(addon_info: AddonInfo):
    unknown: AddonInfo = __github_member(addon_info, 10, "RumovZ", "first")
    addon_infos: AddonInfos = AddonInfos([replace(unknown, page=replace(unknown.page, other_items_count=1)),
                                          __github_member(addon_info, 20, "RumovZ", "second")])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    assert authors == {10: None,
                       20: AuthorInfo(AuthorId(20), __ids(20), github_account=GithubUserName("RumovZ"))}


def test_a_deleted_repo_takes_the_owner_kind_of_another_repo(addon_info: AddonInfo):
    deleted: AddonInfo = __github_member(addon_info, 20, "Corderop", "deleted", owner_is_organization=None)
    assert deleted.github is not None
    addon_infos: AddonInfos = AddonInfos([__github_member(addon_info, 10, "Corderop", "served"),
                                          replace(deleted, github=replace(deleted.github, canonical_repo=None))])

    authors: dict[int, Optional[AuthorInfo]] = __authors(__resolver().resolve(addon_infos, {}))

    group: AuthorInfo = AuthorInfo(AuthorId(10), __ids(10, 20), github_account=GithubUserName("Corderop"))
    assert authors == {10: group, 20: group}
