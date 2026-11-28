from io import BytesIO

import pytest
from PIL import Image

from lectoria.domain.schemas import EvidenceKind
from lectoria.infrastructure.evidence_files import InvalidEvidenceFile, validate_upload


def image_bytes(format_name: str) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (4, 4), "white").save(buffer, format=format_name)
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("filename", "media_type", "format_name"),
    [("page.png", "image/png", "PNG"), ("page.jpg", "image/jpeg", "JPEG")],
)
def test_valid_images_are_decoded(
    filename: str, media_type: str, format_name: str
) -> None:
    data = image_bytes(format_name)
    result = validate_upload(
        filename=filename, declared_type=media_type, data=data, max_bytes=10000
    )
    assert result.kind == EvidenceKind.IMAGE
    assert result.media_type == media_type


def test_fake_image_and_mismatched_type_are_rejected() -> None:
    with pytest.raises(InvalidEvidenceFile):
        validate_upload(
            filename="page.png",
            declared_type="image/png",
            data=b"not an image",
            max_bytes=100,
        )
    with pytest.raises(InvalidEvidenceFile) as exc:
        validate_upload(
            filename="page.png",
            declared_type="image/jpeg",
            data=image_bytes("PNG"),
            max_bytes=10000,
        )
    assert exc.value.status_code == 415


def test_mp3_frames_are_parsed_and_invalid_audio_rejected() -> None:
    # Synthetic MPEG1 Layer III frames; no real voice or school data.
    frame = b"\xff\xfb\x90\x64" + bytes(413)
    result = validate_upload(
        filename="reading.mp3",
        declared_type="audio/mpeg",
        data=frame * 10,
        max_bytes=10000,
    )
    assert result.kind == EvidenceKind.AUDIO
    assert result.media_type == "audio/mpeg"
    with pytest.raises(InvalidEvidenceFile):
        validate_upload(
            filename="reading.mp3",
            declared_type="audio/mpeg",
            data=b"ID3 not enough data",
            max_bytes=10000,
        )


def test_empty_oversized_and_unsupported_files_are_rejected() -> None:
    with pytest.raises(InvalidEvidenceFile):
        validate_upload(
            filename="page.png", declared_type="image/png", data=b"", max_bytes=10
        )
    with pytest.raises(InvalidEvidenceFile) as exc:
        validate_upload(
            filename="page.png", declared_type="image/png", data=b"a" * 11, max_bytes=10
        )
    assert exc.value.status_code == 413
    with pytest.raises(InvalidEvidenceFile) as exc:
        validate_upload(
            filename="page.pdf",
            declared_type="application/pdf",
            data=b"%PDF",
            max_bytes=10,
        )
    assert exc.value.status_code == 415
