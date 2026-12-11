import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable  # noqa: UP035

from src.storage.file_lock import file_lock


class JSONStore:
    def __init__(
        self,
        file_path: str | Path,
        default_factory: Callable[[], Any] = dict,
    ):
        self.file_path = Path(file_path)
        self.default_factory = default_factory

        self.file_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

    def _read_unlocked(self) -> Any:
        """
        Read JSON without acquiring another lock.
        Internal use only.
        """

        if not self.file_path.exists():
            return self.default_factory()

        try:
            with self.file_path.open(
                "r",
                encoding="utf-8",
            ) as file:
                return json.load(file)

        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {self.file_path}") from exc

    def _write_unlocked(self, data: Any) -> None:
        """
        Write JSON atomically.
        Internal use only.
        """

        temp_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.file_path.parent,
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                temp_path = Path(temp_file.name)

                json.dump(
                    data,
                    temp_file,
                    indent=4,
                    ensure_ascii=False,
                )

                temp_file.flush()
                os.fsync(temp_file.fileno())

            os.replace(
                temp_path,
                self.file_path,
            )

        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

    def read(self) -> Any:
        """
        Safely read JSON data.
        """

        with file_lock(self.file_path):
            return self._read_unlocked()

    def write(self, data: Any) -> None:
        """
        Safely replace JSON data.
        """

        with file_lock(self.file_path):
            self._write_unlocked(data)

    def update(
        self,
        update_function: Callable[[Any], Any],
    ) -> Any:
        """
        Read, modify and write data under one lock.
        """

        with file_lock(self.file_path):
            data = self._read_unlocked()

            updated_data = update_function(data)

            self._write_unlocked(updated_data)

            return updated_data
