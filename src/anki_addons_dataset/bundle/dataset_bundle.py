import hashlib
import logging
import os
import shutil
from logging import Logger
from pathlib import Path
from typing import Optional
from zipfile import ZIP_DEFLATED, ZipFile

from anki_addons_dataset.common.data_types import SnapshotDate
from anki_addons_dataset.common.file_links import FileLinks
from anki_addons_dataset.common.working_dir import WorkingDir, SnapshotDir
from anki_addons_dataset.huggingface.hugging_face import HuggingFace

log: Logger = logging.getLogger(__name__)


class DatasetBundle:
    __layout_version: str = "1"

    def __init__(self, working_dir: WorkingDir):
        self.__working_dir: WorkingDir = working_dir

    def create_bundle(self) -> None:
        bundle_dir: Path = self.__working_dir.get_bundle_dir()
        log.info(f"Creating bundle in {bundle_dir}")
        for rebuilt_dir in ("packages", "latest"):
            shutil.rmtree(bundle_dir / rebuilt_dir, ignore_errors=True)
        self.__copy_snapshots(bundle_dir)
        self.__link_packages(bundle_dir)
        self.__copy_latest_snapshot(bundle_dir)
        HuggingFace.create_dataset_card(bundle_dir)
        HuggingFace.create_git_attributes(bundle_dir)

    def __copy_snapshots(self, bundle_dir: Path):
        bundle_history_dir: Path = bundle_dir / "history"
        bundle_history_dir.mkdir(parents=True, exist_ok=True)
        fingerprint_dir: Path = bundle_dir / ".fingerprints"
        fingerprint_dir.mkdir(exist_ok=True)
        bundled_names: set[str] = set()
        for snapshot_dir in self.__working_dir.list_sampled_snapshot_dirs():
            snapshot_date: SnapshotDate = snapshot_dir.snapshot_dir_to_snapshot_date()
            if snapshot_dir.is_incremental():
                log.info(f"Skipping incremental snapshot {snapshot_date}: published only as latest/")
                continue
            base_name: str = f"{snapshot_date}"
            bundled_names.add(base_name)
            output_dir: Path = bundle_history_dir / base_name
            fingerprint_file: Path = fingerprint_dir / base_name
            fingerprint: str = self.__fingerprint(snapshot_dir)
            if output_dir.is_dir() and fingerprint_file.is_file() and fingerprint_file.read_text() == fingerprint:
                log.info(f"Keeping the bundle of unchanged snapshot {snapshot_date}")
                continue
            fingerprint_file.unlink(missing_ok=True)
            shutil.rmtree(output_dir, ignore_errors=True)
            self.__create_zip(snapshot_dir.get_raw_dir(), output_dir, "raw", snapshot_dir.get_package_dir())
            self.__create_zip(snapshot_dir.get_stage_dir(), output_dir, "stage")
            log.info(f"Copying {snapshot_dir.get_final_dir()} to {output_dir}")
            shutil.copytree(snapshot_dir.get_final_dir(), output_dir, dirs_exist_ok=True)
            src_metadata_file: Path = snapshot_dir.get_metadata_json()
            dest_metadata_file: Path = output_dir / src_metadata_file.name
            log.info(f"Copying {src_metadata_file} to {dest_metadata_file}")
            shutil.copyfile(src_metadata_file, dest_metadata_file)
            fingerprint_file.write_text(fingerprint)
        self.__remove_unbundled(bundle_history_dir, fingerprint_dir, bundled_names)

    @staticmethod
    def __remove_unbundled(bundle_history_dir: Path, fingerprint_dir: Path, bundled_names: set[str]) -> None:
        for output_dir in sorted(bundle_history_dir.iterdir()):
            if output_dir.name not in bundled_names:
                log.info(f"Removing the bundle of snapshot {output_dir.name}: it is no longer bundled")
                shutil.rmtree(output_dir)
        for fingerprint_file in fingerprint_dir.iterdir():
            if fingerprint_file.name not in bundled_names:
                fingerprint_file.unlink()

    def __fingerprint(self, snapshot_dir: SnapshotDir) -> str:
        snapshot_root: Path = snapshot_dir.get_metadata_json().parent
        digest = hashlib.sha256(self.__layout_version.encode())
        sources: list[tuple[Path, Optional[Path]]] = [
            (snapshot_dir.get_raw_dir(), snapshot_dir.get_package_dir()),
            (snapshot_dir.get_stage_dir(), None),
            (snapshot_dir.get_final_dir(), None),
            (snapshot_dir.get_metadata_json(), None)]
        for source, excluded in sources:
            for path in self.__walk(source, excluded):
                stat: os.stat_result = path.stat()
                digest.update(f"{path.relative_to(snapshot_root)}\t{stat.st_size}\t{stat.st_mtime_ns}\n".encode())
        return digest.hexdigest()

    @staticmethod
    def __walk(source: Path, excluded: Optional[Path]) -> list[Path]:
        if not source.exists():
            return []
        if not source.is_dir():
            return [source]
        paths: list[Path] = []
        for dir_path, dir_names, file_names in os.walk(source):
            current_dir: Path = Path(dir_path)
            dir_names[:] = sorted(name for name in dir_names if current_dir / name != excluded)
            paths.append(current_dir)
            paths.extend(current_dir / name for name in sorted(file_names))
        return paths

    def __link_packages(self, bundle_dir: Path) -> None:
        bundle_packages_dir: Path = bundle_dir / "packages"
        for snapshot_dir in self.__working_dir.list_sampled_snapshot_dirs():
            package_dir: Path = snapshot_dir.get_package_dir()
            for file in package_dir.glob("*/*.ankiaddon"):
                FileLinks.link_or_copy(file, bundle_packages_dir / file.relative_to(package_dir))

    def __copy_latest_snapshot(self, bundle_dir: Path):
        latest_dir: Path = bundle_dir / "latest"
        log.info(f"Copying the latest snapshot: {latest_dir}")
        latest_snapshot_dir: Optional[SnapshotDir] = self.__working_dir.get_latest_snapshot_dir()
        if not latest_snapshot_dir:
            raise ValueError("No snapshots found")
        final_dir: Path = latest_snapshot_dir.get_final_dir()
        shutil.copytree(final_dir, latest_dir)
        src_metadata_file: Path = latest_snapshot_dir.get_metadata_json()
        dest_metadata_file: Path = latest_dir / src_metadata_file.name
        log.info(f"Copying {src_metadata_file} to {dest_metadata_file}")
        shutil.copyfile(src_metadata_file, dest_metadata_file)

    @staticmethod
    def __create_zip(source_dir: Path, output_dir: Path, output_base_name: str,
                     excluded_dir: Optional[Path] = None) -> None:
        zip_file: Path = output_dir / f"{output_base_name}.zip"
        log.info(f"Creating zip: {zip_file}")
        output_dir.mkdir(parents=True, exist_ok=True)
        with ZipFile(zip_file, "w", ZIP_DEFLATED) as archive:
            for path in sorted(source_dir.rglob("*")):
                if excluded_dir is None or not path.is_relative_to(excluded_dir):
                    archive.write(path, path.relative_to(source_dir))
