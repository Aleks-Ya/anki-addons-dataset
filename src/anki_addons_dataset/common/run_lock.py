import fcntl
import os
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import IO, Optional


class RunLock:
    def __init__(self, lock_file: Path) -> None:
        self.__lock_file: Path = lock_file
        self.__file: Optional[IO[str]] = None

    def __enter__(self) -> 'RunLock':
        self.__lock_file.parent.mkdir(parents=True, exist_ok=True)
        file: IO[str] = self.__lock_file.open("a+")
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            file.seek(0)
            holder: str = file.read().strip()
            file.close()
            raise RuntimeError(f"Another anki-addons-dataset run holds {self.__lock_file} ({holder}): "
                               f"wait for it to finish") from None
        file.seek(0)
        file.truncate()
        file.write(f"pid {os.getpid()}, started {datetime.now():%Y-%m-%d %H:%M:%S}\n")
        file.flush()
        self.__file = file
        return self

    def __exit__(self, exc_type: Optional[type[BaseException]], exc: Optional[BaseException],
                 traceback: Optional[TracebackType]) -> None:
        if self.__file is not None:
            fcntl.flock(self.__file, fcntl.LOCK_UN)
            self.__file.close()
            self.__file = None
