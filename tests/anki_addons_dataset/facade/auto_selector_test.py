from datetime import date
from typing import Optional
from unittest.mock import Mock

import pytest
from _pytest.logging import LogCaptureFixture

from anki_addons_dataset.common.data_types import SnapshotDate
from anki_addons_dataset.common.working_dir import WorkingDir, SnapshotDir
from anki_addons_dataset.facade.auto_selector import AutoChoice, AutoSelector

TODAY: SnapshotDate = SnapshotDate(date(2027, 1, 15))


def __full(working_dir: WorkingDir, day: str) -> None:
    working_dir.get_snapshot_dir(SnapshotDate(date.fromisoformat(day))).create()


def __incremental(working_dir: WorkingDir, day: str) -> None:
    snapshot_dir: SnapshotDir = working_dir.get_snapshot_dir(SnapshotDate(date.fromisoformat(day))).create()
    snapshot_dir.get_incremental_file().write_text('{"base": "2027-01-01", "changed": []}')


def __select_or_none(working_dir: WorkingDir, released: set[str], today: SnapshotDate = TODAY) -> Optional[AutoChoice]:
    client: Mock = Mock()
    client.has_release.side_effect = lambda snapshot_date: snapshot_date.isoformat() in released
    return AutoSelector(working_dir, client).select(today)


def __select(working_dir: WorkingDir, released: set[str], today: SnapshotDate = TODAY) -> AutoChoice:
    choice: Optional[AutoChoice] = __select_or_none(working_dir, released, today)
    assert choice is not None
    return choice


def test_an_empty_history_needs_a_release(working_dir: WorkingDir):
    choice: AutoChoice = __select(working_dir, set())

    assert (choice.meta, choice.snapshot_date) == ("monthly", TODAY)


def test_a_released_month_gets_a_daily_update(working_dir: WorkingDir, caplog: LogCaptureFixture):
    __full(working_dir, "2027-01-01")
    __incremental(working_dir, "2027-01-14")

    with caplog.at_level("INFO"):
        choice: AutoChoice = __select(working_dir, {"2027-01-01"})

    assert (choice.meta, choice.snapshot_date) == ("daily", TODAY)
    assert "auto → daily 2027-01-15" in caplog.text


def test_a_released_full_snapshot_of_today_needs_nothing(working_dir: WorkingDir, caplog: LogCaptureFixture):
    __full(working_dir, TODAY.isoformat())

    with caplog.at_level("INFO"):
        choice: Optional[AutoChoice] = __select_or_none(working_dir, {TODAY.isoformat()})

    assert choice is None
    assert "auto → nothing to do: the full snapshot 2027-01-15 is released" in caplog.text


def test_a_new_month_gets_a_release(working_dir: WorkingDir):
    __full(working_dir, "2026-12-01")
    __incremental(working_dir, "2026-12-31")

    choice: AutoChoice = __select(working_dir, {"2026-12-01"})

    assert (choice.meta, choice.snapshot_date) == ("monthly", TODAY)
    assert "no full snapshot for 2027-01" in choice.reason


def test_an_unreleased_full_snapshot_is_released_again(working_dir: WorkingDir):
    __full(working_dir, "2026-12-01")
    __full(working_dir, "2027-01-01")

    choice: AutoChoice = __select(working_dir, {"2026-12-01"})

    assert (choice.meta, choice.snapshot_date) == ("monthly", SnapshotDate(date(2027, 1, 1)))


def test_an_unreleased_full_snapshot_of_last_month_is_released_first(working_dir: WorkingDir):
    __full(working_dir, "2026-12-01")

    choice: AutoChoice = __select(working_dir, set())

    assert (choice.meta, choice.snapshot_date) == ("monthly", SnapshotDate(date(2026, 12, 1)))


def test_an_unreleased_full_snapshot_followed_by_a_newer_one_is_an_error(working_dir: WorkingDir):
    __full(working_dir, "2027-01-01")
    __incremental(working_dir, "2027-01-02")

    with pytest.raises(ValueError, match="2027-01-01 has no release tag"):
        __select(working_dir, set())


def test_incremental_snapshots_are_not_releases(working_dir: WorkingDir):
    __incremental(working_dir, "2027-01-02")

    choice: AutoChoice = __select(working_dir, set())

    assert (choice.meta, choice.snapshot_date) == ("monthly", TODAY)
