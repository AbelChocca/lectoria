"""Private local file storage for validated school evidence."""

import os
from pathlib import Path
from uuid import UUID


class LocalEvidenceStorage:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir.resolve()

    def save(
        self, assessment_id: UUID, evidence_id: UUID, extension: str, data: bytes
    ) -> Path:
        directory = self.base_dir / str(assessment_id)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / f"{evidence_id}{extension}"
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
        except OSError:
            path.unlink(missing_ok=True)
            raise
        return path

    def remove(self, paths: list[Path]) -> None:
        for path in paths:
            path.unlink(missing_ok=True)
            try:
                path.parent.rmdir()
            except OSError:
                pass
