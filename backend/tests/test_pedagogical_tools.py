import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pymupdf
import pytest
from reportlab.platypus.doctemplate import LayoutError

from lectoria.agents.pedagogical import (
    ToolRun,
    WorksheetGenerationError,
    build_tools,
)
from lectoria.application.scientific_retriever import (
    ScientificEvidence,
    ScientificKnowledgeRetriever,
)
from lectoria.domain.schemas import (
    AssessmentRead,
    Finding,
    WorksheetExercise,
    WorksheetPlan,
)
from lectoria.infrastructure.knowledge_loader import load_knowledge
from lectoria.infrastructure.worksheet_pdf import WorksheetPdfRenderer


def evidence(*, direct: bool = True) -> ScientificEvidence:
    return ScientificEvidence(
        id="IES2016-04" if direct else "FRONTIERS2017-03",
        content="Lectura oral diaria de textos conectados"
        if direct
        else "Raíces morfológicas",
        source_id="IES2016" if direct else "FRONTIERS2017",
        source_url="https://example.org/source",
        title="Fuente ficticia de prueba",
        topic="fluidez",
        pedagogical_applications=["Lectura acompañada"],
        limitations=["No es diagnóstico clínico"],
        bibliography={"author": "Equipo ficticio"},
        evidence_basis="source_summary" if direct else "pedagogical_extrapolation",
        evidence_strength="moderate" if direct else None,
        access_scope="landing_page_recommendations_only" if direct else "full_article",
        relevance="direct" if direct else "indirect",
        relevance_basis="topic_or_observation",
    )


class FakeRetriever:
    def __init__(self, items):
        self.items = items
        self.calls = []

    def search(self, query, *, skill=None, modality=None, limit=None):
        self.calls.append((query, skill, limit))
        return self.items


def run_context(tmp_path: Path, items=None) -> ToolRun:
    evidence_id = uuid4()
    assessment = AssessmentRead(
        id=uuid4(),
        student_id=uuid4(),
        status="confirmed",
        findings=[
            Finding(
                category="fluidez",
                observation="Lectura oral entrecortada",
                evidence_ids=[evidence_id],
                supporting_excerpt="sol",
            )
        ],
        created_at=datetime.now(UTC),
    )
    return ToolRun(
        assessment=assessment,
        worksheet_id=uuid4(),
        student_name="Estudiante ficticio",
        grade_level="3.º",
        destination=tmp_path / "worksheet.pdf",
        retriever=FakeRetriever(items if items is not None else [evidence()]),
        renderer=WorksheetPdfRenderer(),
        deadline=float("inf"),
    )


def plan(*, source_id="IES2016-04") -> WorksheetPlan:
    return WorksheetPlan.model_validate(
        {
            "objective": "Practicar fluidez de lectura oral",
            "instructions": "Lee y responde a tu ritmo.",
            "source_ids": [source_id],
            "exercises": [
                {
                    "prompt": "Escribe con tus palabras qué ocurrió en el texto leído.",
                    "response_lines": 7,
                    "source_ids": [source_id],
                }
            ],
        }
    )


def test_tools_retrieve_then_render_readable_pdf(tmp_path: Path):
    premature = run_context(tmp_path)
    _, premature_create = build_tools(premature)
    with pytest.raises(WorksheetGenerationError, match="references_required"):
        premature_create.invoke({"plan_json": plan().model_dump_json()})

    context = run_context(tmp_path)
    match, create = build_tools(context)
    assert [match.name, create.name] == ["match_literacy_patterns", "create_worksheet"]
    result = match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    assert "IES2016-04" in result
    assert "landing_page_recommendations_only" in result
    assert context.retriever.calls == [("lectura oral", "fluidez", 5)]
    created = create.invoke(plan().model_dump())
    assert "created" in created
    assert create.invoke(plan().model_dump()) == created
    with pymupdf.open(context.destination) as pdf:
        assert pdf.page_count >= 1
        content = "\n".join(page.get_text() for page in pdf)
    for expected in (
        "Estudiante ficticio",
        "3.º",
        "Nuestro reto de hoy:",
        "¿Qué vamos a hacer?:",
        "Observaciones del docente",
        "Página 1",
        "1. Escribe",
    ):
        assert expected in content
    for hidden in (
        "Ficha/sesión",
        str(context.worksheet_id),
        "Referencias del plan",
        "IES2016-04",
        "Fuente ficticia",
        "https://example.org",
        "source_summary",
        "evidence_strength",
    ):
        assert hidden not in content
    assert context.plan is not None
    assert context.plan.source_ids == ["IES2016-04"]


def test_empty_strict_search_uses_one_unfiltered_fallback(
    tmp_path: Path, caplog
):
    context = run_context(tmp_path)
    direct = evidence().model_copy(update={"skills": ["fluidez"]})

    class EmptyStrict:
        def __init__(self):
            self.calls = []

        def search(self, query, *, skill=None, limit=5):
            self.calls.append((query, skill))
            return [] if skill else [direct]

    context.retriever = EmptyStrict()
    match, _ = build_tools(context)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        assert "IES2016-04" in match.invoke(
            {"skill": "fluidez", "pattern": "lectura oral"}
        )
    assert len(context.retriever.calls) == 2
    assert context.retriever.calls[1][1] is None
    events = [
        json.loads(record.message) for record in caplog.records
        if record.message.startswith('{"event":"worksheet_tool_result"')
    ]
    assert events[-1]["strategy"] == "fallback"


def test_real_corpus_omission_sources_produce_cited_pdf(tmp_path: Path):
    data = Path(__file__).resolve().parents[1] / "data" / "knowledge"
    report = load_knowledge(data / "knowledge_chunks.jsonl", data / "sources.json")
    documents = [
        item for item in report.documents
        if item.id in {"IES2016-03", "PLOS2020-05"}
    ]
    assert len(documents) == 2

    class CorpusStore:
        def search(self, query, *, limit, filters=None):
            return [
                (item, 0.2)
                for item in documents
                if not filters or all(item.metadata.get(key) for key in filters)
            ]

    context = run_context(tmp_path)
    context.retriever = ScientificKnowledgeRetriever(CorpusStore())
    match, create = build_tools(context)
    response = match.invoke(
        {
            "skill": "omisión de letras",
            "pattern": "omisiones de letras en palabras escritas",
        }
    )
    assert "IES2016-03" in response
    assert "PLOS2020-05" in response
    cited = WorksheetPlan(
        objective="Practicar escritura de palabras",
        instructions="Escribe y revisa cada palabra con tu docente.",
        source_ids=["IES2016-03", "PLOS2020-05"],
        exercises=[
            WorksheetExercise(
                prompt="Escribe una palabra y revísala letra por letra.",
                source_ids=["IES2016-03", "PLOS2020-05"],
            )
        ],
    )
    create.invoke({"plan_json": cited.model_dump_json()})
    assert context.plan is not None
    assert context.plan.source_ids == ["IES2016-03", "PLOS2020-05"]
    with pymupdf.open(context.destination) as pdf:
        content = "\n".join(page.get_text() for page in pdf)
        assert "Nuestro reto de hoy:" in content
        assert "IES2016-03" not in content
        assert "PLOS2020-05" not in content


def test_rejects_invented_and_indirect_only_references(tmp_path: Path):
    context = run_context(tmp_path)
    match, create = build_tools(context)
    match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    with pytest.raises(WorksheetGenerationError, match="invalid_references"):
        create.invoke({"plan_json": plan(source_id="INVENTED-01").model_dump_json()})
    assert not context.destination.exists()

    indirect = run_context(tmp_path, [evidence(direct=False)])
    match, _ = build_tools(indirect)
    with pytest.raises(WorksheetGenerationError, match="references_required"):
        match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    assert not indirect.destination.exists()

    mixed = run_context(tmp_path, [evidence(direct=True), evidence(direct=False)])
    match, create = build_tools(mixed)
    match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    with pytest.raises(WorksheetGenerationError, match="references_required"):
        create.invoke(plan(source_id="FRONTIERS2017-03").model_dump())
    assert not mixed.destination.exists()


@pytest.mark.parametrize(
    ("objective", "expected_reason"),
    [
        ("Diagnóstico de dislexia", "diagnostic_claim"),
        ("El estudiante presenta dislexia leve", "diagnostic_claim"),
        ("Alta probabilidad clínica de dislexia", "clinical_probability"),
        ("Este ejercicio cura la dislexia", "therapeutic_promise"),
        ("No es un diagnóstico, pero presenta dislexia", "diagnostic_claim"),
    ],
)
def test_rejects_clinical_claim(tmp_path: Path, caplog, objective, expected_reason):
    context = run_context(tmp_path)
    match, create = build_tools(context)
    match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    unsafe = plan().model_copy(update={"objective": objective})
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError, match="clinical_claim"):
            create.invoke(unsafe.model_dump())
    entries = [
        json.loads(record.message)
        for record in caplog.records
        if record.message.startswith('{"event":"worksheet_generation_failed"')
    ]
    assert entries[-1]["code"] == "clinical_claim"
    assert entries[-1]["reason"] == expected_reason
    assert objective not in caplog.text


@pytest.mark.parametrize(
    "safe_text",
    [
        "Acompañamiento pedagógico: no constituye un diagnóstico de dislexia.",
        "Actividad práctica sin fines de diagnóstico clínico.",
        (
            "Práctica de lectura; no diagnostica dislexia ni atribuye "
            "probabilidades clínicas."
        ),
    ],
)
def test_allows_explicit_negations_and_non_diagnostic_mentions(
    tmp_path: Path, safe_text
):
    context = run_context(tmp_path)
    match, create = build_tools(context)
    match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    safe_plan = plan().model_copy(update={"instructions": safe_text})
    result = create.invoke(safe_plan.model_dump())
    assert "created" in result
    assert context.destination.is_file()


@pytest.mark.parametrize("error", [OSError("synthetic"), LayoutError("synthetic")])
def test_renderer_failure_never_marks_plan_ready(tmp_path: Path, error):
    context = run_context(tmp_path)

    class BrokenRenderer:
        def render(self, *args, **kwargs):
            raise error

    context.renderer = BrokenRenderer()
    match, create = build_tools(context)
    match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    with pytest.raises(WorksheetGenerationError, match="pdf_error"):
        create.invoke({"plan_json": plan().model_dump_json()})
    assert context.plan is None
    assert not context.rendered


def test_long_plan_flows_across_a4_pages(tmp_path: Path):
    context = run_context(tmp_path)
    prompt = ("Lee el texto y escribe lo que observaste. " * 20)[:900]
    exercises = [
        WorksheetExercise(
            prompt=f"Ejercicio {index}: {prompt}",
            response_lines=12,
            source_ids=["IES2016-04"],
        )
        for index in range(1, 7)
    ]
    long_plan = plan().model_copy(update={"exercises": exercises})
    WorksheetPdfRenderer().render(
        long_plan,
        destination=context.destination,
        worksheet_id=str(context.worksheet_id),
        student_name=context.student_name,
        grade_level=context.grade_level,
        session_date=datetime.now(UTC).date(),
        sources={"IES2016-04": evidence()},
    )
    with pymupdf.open(context.destination) as pdf:
        assert pdf.page_count >= 3
        text = "\n".join(page.get_text() for page in pdf)
        for page in pdf:
            assert f"Página {page.number + 1}" in page.get_text()
            assert round(page.rect.width) == 595
            assert round(page.rect.height) == 842
    for index in range(1, 7):
        assert f"Ejercicio {index}" in text
    assert "Observaciones del docente" in text


def test_plan_rejects_excessive_content_and_references():
    payload = plan().model_dump()
    payload["source_ids"] = ["IES2016-04"] * 9
    with pytest.raises(ValueError):
        WorksheetPlan.model_validate(payload)
    payload = plan().model_dump()
    payload["exercises"] = [
        {
            "prompt": "😀" * 1000,
            "response_lines": 12,
            "expected_answer": "😀" * 500,
            "source_ids": ["IES2016-04"],
        }
        for _ in range(6)
    ]
    with pytest.raises(ValueError, match="PDF content limit"):
        WorksheetPlan.model_validate(payload)


def test_tool_rejects_oversized_json_before_parsing(tmp_path: Path):
    context = run_context(tmp_path)
    _, create = build_tools(context)
    with pytest.raises(WorksheetGenerationError, match="invalid_plan"):
        create.invoke({"plan_json": " " * 20_001})


@pytest.mark.parametrize(
    ("bad_payload", "expected_loc", "expected_type"),
    [
        (
            {
                "instructions": "Lee y responde.",
                "source_ids": ["IES2016-04"],
                "exercises": [
                    {"prompt": "Escribe una palabra.", "source_ids": ["IES2016-04"]}
                ],
            },
            "objective",
            "missing",
        ),
        (
            {
                "objective": "Practicar fluidez",
                "instructions": "Lee y responde.",
                "source_ids": ["IES2016-04"],
                "exercises": [
                    {
                        "prompt": "Escribe una palabra.",
                        "response_lines": "cinco",
                        "source_ids": ["IES2016-04"],
                    }
                ],
            },
            "exercises.0.response_lines",
            "int_parsing",
        ),
        (
            {
                "objective": "Practicar fluidez",
                "instructions": "Lee y responde.",
                "source_ids": ["IES2016-04"],
                "exercises": [
                    {"prompt": f"Ejercicio {i}", "source_ids": ["IES2016-04"]}
                    for i in range(7)
                ],
            },
            "exercises",
            "too_long",
        ),
    ],
)
def test_tool_rejects_invalid_structured_plans_with_safe_diagnostics(
    tmp_path: Path, caplog, bad_payload, expected_loc, expected_type
):
    context = run_context(tmp_path)
    match, create = build_tools(context)
    match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError, match="invalid_plan"):
            create.invoke(bad_payload)
    entries = [
        json.loads(record.message)
        for record in caplog.records
        if record.message.startswith('{"event":"worksheet_generation_failed"')
    ]
    assert entries[-1]["stage"] == "tool"
    assert entries[-1]["code"] == "invalid_plan"
    assert entries[-1]["error_count"] >= 1
    assert {"loc": expected_loc, "type": expected_type} in entries[-1][
        "validation_errors"
    ]


def test_match_literacy_patterns_limits_context_to_top_three_sources(tmp_path: Path):
    items = [
        evidence(direct=False).model_copy(update={"id": "IND-1"}),
        evidence(direct=False).model_copy(update={"id": "IND-2"}),
        evidence(direct=True).model_copy(update={"id": "DIR-1"}),
        evidence(direct=True).model_copy(update={"id": "DIR-2"}),
        evidence(direct=True).model_copy(update={"id": "DIR-3"}),
    ]
    context = run_context(tmp_path, items)
    match, _ = build_tools(context)
    payload = json.loads(match.invoke({"skill": "fluidez", "pattern": "lectura oral"}))
    assert [item["id"] for item in payload] == ["DIR-1", "DIR-2", "DIR-3"]
    for item in payload:
        assert item["pedagogical_applications"]
        assert item["bibliography"]
        assert item["limitations"]


def test_pdf_strips_duplicate_numbering_and_literal_newlines(tmp_path: Path):
    context = run_context(tmp_path)
    custom_plan = WorksheetPlan(
        objective="Practicar sílabas con pl",
        instructions="Lee despacio.\\nCompleta cada espacio.",
        source_ids=["IES2016-04"],
        exercises=[
            WorksheetExercise(
                prompt="1. Primera línea\\nSegunda línea",
                response_lines=4,
                source_ids=["IES2016-04"],
            ),
            WorksheetExercise(
                prompt="2) Otra actividad\nCon salto",
                response_lines=4,
                source_ids=["IES2016-04"],
            ),
            WorksheetExercise(
                prompt="3 - Tercera actividad",
                response_lines=4,
                source_ids=["IES2016-04"],
            ),
        ],
    )
    WorksheetPdfRenderer().render(
        custom_plan,
        destination=context.destination,
        worksheet_id=str(context.worksheet_id),
        student_name=context.student_name,
        grade_level=context.grade_level,
        session_date=datetime.now(UTC).date(),
        sources={"IES2016-04": evidence()},
    )
    with pymupdf.open(context.destination) as pdf:
        assert 1 <= pdf.page_count <= 2
        text = "\n".join(page.get_text() for page in pdf)
        for page in pdf:
            assert round(page.rect.width) == 595
            assert round(page.rect.height) == 842
    assert "1. Primera línea" in text
    assert "Segunda línea" in text
    assert "2. Otra actividad" in text
    assert "3. Tercera actividad" in text
    assert "1. 1." not in text
    assert "2. 2)" not in text
    assert "3. 3 -" not in text
    assert "\\n" not in text
