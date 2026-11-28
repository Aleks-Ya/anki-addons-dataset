import os
from pathlib import Path

import pytest

from anki_addons_dataset.common.run_lock import RunLock


def test_the_lock_file_names_the_holder(tmp_path: Path):
    lock_file: Path = tmp_path / "run.lock"

    with RunLock(lock_file):
        assert lock_file.read_text().startswith(f"pid {os.getpid()}, started ")


def test_a_second_lock_fails_while_the_first_is_held(tmp_path: Path):
    lock_file: Path = tmp_path / "run.lock"

    with RunLock(lock_file), pytest.raises(RuntimeError, match=rf"holds .*run.lock \(pid {os.getpid()}, started"):
        with RunLock(lock_file):
            pass


def test_the_lock_can_be_taken_again_after_release(tmp_path: Path):
    lock_file: Path = tmp_path / "run.lock"
    with RunLock(lock_file):
        pass

    with RunLock(lock_file):
        assert lock_file.exists()


def test_a_missing_parent_dir_is_created(tmp_path: Path):
    lock_file: Path = tmp_path / "missing" / "run.lock"

    with RunLock(lock_file):
        assert lock_file.exists()
