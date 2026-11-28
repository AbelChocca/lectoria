"""Printable, private A4 worksheet rendering."""

import os
import re
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    CondPageBreak,
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from lectoria.application.scientific_retriever import ScientificEvidence
from lectoria.domain.schemas import WorksheetPlan

_LEADING_NUMBERING = re.compile(r"^\s*\d+\s*[.):-]\s*")


def _format_paragraph_text(text: str) -> str:
    """Normalize literal/actual newlines and escape XML for ReportLab Paragraph."""
    normalized = text.replace("\\r\\n", "\n").replace("\\n", "\n").strip()
    return escape(normalized).replace("\n", "<br/>")


def _clean_exercise_prompt(prompt: str) -> str:
    """Strip duplicate leading numbering before prepending the canonical index."""
    cleaned = _LEADING_NUMBERING.sub("", prompt.strip(), count=1)
    return _format_paragraph_text(cleaned or prompt)


class WorksheetPdfRenderer:
    def render(
        self,
        plan: WorksheetPlan,
        *,
        destination: Path,
        worksheet_id: str,
        student_name: str,
        grade_level: str,
        session_date: date,
        sources: dict[str, ScientificEvidence],
    ) -> None:
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        base_styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "LectoriaTitle",
            parent=base_styles["Title"],
            fontSize=16,
            leading=20,
            textColor=colors.HexColor("#111111"),
            spaceAfter=4,
        )
        meta_style = ParagraphStyle(
            "LectoriaMeta",
            parent=base_styles["Normal"],
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#222222"),
        )
        section_style = ParagraphStyle(
            "LectoriaSection",
            parent=base_styles["Heading2"],
            fontSize=11.5,
            leading=15,
            textColor=colors.HexColor("#111111"),
            spaceBefore=4,
            spaceAfter=2,
        )
        body_style = ParagraphStyle(
            "LectoriaBody",
            parent=base_styles["BodyText"],
            fontSize=10,
            leading=13.5,
            textColor=colors.HexColor("#111111"),
        )
        exercise_style = ParagraphStyle(
            "LectoriaExercise",
            parent=base_styles["Heading3"],
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#111111"),
            spaceBefore=2,
            spaceAfter=2,
        )
        line_color = colors.HexColor("#444444")
        story = [
            Paragraph("Lectoria · Ficha de lectoescritura", title_style),
            Paragraph(
                f"Estudiante: {escape(student_name)} &nbsp;&nbsp; "
                f"Grado: {escape(grade_level)} &nbsp;&nbsp; "
                f"Fecha: {session_date.isoformat()}",
                meta_style,
            ),
            Spacer(1, 4 * mm),
            Paragraph(
                f"Nuestro reto de hoy: {_format_paragraph_text(plan.objective)}",
                section_style,
            ),
            Paragraph(
                f"¿Qué vamos a hacer?: {_format_paragraph_text(plan.instructions)}",
                body_style,
            ),
            Spacer(1, 3 * mm),
        ]
        for number, exercise in enumerate(plan.exercises, 1):
            story.append(CondPageBreak(20 * mm))
            story.append(
                Paragraph(
                    f"{number}. {_clean_exercise_prompt(exercise.prompt)}",
                    exercise_style,
                )
            )
            story.append(Spacer(1, 2 * mm))
            for _ in range(exercise.response_lines):
                story.extend(
                    [
                        Spacer(1, 5.5 * mm),
                        HRFlowable(width="100%", thickness=0.6, color=line_color),
                    ]
                )
            story.append(Spacer(1, 4 * mm))
        story.append(CondPageBreak(30 * mm))
        story.extend(
            [
                Paragraph("Observaciones del docente", section_style),
                Spacer(1, 1.5 * mm),
            ]
        )
        for _ in range(4):
            story.extend(
                [
                    Spacer(1, 5.5 * mm),
                    HRFlowable(width="100%", thickness=0.6, color=line_color),
                ]
            )
        document = SimpleDocTemplate(
            str(destination),
            pagesize=A4,
            leftMargin=16 * mm,
            rightMargin=16 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
        )

        def footer(canvas, _document):
            canvas.saveState()
            canvas.setFont("Helvetica", 8)
            canvas.drawString(
                18 * mm,
                11 * mm,
                f"Página {canvas.getPageNumber()}",
            )
            canvas.restoreState()

        document.build(story, onFirstPage=footer, onLaterPages=footer)
        os.chmod(destination, 0o600)
        validate_worksheet_pdf(destination, worksheet_id)


def validate_worksheet_pdf(path: Path, worksheet_id: str) -> None:
    """Reject incomplete, malformed, oversized or non-A4 PDF output."""
    try:
        if not path.is_file() or not 100 <= path.stat().st_size <= 5_000_000:
            raise ValueError("Invalid PDF size")
        with pymupdf.open(path) as document:
            if not document.is_pdf or not 1 <= document.page_count <= 12:
                raise ValueError("Invalid PDF document")
            for page in document:
                if (
                    abs(page.rect.width - A4[0]) > 1
                    or abs(page.rect.height - A4[1]) > 1
                    or not page.get_text().strip()
                ):
                    raise ValueError("Invalid worksheet page")
    except Exception:
        raise OSError("Worksheet PDF is invalid") from None
