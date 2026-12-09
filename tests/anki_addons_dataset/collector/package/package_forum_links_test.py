from pathlib import Path
from zipfile import ZipFile

from anki_addons_dataset.collector.package.package_forum_links import PackageForumLinks, PackageTopicLink
from anki_addons_dataset.common.data_types import AddonId, TopicId
from anki_addons_dataset.common.working_dir import SnapshotDir

addon_id: AddonId = AddonId(175794613)


def __add_package(snapshot_dir: SnapshotDir, prefix: str, files: dict[str, bytes]) -> Path:
    package_file: Path = snapshot_dir.get_package_dir() / str(addon_id) / f"{prefix}-{'0' * 64}.ankiaddon"
    package_file.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(package_file, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return package_file


def test_links_are_counted_ordered_and_given_their_context(snapshot_dir: SnapshotDir):
    __add_package(snapshot_dir, "45-2026-01-15", {
        "__init__.py": b"x = 1\n# https://forums.ankiweb.net/t/how-to-port/35916\n",
        "menu.py": b'url = "https://forums.ankiweb.net/t/leaderboard-support/51634/36"\n'
                   b"bug = 'https://forums.ankiweb.net/t/51634'\n",
        "config.md": b"Report it at https://forums.ankiweb.net/t/leaderboard-support/51634",
    })
    assert PackageForumLinks(snapshot_dir).topic_links(addon_id) == [
        PackageTopicLink(TopicId(51634), 3, [
            "config.md: Report it at https://forums.ankiweb.net/t/leaderboard-support/51634",
            'menu.py: url = "https://forums.ankiweb.net/t/leaderboard-support/51634/36"',
            "menu.py: bug = 'https://forums.ankiweb.net/t/51634'"]),
        PackageTopicLink(TopicId(35916), 1, ["__init__.py: # https://forums.ankiweb.net/t/how-to-port/35916"]),
    ]


def test_contexts_are_limited_and_cut_around_the_link(snapshot_dir: SnapshotDir):
    link: bytes = b"https://forums.ankiweb.net/t/support/7"
    __add_package(snapshot_dir, "45-2026-01-15", {"app.min.js": b"a" * 300 + link + b"b" * 300 + b"\n" + link * 4})
    links: list[PackageTopicLink] = PackageForumLinks(snapshot_dir).topic_links(addon_id)
    assert [(link.topic_id, link.count, len(link.contexts)) for link in links] == [(7, 5, 3)]
    assert links[0].contexts[0] == "app.min.js: " + "a" * (100 - len("https://")) + link.decode() + "b" * 100


def test_only_the_newest_file_of_the_highest_branch_is_read(snapshot_dir: SnapshotDir):
    __add_package(snapshot_dir, "45-2026-01-15", {"a.py": b"https://forums.ankiweb.net/t/old/1"})
    __add_package(snapshot_dir, "231000-2026-01-15", {"a.py": b"https://forums.ankiweb.net/t/older/2"})
    __add_package(snapshot_dir, "231000-2026-02-01", {"a.py": b"https://forums.ankiweb.net/t/newest/3"})
    assert [link.topic_id for link in PackageForumLinks(snapshot_dir).topic_links(addon_id)] == [3]


def test_binary_junk_and_oversized_entries_are_skipped(snapshot_dir: SnapshotDir):
    link: bytes = b"https://forums.ankiweb.net/t/support/7"
    __add_package(snapshot_dir, "45-2026-01-15", {
        "icon.png": link,
        "__MACOSX/a.py": link,
        "lib/._a.py": link,
        "big.json": b" " * 5_000_001 + link,
        "README.MD": link,
    })
    links: list[PackageTopicLink] = PackageForumLinks(snapshot_dir).topic_links(addon_id)
    assert [(link.topic_id, link.contexts) for link in links] == [(7, [f"README.MD: {link.decode()}"])]


def test_addon_without_packages_has_no_links(snapshot_dir: SnapshotDir):
    assert PackageForumLinks(snapshot_dir).topic_links(addon_id) == []


def test_corrupt_package_has_no_links(snapshot_dir: SnapshotDir):
    package_file: Path = __add_package(snapshot_dir, "45-2026-01-15", {})
    package_file.write_bytes(b"not a zip")
    assert PackageForumLinks(snapshot_dir).topic_links(addon_id) == []
