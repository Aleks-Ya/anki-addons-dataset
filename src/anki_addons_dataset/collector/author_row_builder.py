from anki_addons_dataset.common.data_types import AddonInfo, AddonInfos, AuthorId, AuthorRow, UpdateDate


class AuthorRowBuilder:
    @staticmethod
    def rows(addon_infos: AddonInfos) -> list[AuthorRow]:
        groups: dict[AuthorId, list[AddonInfo]] = {}
        for addon_info in addon_infos:
            if addon_info.author is not None:
                groups.setdefault(addon_info.author.author_id, []).append(addon_info)
        rows: list[AuthorRow] = [AuthorRowBuilder.__row(author_id, members) for author_id, members in groups.items()]
        return sorted(rows, key=lambda row: (-row.addon_count, row.author_id))

    @staticmethod
    def __row(author_id: AuthorId, members: list[AddonInfo]) -> AuthorRow:
        update_dates: list[UpdateDate] = [member.header.update_date for member in members]
        shared_item_count: int = max((member.page.other_items_count or 0) + 1 for member in members)
        return AuthorRow(
            author_id=author_id,
            addon_count=len(members),
            addon_ids=sorted(member.header.id for member in members),
            forked_addon_count=sum(1 for member in members if member.forked_from is not None),
            shared_item_count=max(shared_item_count, len(members)),
            likes=sum(member.page.like_number for member in members),
            dislikes=sum(member.page.dislike_number for member in members),
            first_update=min(update_dates),
            last_update=max(update_dates),
            anki_contributions=members[0].author.anki_contributions if members[0].author else None,
            github_account=members[0].author.github_account if members[0].author else None)
