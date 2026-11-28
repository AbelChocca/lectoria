"""Validate uploaded media by bytes, not only filename or declared MIME type."""

import warnings
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from mutagen import MutagenError
from mutagen.mp3 import MP3
from PIL import Image, UnidentifiedImageError

from lectoria.domain.schemas import EvidenceKind


class InvalidEvidenceFile(ValueError):
    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class ValidatedFile:
    kind: EvidenceKind
    media_type: str
    extension: str
    data: bytes


def validate_upload(
    *, filename: str | None, declared_type: str | None, data: bytes, max_bytes: int
) -> ValidatedFile:
    if not data:
        raise InvalidEvidenceFile("The uploaded file is empty")
    if len(data) > max_bytes:
        raise InvalidEvidenceFile("Evidence file exceeds the size limit", 413)

    extension = Path(filename or "").suffix.lower()
    declared = (declared_type or "").lower().split(";", maxsplit=1)[0].strip()
    if extension in {".jpg", ".jpeg", ".png"}:
        expected = "image/png" if extension == ".png" else "image/jpeg"
        if declared != expected:
            raise InvalidEvidenceFile("File extension and media type do not match", 415)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(data)) as image:
                    if image.format != ("PNG" if extension == ".png" else "JPEG"):
                        raise InvalidEvidenceFile(
                            "File content does not match its format", 415
                        )
                    if image.width * image.height > 20_000_000:
                        raise InvalidEvidenceFile(
                            "Image dimensions exceed the limit", 413
                        )
                    image.verify()
                with Image.open(BytesIO(data)) as image:
                    image.load()
        except (
            UnidentifiedImageError,
            OSError,
            SyntaxError,
            Image.DecompressionBombWarning,
            Image.DecompressionBombError,
        ) as exc:
            raise InvalidEvidenceFile("Invalid image content") from exc
        return ValidatedFile(EvidenceKind.IMAGE, expected, extension, data)

    if extension == ".mp3":
        if declared not in {"audio/mpeg", "audio/mp3"}:
            raise InvalidEvidenceFile("File extension and media type do not match", 415)
        try:
            audio = MP3(BytesIO(data))
            if not 0 < audio.info.length <= 300:
                raise InvalidEvidenceFile(
                    "Audio duration must be under five minutes", 413
                )
        except (MutagenError, OSError) as exc:
            raise InvalidEvidenceFile("Invalid MP3 content") from exc
        return ValidatedFile(EvidenceKind.AUDIO, "audio/mpeg", extension, data)

    raise InvalidEvidenceFile("Only JPG, PNG and MP3 files are supported", 415)
