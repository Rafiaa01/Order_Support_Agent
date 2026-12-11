from contextlib import contextmanager
from pathlib import Path
from typing import Iterator  # noqa: UP035

from filelock import FileLock


@contextmanager
def file_lock(
    file_path: Path,
    timeout: int = 10,
) -> Iterator[None]:
    """
    Acquire an exclusive lock for a file.

    Prevents multiple processes from accessing
    the same file simultaneously.
    """

    lock_path = file_path.with_suffix(
        file_path.suffix + ".lock"
    )

    lock_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    lock = FileLock(str(lock_path))

    with lock.acquire(timeout=timeout):
        yield