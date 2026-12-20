from pathlib import Path
import logging
import re
from logging import Logger
from shutil import rmtree
from typing import Iterable

from huggingface_hub import HfApi, RepoFolder, RepoFile, GitRefs
from huggingface_hub.errors import EntryNotFoundError, RepositoryNotFoundError, HfHubHTTPError
from huggingface_hub.utils.sha import git_hash

from anki_addons_dataset.common.data_types import HuggingFaceFolder, DatasetVersion, SnapshotDate
from anki_addons_dataset.config.app_config import HuggingFaceConfig

log: Logger = logging.getLogger(__name__)


class HuggingFaceClient:
    __packages_dir: str = "packages"
    __git_attributes: str = ".gitattributes"

    def __init__(self, hf_api: HfApi, config: HuggingFaceConfig):
        self.__api: HfApi = hf_api
        self.__repo_id: str = config.repo_id
        self.__synced_dirs: list[str] = config.synced_dirs

    def get_repo_id(self) -> str:
        return self.__repo_id

    def upload_dataset(self, bundle_dir: Path) -> None:
        self.verify_write_access()
        hf_cache_dir: Path = bundle_dir / ".cache"
        if hf_cache_dir.exists():
            log.info(f"Deleting HF cache folder: {hf_cache_dir}")
            rmtree(hf_cache_dir)
        self.__upload_git_attributes(bundle_dir)
        local_packages: set[str] = self.__local_files(bundle_dir, self.__packages_dir)
        new_packages: list[str] = sorted(local_packages - self.__remote_lfs_files(self.__packages_dir))
        log.info(f"Uploading dataset: {self.__repo_id} ({len(new_packages)} new packages, "
                 f"{len(local_packages) - len(new_packages)} already on the Hub)")
        self.__api.upload_folder(folder_path=bundle_dir, repo_id=self.__repo_id, repo_type="dataset",
                                 allow_patterns=["README.md", "history/*", "latest/*", *new_packages])
        log.info(f"Uploaded dataset: {self.__repo_id}")

    def __upload_git_attributes(self, bundle_dir: Path) -> None:
        local_file: Path = bundle_dir / self.__git_attributes
        local_hash: str = git_hash(local_file.read_bytes())
        remote_entries: list[RepoFile | RepoFolder] = self.__api.get_paths_info(
            self.__repo_id, [self.__git_attributes], repo_type="dataset")
        if any(isinstance(entry, RepoFile) and entry.blob_id == local_hash for entry in remote_entries):
            log.info(f"{self.__git_attributes} is unchanged on the Hub")
            return
        self.__api.upload_file(path_or_fileobj=local_file, path_in_repo=self.__git_attributes,
                               repo_id=self.__repo_id, repo_type="dataset",
                               commit_message=f"Update {self.__git_attributes}")

    def prune_orphans(self, bundle_dir: Path) -> None:
        local_files: set[str] = self.__local_repo_files(bundle_dir)
        orphans: list[str] = self.__remote_orphans(local_files)
        if not orphans:
            log.info(f"No orphan files to prune in dataset: {self.__repo_id}")
            return
        log.info(f"Pruning {len(orphans)} orphan files from dataset: {self.__repo_id}")
        for orphan in orphans:
            log.info(f"Orphan file: {orphan}")
        self.__api.delete_files(
            repo_id=self.__repo_id, repo_type="dataset", delete_patterns=orphans,
            commit_message="Prune files removed from the local bundle")
        log.info(f"Pruned {len(orphans)} orphan files from dataset: {self.__repo_id}")

    def publish_release(self, dataset_version: DatasetVersion, snapshot_date: SnapshotDate) -> None:
        refs: GitRefs = self.__api.list_repo_refs(self.__repo_id, repo_type="dataset")
        head: str = self.__main_head(refs)
        tag: str = self.__release_tag(dataset_version, snapshot_date, {t.name for t in refs.tags})
        self.__api.create_tag(self.__repo_id, repo_type="dataset", tag=tag, revision=head,
                              tag_message=f"Dataset {dataset_version}, snapshot {snapshot_date.isoformat()}")
        log.info(f"Created release tag: {tag}")
        self.__point_major_branch(refs, head, dataset_version)

    def has_release(self, snapshot_date: SnapshotDate) -> bool:
        refs: GitRefs = self.__api.list_repo_refs(self.__repo_id, repo_type="dataset")
        pattern: re.Pattern[str] = re.compile(rf"v\d+\.\d+-{re.escape(snapshot_date.isoformat())}(-\d+)?")
        return any(pattern.fullmatch(tag.name) for tag in refs.tags)

    def move_major_branch(self, dataset_version: DatasetVersion) -> None:
        refs: GitRefs = self.__api.list_repo_refs(self.__repo_id, repo_type="dataset")
        self.__point_major_branch(refs, self.__main_head(refs), dataset_version)

    @staticmethod
    def __main_head(refs: GitRefs) -> str:
        return next(branch.target_commit for branch in refs.branches if branch.name == "main")

    def __point_major_branch(self, refs: GitRefs, head: str, dataset_version: DatasetVersion) -> None:
        major_branch: str = f"v{dataset_version.split('.')[0]}"
        if any(branch.name == major_branch for branch in refs.branches):
            self.__api.delete_branch(self.__repo_id, repo_type="dataset", branch=major_branch)
        self.__api.create_branch(self.__repo_id, repo_type="dataset", branch=major_branch, revision=head)
        log.info(f"Pointed branch {major_branch} at {head}")

    def list_snapshot_folders(self) -> list[HuggingFaceFolder]:
        files: list[RepoFile | RepoFolder] = list(self.__api.list_repo_tree(
            self.__repo_id, repo_type="dataset", path_in_repo="history"))
        folders: list[RepoFolder] = [f for f in files if isinstance(f, RepoFolder)]
        return [HuggingFaceFolder(f.path) for f in folders]

    def download_file(self, file_path: str) -> Path:
        return Path(self.__api.hf_hub_download(repo_id=self.__repo_id, filename=file_path, repo_type="dataset"))

    def download_packages(self) -> Path:
        return Path(self.__api.snapshot_download(repo_id=self.__repo_id, repo_type="dataset",
                                                 allow_patterns="packages/*"))

    def verify_write_access(self) -> None:
        """Fail fast if the configured credentials cannot write to the dataset.

        Called by the `info` step as a preflight check and again by `upload_dataset`
        before it pushes anything."""
        try:
            self.__api.auth_check(self.__repo_id, repo_type="dataset", write=True)
        except (RepositoryNotFoundError, HfHubHTTPError) as e:
            status_code = getattr(getattr(e, "response", None), "status_code", None)
            if status_code in (401, 403):
                raise PermissionError(f"HuggingFace unauthorized: {self.__repo_id}") from e
            raise

    @staticmethod
    def __release_tag(dataset_version: DatasetVersion, snapshot_date: SnapshotDate, existing_tags: set[str]) -> str:
        base: str = f"v{dataset_version}-{snapshot_date.isoformat()}"
        tag: str = base
        suffix: int = 2
        while tag in existing_tags:
            tag = f"{base}-{suffix}"
            suffix += 1
        return tag

    def __local_repo_files(self, bundle_dir: Path) -> set[str]:
        local_files: set[str] = set()
        for top in self.__synced_dirs:
            local_files.update(self.__local_files(bundle_dir, top))
        return local_files

    @staticmethod
    def __local_files(bundle_dir: Path, top: str) -> set[str]:
        top_dir: Path = bundle_dir / top
        if not top_dir.exists():
            return set()
        return {file.relative_to(bundle_dir).as_posix() for file in top_dir.rglob("*") if file.is_file()}

    def __remote_lfs_files(self, top: str) -> set[str]:
        try:
            return {entry.path for entry in self.__api.list_repo_tree(
                self.__repo_id, repo_type="dataset", path_in_repo=top, recursive=True)
                if isinstance(entry, RepoFile) and entry.lfs is not None}
        except EntryNotFoundError:
            return set()

    def __remote_orphans(self, local_files: set[str]) -> list[str]:
        orphans: list[str] = []
        for top in self.__synced_dirs:
            try:
                tree: Iterable[RepoFile | RepoFolder] = self.__api.list_repo_tree(
                    self.__repo_id, repo_type="dataset", path_in_repo=top, recursive=True)
            except EntryNotFoundError:
                log.info(f"Remote folder not found, nothing to prune: {top}")
                continue
            for entry in tree:
                if isinstance(entry, RepoFile) and entry.path not in local_files:
                    orphans.append(entry.path)
        return orphans
