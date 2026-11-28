"""Printable, private A4 worksheet rendering."""

import os
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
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
        styles = getSampleStyleSheet()
        story = [
            Paragraph("Lectoria · Ficha de lectoescritura", styles["Title"]),
            Paragraph(f"Ficha/sesión: {escape(worksheet_id)}", styles["Normal"]),
            Paragraph(
                f"Estudiante: {escape(student_name)} &nbsp;&nbsp; "
                f"Grado: {escape(grade_level)} &nbsp;&nbsp; "
                f"Fecha: {session_date.isoformat()}",
                styles["Normal"],
            ),
            Spacer(1, 7 * mm),
            Paragraph(f"Objetivo: {escape(plan.objective)}", styles["Heading2"]),
            Paragraph(
                f"Instrucciones: {escape(plan.instructions)}", styles["BodyText"]
            ),
            Spacer(1, 5 * mm),
        ]
        for number, exercise in enumerate(plan.exercises, 1):
            # Keep room for the heading and first response lines, while allowing
            # the remaining lines to flow naturally across A4 pages.
            story.append(CondPageBreak(35 * mm))
            story.append(
                Paragraph(f"{number}. {escape(exercise.prompt)}", styles["Heading3"])
            )
            story.append(Spacer(1, 4 * mm))
            for _ in range(exercise.response_lines):
                story.extend(
                    [
                        Spacer(1, 8 * mm),
                        HRFlowable(width="100%", thickness=0.5, color=colors.grey),
                    ]
                )
            story.append(Spacer(1, 6 * mm))
        story.append(CondPageBreak(55 * mm))
        story.extend(
            [
                Paragraph("Observaciones del docente", styles["Heading2"]),
                Spacer(1, 3 * mm),
            ]
        )
        for _ in range(5):
            story.extend([Spacer(1, 8 * mm), HRFlowable(width="100%", thickness=0.5)])
        story.extend(
            [
                Spacer(1, 8 * mm),
                Paragraph(
                    "Referencias del plan (IDs del corpus): "
                    + escape(", ".join(plan.source_ids)),
                    styles["Normal"],
                ),
            ]
        )
        story.append(Spacer(1, 3 * mm))
        for source_id in plan.source_ids:
            source = sources[source_id]
            story.append(
                Paragraph(
                    escape(
                        f"{source_id}: {source.title or source.source_id}. "
                        f"{source.source_url or ''}"
                    ),
                    styles["Normal"],
                )
            )
            if source.limitations:
                story.append(
                    Paragraph(
                        "Límites: " + escape("; ".join(source.limitations)),
                        styles["Normal"],
                    )
                )
            story.append(
                Paragraph(
                    "Procedencia: "
                    + escape(source.evidence_basis or "sin especificar")
                    + "; pertinencia: "
                    + escape(source.relevance)
                    + "; fuerza indicada: "
                    + escape(source.evidence_strength or "sin especificar"),
                    styles["Normal"],
                )
            )
        document = SimpleDocTemplate(
            str(destination),
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
        )

        def footer(canvas, _document):
            canvas.saveState()
            canvas.setFont("Helvetica", 8)
            canvas.drawString(
                18 * mm,
                11 * mm,
                f"Ficha/sesión: {worksheet_id} · Página {canvas.getPageNumber()}",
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
                    or worksheet_id not in page.get_text()
                ):
                    raise ValueError("Invalid worksheet page")
    except Exception:
        raise OSError("Worksheet PDF is invalid") from None
