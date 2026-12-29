from dataclasses import replace
from datetime import date
from typing import Optional

from anki_addons_dataset.collector.author_row_builder import AuthorRowBuilder
from anki_addons_dataset.common.data_types import AddonId, AddonInfo, AddonInfos, AuthorId, AuthorInfo, AuthorRow, \
    ForkEvidence, ForkRelation, GithubUserName, UpdateDate


def __member(addon_info: AddonInfo, addon_id: int, author_id: Optional[int], update_date: date, likes: int = 0,
             dislikes: int = 0, other_items_count: Optional[int] = None,
             forked_from: Optional[int] = None) -> AddonInfo:
    author: Optional[AuthorInfo] = AuthorInfo(AuthorId(author_id), []) if author_id is not None else None
    fork: Optional[ForkRelation] = ForkRelation(AddonId(forked_from), ForkEvidence.AI) if forked_from else None
    return replace(addon_info,
                   header=replace(addon_info.header, id=AddonId(addon_id), update_date=UpdateDate(update_date)),
                   page=replace(addon_info.page, like_number=likes, dislike_number=dislikes,
                                other_items_count=other_items_count),
                   author=author, forked_from=fork)


def test_groups_addons_by_author(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __member(addon_info, 30, 10, date(2025, 5, 1), likes=3, dislikes=1, other_items_count=4, forked_from=99),
        __member(addon_info, 10, 10, date(2024, 1, 2), likes=2, other_items_count=4),
        __member(addon_info, 20, 10, date(2026, 2, 3), dislikes=2, other_items_count=4)])

    rows: list[AuthorRow] = AuthorRowBuilder.rows(addon_infos)

    assert rows == [AuthorRow(AuthorId(10), 3, [AddonId(10), AddonId(20), AddonId(30)], 1, 5, 5, 3,
                              UpdateDate(date(2024, 1, 2)), UpdateDate(date(2026, 2, 3)))]


def test_shared_item_count_is_at_least_the_addon_count(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __member(addon_info, 10, 10, date(2024, 1, 2)),
        __member(addon_info, 20, 10, date(2024, 1, 2))])

    rows: list[AuthorRow] = AuthorRowBuilder.rows(addon_infos)

    assert rows[0].shared_item_count == 2


def test_leaves_out_addons_without_author(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __member(addon_info, 10, None, date(2024, 1, 2)),
        __member(addon_info, 20, 20, date(2024, 1, 2))])

    rows: list[AuthorRow] = AuthorRowBuilder.rows(addon_infos)

    assert [row.author_id for row in rows] == [20]


def test_sorts_by_addon_count_then_author_id(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([
        __member(addon_info, 50, 50, date(2024, 1, 2)),
        __member(addon_info, 40, 40, date(2024, 1, 2)),
        __member(addon_info, 30, 10, date(2024, 1, 2)),
        __member(addon_info, 10, 10, date(2024, 1, 2))])

    rows: list[AuthorRow] = AuthorRowBuilder.rows(addon_infos)

    assert [row.author_id for row in rows] == [10, 40, 50]


def test_no_authors_give_no_rows(addon_info: AddonInfo):
    assert AuthorRowBuilder.rows(AddonInfos([__member(addon_info, 10, None, date(2024, 1, 2))])) == []


def test_anki_contributions_come_from_the_author(addon_info: AddonInfo):
    member: AddonInfo = __member(addon_info, 10, 10, date(2024, 1, 2))
    assert member.author is not None
    addon_infos: AddonInfos = AddonInfos([replace(member, author=replace(member.author, anki_contributions=12))])

    rows: list[AuthorRow] = AuthorRowBuilder.rows(addon_infos)

    assert [row.anki_contributions for row in rows] == [12]


def test_github_account_comes_from_the_author(addon_info: AddonInfo):
    member: AddonInfo = __member(addon_info, 10, 10, date(2024, 1, 2))
    assert member.author is not None
    addon_infos: AddonInfos = AddonInfos([replace(member, author=replace(
        member.author, github_account=GithubUserName("RumovZ")))])

    rows: list[AuthorRow] = AuthorRowBuilder.rows(addon_infos)

    assert [row.github_account for row in rows] == ["RumovZ"]
