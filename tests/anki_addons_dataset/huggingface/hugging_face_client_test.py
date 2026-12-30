from datetime import date
from pathlib import Path
from unittest.mock import Mock

import pytest
from huggingface_hub import HfApi, RepoFile, RepoFolder, GitRefs, GitRefInfo
from huggingface_hub.errors import EntryNotFoundError, HfHubHTTPError, RepositoryNotFoundError
from huggingface_hub.utils.sha import git_hash

from anki_addons_dataset.common.data_types import DatasetVersion, SnapshotDate
from anki_addons_dataset.config.app_config import AppConfig, HuggingFaceConfig
from anki_addons_dataset.huggingface.hugging_face_client import HuggingFaceClient


def __config() -> HuggingFaceConfig:
    return AppConfig.defaults().huggingface


def __repo_file(path: str, lfs: bool = True) -> RepoFile:
    entry: RepoFile = Mock(spec=RepoFile)
    entry.path = path
    entry.lfs = Mock() if lfs else None
    return entry


def __build_bundle(bundle_dir: Path) -> None:
    history: Path = bundle_dir / "history" / "2026-01-01"
    history.mkdir(parents=True)
    (history / "raw.zip").write_text("raw")
    (history / "addons.parquet").write_text("parquet")
    latest: Path = bundle_dir / "latest"
    latest.mkdir(parents=True)
    (latest / "addons.parquet").write_text("parquet")


GIT_ATTRIBUTES: bytes = b"*.ankiaddon filter=lfs diff=lfs merge=lfs -text\n"


def __upload_api(bundle_dir: Path) -> HfApi:
    (bundle_dir / ".gitattributes").write_bytes(GIT_ATTRIBUTES)
    api: HfApi = Mock(spec=HfApi)
    api.get_paths_info.return_value = []
    return api


def __remote_git_attributes(blob_id: str) -> RepoFile:
    entry: RepoFile = __repo_file(".gitattributes", lfs=False)
    entry.blob_id = blob_id
    return entry


def test_upload_dataset_verifies_access_then_uploads(tmp_path: Path):
    api: HfApi = __upload_api(tmp_path)
    api.list_repo_tree.return_value = []
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.upload_dataset(tmp_path)

    api.auth_check.assert_called_once()
    assert api.auth_check.call_args.kwargs["write"] is True
    api.upload_folder.assert_called_once()
    assert [name for name, _, _ in api.method_calls] == [
        "auth_check", "get_paths_info", "upload_file", "list_repo_tree", "upload_folder"]


def test_upload_dataset_uploads_the_git_attributes_first(tmp_path: Path):
    api: HfApi = __upload_api(tmp_path)
    api.list_repo_tree.return_value = []
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.upload_dataset(tmp_path)

    api.upload_file.assert_called_once()
    assert api.upload_file.call_args.kwargs["path_or_fileobj"] == tmp_path / ".gitattributes"
    assert api.upload_file.call_args.kwargs["path_in_repo"] == ".gitattributes"
    assert api.upload_file.call_args.kwargs["repo_type"] == "dataset"
    assert ".gitattributes" not in api.upload_folder.call_args.kwargs["allow_patterns"]


def test_upload_dataset_skips_unchanged_git_attributes(tmp_path: Path):
    api: HfApi = __upload_api(tmp_path)
    api.get_paths_info.return_value = [__remote_git_attributes(git_hash(GIT_ATTRIBUTES))]
    api.list_repo_tree.return_value = []
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.upload_dataset(tmp_path)

    assert api.get_paths_info.call_args.args == (__config().repo_id, [".gitattributes"])
    assert api.get_paths_info.call_args.kwargs["repo_type"] == "dataset"
    api.upload_file.assert_not_called()
    api.upload_folder.assert_called_once()


def test_upload_dataset_uploads_changed_git_attributes(tmp_path: Path):
    api: HfApi = __upload_api(tmp_path)
    api.get_paths_info.return_value = [__remote_git_attributes(git_hash(b"*.bin filter=lfs\n"))]
    api.list_repo_tree.return_value = []
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.upload_dataset(tmp_path)

    api.upload_file.assert_called_once()


def __add_packages(bundle_dir: Path, *names: str) -> None:
    package_dir: Path = bundle_dir / "packages" / "100"
    package_dir.mkdir(parents=True, exist_ok=True)
    for name in names:
        (package_dir / name).write_text(name)


def test_upload_dataset_uploads_only_the_packages_missing_on_the_hub(tmp_path: Path):
    __build_bundle(tmp_path)
    __add_packages(tmp_path, "old.ankiaddon", "new.ankiaddon")
    api: HfApi = __upload_api(tmp_path)
    api.list_repo_tree.return_value = [__repo_file("packages/100/old.ankiaddon"), Mock(spec=RepoFolder)]
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.upload_dataset(tmp_path)

    assert api.list_repo_tree.call_args.kwargs["path_in_repo"] == "packages"
    assert api.upload_folder.call_args.kwargs["allow_patterns"] == [
        "README.md", "history/*", "latest/*", "packages/100/new.ankiaddon"]


def test_upload_dataset_uploads_again_the_packages_stored_as_regular_files(tmp_path: Path):
    __add_packages(tmp_path, "lfs.ankiaddon", "regular.ankiaddon")
    api: HfApi = __upload_api(tmp_path)
    api.list_repo_tree.return_value = [__repo_file("packages/100/lfs.ankiaddon"),
                                       __repo_file("packages/100/regular.ankiaddon", lfs=False)]
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.upload_dataset(tmp_path)

    assert api.upload_folder.call_args.kwargs["allow_patterns"] == [
        "README.md", "history/*", "latest/*", "packages/100/regular.ankiaddon"]


def test_upload_dataset_uploads_every_package_without_remote_packages(tmp_path: Path):
    __add_packages(tmp_path, "a.ankiaddon", "b.ankiaddon")
    api: HfApi = __upload_api(tmp_path)
    api.list_repo_tree.side_effect = EntryNotFoundError("packages")
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.upload_dataset(tmp_path)

    assert api.upload_folder.call_args.kwargs["allow_patterns"] == [
        "README.md", "history/*", "latest/*", "packages/100/a.ankiaddon", "packages/100/b.ankiaddon"]


def test_upload_dataset_raises_permission_error_when_unauthorized(tmp_path: Path):
    api: HfApi = Mock(spec=HfApi)
    response: Mock = Mock()
    response.status_code = 401
    api.auth_check.side_effect = RepositoryNotFoundError("nope", response=response)
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    with pytest.raises(PermissionError):
        client.upload_dataset(tmp_path)

    api.upload_folder.assert_not_called()


def test_download_packages_fetches_only_the_packages_folder(tmp_path: Path):
    api: HfApi = Mock(spec=HfApi)
    api.snapshot_download.return_value = str(tmp_path)
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    assert client.download_packages() == tmp_path

    api.snapshot_download.assert_called_once_with(repo_id=__config().repo_id, repo_type="dataset",
                                                  allow_patterns="packages/*")


def test_prune_orphans_never_touches_packages(tmp_path: Path):
    __build_bundle(tmp_path)
    api: HfApi = Mock(spec=HfApi)
    api.list_repo_tree.return_value = []
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.prune_orphans(tmp_path)

    assert [call.kwargs["path_in_repo"] for call in api.list_repo_tree.call_args_list] == ["history", "latest"]
    api.delete_files.assert_not_called()


def __refs(branches: list[str], tags: list[str]) -> GitRefs:
    return GitRefs(branches=[GitRefInfo(name, f"refs/heads/{name}", f"{name}-sha") for name in branches],
                   converts=[], tags=[GitRefInfo(name, f"refs/tags/{name}", "old-sha") for name in tags])


def test_publish_release_tags_main_head_and_creates_major_branch():
    api: HfApi = Mock(spec=HfApi)
    api.list_repo_refs.return_value = __refs(["main"], ["backup-2026-10-01-120000"])
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.publish_release(DatasetVersion("1.3"), SnapshotDate(date(2026, 11, 1)))

    api.create_tag.assert_called_once_with(
        "Ya-Alex/anki-addons", repo_type="dataset", tag="v1.3-2026-11-01", revision="main-sha",
        tag_message="Dataset 1.3, snapshot 2026-11-01")
    api.delete_branch.assert_not_called()
    api.create_branch.assert_called_once_with(
        "Ya-Alex/anki-addons", repo_type="dataset", branch="v1", revision="main-sha")


def test_publish_release_moves_existing_major_branch():
    api: HfApi = Mock(spec=HfApi)
    api.list_repo_refs.return_value = __refs(["main", "v1", "v2"], [])
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.publish_release(DatasetVersion("2.0"), SnapshotDate(date(2026, 11, 1)))

    api.delete_branch.assert_called_once_with("Ya-Alex/anki-addons", repo_type="dataset", branch="v2")
    api.create_branch.assert_called_once_with(
        "Ya-Alex/anki-addons", repo_type="dataset", branch="v2", revision="main-sha")
    assert [c[0] for c in api.method_calls] == ["list_repo_refs", "create_tag", "delete_branch", "create_branch"]


def test_publish_release_adds_a_suffix_when_the_tag_exists():
    api: HfApi = Mock(spec=HfApi)
    api.list_repo_refs.return_value = __refs(["main", "v1"], ["v1.3-2026-11-01", "v1.3-2026-11-01-2"])
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.publish_release(DatasetVersion("1.3"), SnapshotDate(date(2026, 11, 1)))

    assert api.create_tag.call_args.kwargs["tag"] == "v1.3-2026-11-01-3"


@pytest.mark.parametrize("tag", ["v2.0-2026-12-01", "v1.3-2026-12-01-2"])
def test_has_release_finds_the_release_tag_of_the_snapshot(tag: str):
    api: HfApi = Mock(spec=HfApi)
    api.list_repo_refs.return_value = __refs(["main"], ["v2.0-2026-11-01", tag])
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    assert client.has_release(SnapshotDate(date(2026, 12, 1)))


@pytest.mark.parametrize("tag", ["backup-2026-12-01-065241", "v2.0-2026-11-01", "v2.0-2026-12-012", "v2.0-2026-12-01x"])
def test_has_release_ignores_other_tags(tag: str):
    api: HfApi = Mock(spec=HfApi)
    api.list_repo_refs.return_value = __refs(["main"], [tag])
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    assert not client.has_release(SnapshotDate(date(2026, 12, 1)))


def test_move_major_branch_moves_the_branch_without_a_tag():
    api: HfApi = Mock(spec=HfApi)
    api.list_repo_refs.return_value = __refs(["main", "v2"], ["v2.0-2026-11-01"])
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.move_major_branch(DatasetVersion("2.0"))

    api.create_tag.assert_not_called()
    api.delete_branch.assert_called_once_with("Ya-Alex/anki-addons", repo_type="dataset", branch="v2")
    api.create_branch.assert_called_once_with(
        "Ya-Alex/anki-addons", repo_type="dataset", branch="v2", revision="main-sha")


def test_prune_orphans_deletes_only_files_absent_locally(tmp_path: Path):
    __build_bundle(tmp_path)
    api: HfApi = Mock(spec=HfApi)
    history_tree = [
        __repo_file("history/2026-01-01/raw.zip"),        # kept
        __repo_file("history/2026-01-01/addons.parquet"),  # kept
        __repo_file("history/2026-01-01/removed.parquet"),  # orphan: removed locally
        __repo_file("history/2025-12-31/raw.zip"),         # orphan: snapshot removed locally
        Mock(spec=RepoFolder),                              # folders are ignored
    ]
    latest_tree = [
        __repo_file("latest/addons.parquet"),  # kept
        __repo_file("latest/removed.parquet"),  # orphan: removed locally
    ]
    api.list_repo_tree.side_effect = [history_tree, latest_tree]
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.prune_orphans(tmp_path)

    api.delete_files.assert_called_once()
    deleted: set[str] = set(api.delete_files.call_args.kwargs["delete_patterns"])
    assert deleted == {
        "history/2026-01-01/removed.parquet",
        "history/2025-12-31/raw.zip",
        "latest/removed.parquet",
    }


def test_prune_orphans_no_op_when_nothing_stale(tmp_path: Path):
    __build_bundle(tmp_path)
    api: HfApi = Mock(spec=HfApi)
    api.list_repo_tree.side_effect = [
        [__repo_file("history/2026-01-01/raw.zip"), __repo_file("history/2026-01-01/addons.parquet")],
        [__repo_file("latest/addons.parquet")],
    ]
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.prune_orphans(tmp_path)

    api.delete_files.assert_not_called()


def test_verify_write_access_checks_dataset_write_permission():
    api: HfApi = Mock(spec=HfApi)
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    client.verify_write_access()

    api.auth_check.assert_called_once_with("Ya-Alex/anki-addons", repo_type="dataset", write=True)


def test_repo_id_and_synced_dirs_come_from_the_config(tmp_path: Path):
    __build_bundle(tmp_path)
    api: HfApi = Mock(spec=HfApi)
    api.list_repo_tree.return_value = [__repo_file("history/2026-01-01/gone.parquet")]
    config: HuggingFaceConfig = HuggingFaceConfig(repo_id="Someone/scratch", synced_dirs=["history"])
    client: HuggingFaceClient = HuggingFaceClient(api, config)

    assert client.get_repo_id() == "Someone/scratch"

    client.prune_orphans(tmp_path)

    # Only "history" is synced, so "latest" is neither scanned remotely nor pruned.
    assert api.list_repo_tree.call_count == 1
    assert api.list_repo_tree.call_args.kwargs["path_in_repo"] == "history"
    assert api.delete_files.call_args.kwargs["repo_id"] == "Someone/scratch"
    assert api.delete_files.call_args.kwargs["delete_patterns"] == ["history/2026-01-01/gone.parquet"]


def test_verify_write_access_raises_permission_error_when_forbidden():
    api: HfApi = Mock(spec=HfApi)
    response: Mock = Mock()
    response.status_code = 403
    api.auth_check.side_effect = HfHubHTTPError("nope", response=response)
    client: HuggingFaceClient = HuggingFaceClient(api, __config())

    with pytest.raises(PermissionError, match="HuggingFace unauthorized"):
        client.verify_write_access()
