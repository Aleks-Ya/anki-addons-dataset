import copy
import logging
from logging import Logger
from typing import Optional

from anki_addons_dataset.collector.author_github_accounts import AuthorGithubAccounts
from anki_addons_dataset.collector.overrider.overrider import Overrider
from anki_addons_dataset.common.data_types import AddonId, AddonInfo, AddonInfos, AuthorInfo, AuthorId, \
    GithubUserName

log: Logger = logging.getLogger(__name__)


class AuthorResolver:
    def __init__(self, overrider: Overrider) -> None:
        self.__overrider: Overrider = overrider

    def resolve(self, addon_infos: AddonInfos,
                author_items: Optional[dict[AddonId, list[AddonId]]]) -> AddonInfos:
        if author_items is None:
            return addon_infos
        catalog: set[AddonId] = {addon_info.header.id for addon_info in addon_infos}
        parents: dict[AddonId, AddonId] = {addon_id: addon_id for addon_id in catalog}
        covered: set[AddonId] = set()
        for owner_id, item_ids in author_items.items():
            page_ids: list[AddonId] = [item_id for item_id in [owner_id, *item_ids] if item_id in catalog]
            covered.update(page_ids)
            for page_id in page_ids[1:]:
                AuthorResolver.__union(parents, page_ids[0], page_id)
        for addon_id in sorted(catalog):
            same_author_id: Optional[AddonId] = self.__overrider.override_same_author(addon_id)
            if same_author_id is not None and same_author_id in catalog:
                AuthorResolver.__union(parents, addon_id, same_author_id)
                covered.update([addon_id, same_author_id])
        known: list[AddonInfo] = [addon_info for addon_info in addon_infos
                                  if addon_info.header.id in covered or not addon_info.page.other_items_count]
        github_accounts: AuthorGithubAccounts = AuthorGithubAccounts(addon_infos)
        AuthorResolver.__merge_github_accounts(parents, known, github_accounts)
        groups: list[list[AddonInfo]] = AuthorResolver.__groups(parents, known)
        accounts: list[Optional[GithubUserName]] = github_accounts.accounts(groups)
        authors: dict[AddonId, AuthorInfo] = {}
        for members, account in zip(groups, accounts, strict=True):
            group_ids: list[AddonId] = [member.header.id for member in members]
            author: AuthorInfo = AuthorInfo(AuthorId(group_ids[0]), group_ids, github_account=account)
            authors.update({addon_id: author for addon_id in group_ids})
        unresolved_count: int = len(addon_infos) - len(known)
        if unresolved_count:
            log.warning(f"{unresolved_count} addons have other items, but no author page covers them")
        return AddonInfos([copy.replace(addon_info, author=authors.get(addon_info.header.id))
                           for addon_info in addon_infos])

    @staticmethod
    def __merge_github_accounts(parents: dict[AddonId, AddonId], known: list[AddonInfo],
                                github_accounts: AuthorGithubAccounts) -> None:
        groups: list[list[AddonInfo]] = AuthorResolver.__groups(parents, known)
        account_roots: dict[str, AddonId] = {}
        merged_count: int = 0
        for members, account in zip(groups, github_accounts.accounts(groups), strict=True):
            if account is None:
                continue
            root: AddonId = members[0].header.id
            if account.lower() in account_roots:
                AuthorResolver.__union(parents, account_roots[account.lower()], root)
                merged_count += 1
            else:
                account_roots[account.lower()] = root
        log.info(f"Author groups merged by GitHub account: {merged_count}")

    @staticmethod
    def __groups(parents: dict[AddonId, AddonId], known: list[AddonInfo]) -> list[list[AddonInfo]]:
        groups: dict[AddonId, list[AddonInfo]] = {}
        for addon_info in sorted(known, key=lambda info: info.header.id):
            groups.setdefault(AuthorResolver.__find(parents, addon_info.header.id), []).append(addon_info)
        return list(groups.values())

    @staticmethod
    def __find(parents: dict[AddonId, AddonId], addon_id: AddonId) -> AddonId:
        root: AddonId = addon_id
        while parents[root] != root:
            root = parents[root]
        while parents[addon_id] != root:
            parents[addon_id], addon_id = root, parents[addon_id]
        return root

    @staticmethod
    def __union(parents: dict[AddonId, AddonId], first: AddonId, second: AddonId) -> None:
        first_root: AddonId = AuthorResolver.__find(parents, first)
        second_root: AddonId = AuthorResolver.__find(parents, second)
        parents[max(first_root, second_root)] = min(first_root, second_root)
