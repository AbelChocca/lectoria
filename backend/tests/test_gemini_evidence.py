import base64
from uuid import uuid4

import pytest
from pydantic import SecretStr

from lectoria.domain.evidence import EvidenceInput
from lectoria.domain.schemas import EvidenceKind, ExtractedContent
from lectoria.infrastructure import gemini_evidence
from lectoria.infrastructure.config import Settings
from lectoria.infrastructure.gemini_evidence import (
    GeminiEvidenceAdapter,
    GeminiProcessingError,
)


class FakeRunnable:
    def __init__(self, response: dict) -> None:
        self.response = response
        self.messages = None

    def invoke(self, messages):
        self.messages = messages
        return self.response


def test_gemini_adapter_is_lazy_and_sends_audio_as_base64(monkeypatch) -> None:
    captured = {}
    runnable = FakeRunnable(
        {
            "response_text": "sol",
            "extraction_confidence": "partial",
            "observations": [],
            "warnings": [],
            "requires_teacher_review": True,
        }
    )

    class FakeChatModel:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def with_structured_output(self, schema, method):
            assert schema is ExtractedContent
            assert method == "json_schema"
            return runnable

    monkeypatch.setattr(gemini_evidence, "ChatGoogleGenerativeAI", FakeChatModel)
    settings = Settings(_env_file=None, google_api_key=SecretStr("fake-key"))
    adapter = GeminiEvidenceAdapter(settings)
    assert captured == {}
    item = EvidenceInput(
        id=uuid4(),
        kind=EvidenceKind.AUDIO,
        media_type="audio/mpeg",
        data=b"synthetic mp3 bytes",
        extension=".mp3",
    )
    result = adapter.analyze(
        item, teacher_context="Clase ficticia", task_instructions="Leer sol"
    )
    assert result.response_text == "sol"
    assert captured["model"] == settings.gemini_model
    assert captured["google_api_key"] == "fake-key"
    assert captured["vertexai"] is False
    parts = runnable.messages[1].content
    assert parts[1]["type"] == "file"
    assert parts[1]["mime_type"] == "audio/mpeg"
    assert base64.b64decode(parts[1]["data"]) == b"synthetic mp3 bytes"
    assert "teacher_supplied_task_instructions" in parts[0]["text"]
    assert "fake-key" not in str(runnable.messages)


def test_gemini_adapter_rejects_missing_key_and_invalid_output(monkeypatch) -> None:
    item = EvidenceInput(
        id=uuid4(), kind=EvidenceKind.TEXT, media_type="text/plain", text="sol"
    )
    adapter = GeminiEvidenceAdapter(Settings(_env_file=None, google_api_key=None))
    with pytest.raises(GeminiProcessingError) as exc:
        adapter.analyze(item, teacher_context=None, task_instructions=None)
    assert exc.value.code == "authentication_error"

    class FakeChatModel:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema, method):
            return FakeRunnable({"observations": [{"category": "bad"}]})

    monkeypatch.setattr(gemini_evidence, "ChatGoogleGenerativeAI", FakeChatModel)
    adapter = GeminiEvidenceAdapter(
        Settings(_env_file=None, google_api_key=SecretStr("fake-key"))
    )
    with pytest.raises(GeminiProcessingError) as exc:
        adapter.analyze(item, teacher_context=None, task_instructions=None)
    assert exc.value.code == "invalid_response"
    assert "fake-key" not in str(exc.value)


def test_completed_worksheet_image_reuses_multimodal_adapter(monkeypatch) -> None:
    runnable = FakeRunnable(
        {"extraction_confidence": "uncertain", "observations": []}
    )

    class FakeChatModel:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, schema, method):
            return runnable

    monkeypatch.setattr(gemini_evidence, "ChatGoogleGenerativeAI", FakeChatModel)
    adapter = GeminiEvidenceAdapter(
        Settings(_env_file=None, google_api_key=SecretStr("fake-key"))
    )
    item = EvidenceInput(
        id=uuid4(), kind=EvidenceKind.WORKSHEET, media_type="image/png",
        data=b"synthetic image bytes", extension=".png",
    )
    result = adapter.analyze(
        item, teacher_context="Observación ficticia", task_instructions=None
    )
    assert result.observations == []
    parts = runnable.messages[1].content
    assert parts[1]["mime_type"] == "image/png"
    assert base64.b64decode(parts[1]["data"]) == b"synthetic image bytes"
    assert '"kind": "worksheet"' in parts[0]["text"]
