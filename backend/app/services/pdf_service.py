"""Экспорт прогнозов курса в PDF: шапка курса, сводка по уровням риска и таблица студентов."""
from datetime import datetime
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Course, ModelVersion
from app.services.course_service import list_students

# Встроенные шрифты PDF не умеют кириллицу, поэтому кладём DejaVu рядом с кодом.
FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
FONT, FONT_BOLD = "DejaVuSans", "DejaVuSans-Bold"

RISK_LABELS = {"high": "Высокий", "medium": "Средний", "low": "Низкий", "none": "Нет прогноза"}
RISK_COLORS = {"high": colors.HexColor("#d5322a"), "medium": colors.HexColor("#e0a100"),
               "low": colors.HexColor("#2e8b57"), "none": colors.HexColor("#9a9a9a")}
INK, MUTE, RULE = colors.HexColor("#1b1b1b"), colors.HexColor("#6b6b6b"), colors.HexColor("#dddddd")


def _register_fonts() -> None:
    if FONT not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(FONT, str(FONT_DIR / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont(FONT_BOLD, str(FONT_DIR / "DejaVuSans-Bold.ttf")))


def _num(v: float | None, fmt: str = "{:.0f}") -> str:
    return "—" if v is None else fmt.format(v)


def _pct(p: float | None) -> str:
    if p is None:
        return "—"
    if p > 0.99:
        return ">99%"
    if p < 0.01:
        return "<1%"
    return f"{p * 100:.0f}%"


def export_pdf(db: Session, c: Course) -> bytes:
    _register_fonts()
    rows, *_ = list_students(db, c, None, None, "risk_desc", 1, 100000)
    active = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True)))

    title = ParagraphStyle("t", fontName=FONT_BOLD, fontSize=16, leading=20, textColor=INK)
    meta = ParagraphStyle("m", fontName=FONT, fontSize=9, leading=12, textColor=MUTE)
    cell = ParagraphStyle("c", fontName=FONT, fontSize=8.5, leading=10.5, textColor=INK)
    cell_r = ParagraphStyle("cr", parent=cell, alignment=TA_RIGHT)
    head = ParagraphStyle("h", fontName=FONT_BOLD, fontSize=8.5, leading=10.5, textColor=INK)
    head_r = ParagraphStyle("hr", parent=head, alignment=TA_RIGHT)

    story = [
        Paragraph(f"Прогнозы успеваемости: {c.code} — {c.title}", title),
        Spacer(1, 4),
        Paragraph(f"LMS: {c.lms} · Семестр: {c.term} · Преподаватель: {c.teacher.full_name if c.teacher else '—'}", meta),
        Paragraph(f"Сформировано: {datetime.now().strftime('%d.%m.%Y %H:%M')} · "
                  f"Модель: {active.version + ' (' + active.algorithm + ')' if active else 'не загружена'}", meta),
        Spacer(1, 10),
    ]

    # Сводка по уровням риска
    counts = {k: sum(1 for r in rows if r.risk_level == k) for k in RISK_LABELS}
    summary = Table([[f"Всего студентов: {len(rows)}"] + [f"{RISK_LABELS[k]}: {counts[k]}" for k in ("high", "medium", "low", "none")]], hAlign="LEFT")
    summary.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), FONT, 9), ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("FONT", (0, 0), (0, 0), FONT_BOLD, 9),
        *[("TEXTCOLOR", (i, 0), (i, 0), RISK_COLORS[k]) for i, k in enumerate(("high", "medium", "low", "none"), start=1)],
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 14),
    ]))
    story += [summary, Spacer(1, 10)]

    if not rows:
        story.append(Paragraph("На курсе пока нет студентов.", meta))
    else:
        header = [Paragraph(h, head) for h in ("№", "Студент", "Email", "Риск")] + \
                 [Paragraph(h, head_r) for h in ("Вероятность", "Ср. балл", "Клики / нед.", "Дней без активности")]
        data = [header]
        for i, r in enumerate(rows, start=1):
            data.append([Paragraph(str(i), cell), Paragraph(r.full_name, cell), Paragraph(r.email, cell),
                         Paragraph(RISK_LABELS.get(r.risk_level, r.risk_level), cell),
                         Paragraph(_pct(r.probability), cell_r), Paragraph(_num(r.avg_score), cell_r),
                         Paragraph(_num(r.avg_clicks), cell_r), Paragraph(_num(r.days_since_last), cell_r)])
        widths = [10 * mm, 58 * mm, 66 * mm, 30 * mm, 26 * mm, 22 * mm, 26 * mm, 32 * mm]
        table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        style = [
            ("LINEBELOW", (0, 0), (-1, 0), 1, INK),
            ("LINEBELOW", (0, 1), (-1, -1), 0.4, RULE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        for i, r in enumerate(rows, start=1):  # цветная полоска слева у ячейки «Риск»
            style.append(("LINEBEFORE", (3, i), (3, i), 3, RISK_COLORS.get(r.risk_level, MUTE)))
        table.setStyle(TableStyle(style))
        story.append(table)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(FONT, 8)
        canvas.setFillColor(MUTE)
        canvas.drawString(15 * mm, 8 * mm, "EduPredict — прогноз риска не является оценкой и служит поводом для внимания преподавателя")
        canvas.drawRightString(landscape(A4)[0] - 15 * mm, 8 * mm, f"Стр. {doc.page}")
        canvas.restoreState()

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=14 * mm, bottomMargin=16 * mm, title=f"{c.code} — прогнозы", author="EduPredict")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
