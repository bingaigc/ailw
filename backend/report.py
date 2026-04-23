"""
backend/report.py
-----------------
Professional PDF report generator for the AI-detection & rewriting system.
Produces a Turnitin-style report containing:
  1. Overall summary table (totals, heavy / medium / safe counts, composite score)
  2. Pie chart + bar chart showing the distribution of sentence levels
  3. Before-vs-after diff section (only sentences whose rewritten text differs
     from the original are shown, highlighted by severity colour)

Dependencies: reportlab
"""

import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    Paragraph,
)
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics import renderPDF  # registers SVG/PDF renderers used by Drawing.add()


# ── Colour palette ─────────────────────────────────────────────────────────────
_C_DARK = colors.HexColor("#1a1a2e")
_C_HEAVY = colors.HexColor("#d32f2f")
_C_MEDIUM = colors.HexColor("#f57c00")
_C_SAFE = colors.HexColor("#388e3c")
_C_LIGHT_GREY = colors.HexColor("#f5f5f5")
_C_DIVIDER = colors.HexColor("#cccccc")
_C_BODY = colors.HexColor("#333333")
_C_LABEL = colors.HexColor("#555555")


def _build_styles() -> dict:
    """Return a dict of named ParagraphStyles used throughout the report."""
    base = getSampleStyleSheet()

    title = ParagraphStyle(
        "ReportTitle",
        parent=base["Title"],
        fontSize=22,
        textColor=_C_DARK,
        spaceAfter=4,
    )
    subtitle = ParagraphStyle(
        "ReportSubtitle",
        parent=base["Normal"],
        fontSize=10,
        textColor=colors.grey,
        spaceAfter=18,
    )
    section = ParagraphStyle(
        "SectionHeading",
        parent=base["Heading2"],
        fontSize=13,
        textColor=_C_DARK,
        spaceBefore=14,
        spaceAfter=6,
    )
    body = ParagraphStyle(
        "Body",
        parent=base["Normal"],
        fontSize=10,
        leading=15,
        textColor=_C_BODY,
    )
    label = ParagraphStyle(
        "Label",
        parent=base["Normal"],
        fontSize=9,
        textColor=_C_LABEL,
        leading=13,
    )
    footer = ParagraphStyle(
        "Footer",
        parent=base["Normal"],
        fontSize=8,
        textColor=colors.grey,
        alignment=1,  # centred
    )
    return {
        "title": title,
        "subtitle": subtitle,
        "section": section,
        "body": body,
        "label": label,
        "footer": footer,
    }


def _escape(text: str) -> str:
    """Escape XML/HTML special characters so ReportLab Paragraph renders them."""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# ── Chart builder ──────────────────────────────────────────────────────────────

def _build_charts(heavy: int, medium: int, safe: int) -> Drawing:
    """
    Return a single Drawing that contains both a pie chart (left side) and a
    vertical bar chart (right side) showing the heavy / medium / safe breakdown.
    """
    drawing = Drawing(460, 210)

    # ── Pie chart ───────────────────────────────────────────────────────────
    pie = Pie()
    pie.x = 40
    pie.y = 30
    pie.width = 150
    pie.height = 150

    # Use a tiny positive floor so ReportLab never tries to render a 0-value slice
    pie.data = [max(heavy, 0.0001), max(medium, 0.0001), max(safe, 0.0001)]
    pie.labels = [
        f"Heavy\n{heavy}",
        f"Medium\n{medium}",
        f"Safe\n{safe}",
    ]
    pie.slices[0].fillColor = _C_HEAVY
    pie.slices[1].fillColor = _C_MEDIUM
    pie.slices[2].fillColor = _C_SAFE
    pie.slices.strokeColor = colors.white
    pie.slices.strokeWidth = 1.5
    pie.sideLabels = True
    pie.sideLabelsOffset = 0.1

    drawing.add(pie)

    # ── Bar chart ────────────────────────────────────────────────────────────
    bar = VerticalBarChart()
    bar.x = 255
    bar.y = 35
    bar.width = 170
    bar.height = 140

    bar.data = [[heavy, medium, safe]]
    bar.categoryAxis.categoryNames = ["Heavy", "Medium", "Safe"]

    max_val = max(heavy, medium, safe, 1)
    bar.valueAxis.valueMin = 0
    bar.valueAxis.valueMax = max_val + max(1, max_val // 5)
    bar.valueAxis.valueStep = max(1, (max_val + max(1, max_val // 5)) // 5)

    bar.categoryAxis.labels.boxAnchor = "n"
    bar.categoryAxis.labels.dy = -6
    bar.categoryAxis.labels.fontSize = 9

    bar.barWidth = 30
    bar.groupSpacing = 10

    # Colour each individual bar
    bar.bars[(0, 0)].fillColor = _C_HEAVY
    bar.bars[(0, 0)].strokeColor = _C_HEAVY
    bar.bars[(0, 1)].fillColor = _C_MEDIUM
    bar.bars[(0, 1)].strokeColor = _C_MEDIUM
    bar.bars[(0, 2)].fillColor = _C_SAFE
    bar.bars[(0, 2)].strokeColor = _C_SAFE

    drawing.add(bar)
    return drawing


# ── Main entry-point ───────────────────────────────────────────────────────────

def generate_report(sentences: list) -> bytes:
    """
    Generate a PDF report from a list of sentence dicts and return the raw bytes.

    Each sentence dict is expected to contain:
        id         : int | str
        text       : str   – original sentence text
        level      : str   – "heavy" | "medium" | "safe"
        rewritten  : str | None
        similarity : float | None
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2.5 * cm,
        bottomMargin=2.5 * cm,
    )

    st = _build_styles()
    story = []

    # ── Statistics ─────────────────────────────────────────────────────────────
    total = len(sentences)
    heavy_count = sum(1 for s in sentences if s.get("level") == "heavy")
    medium_count = sum(1 for s in sentences if s.get("level") == "medium")
    safe_count = sum(1 for s in sentences if s.get("level") == "safe")
    score = max(0, 100 - heavy_count * 5 - medium_count * 2)

    # ── Page header ────────────────────────────────────────────────────────────
    story.append(Paragraph("AI 检测与去重分析报告", st["title"]))
    story.append(
        Paragraph(
            f"生成时间：{datetime.now().strftime('%Y-%m-%d  %H:%M:%S')}"
            "　|　检测引擎 v2.0",
            st["subtitle"],
        )
    )
    story.append(
        HRFlowable(width="100%", thickness=2, color=_C_DARK, spaceAfter=12)
    )

    # ── Section 1: Summary table ────────────────────────────────────────────────
    story.append(Paragraph("一、总体概览", st["section"]))

    if score < 60:
        score_color = _C_HEAVY
    elif score < 80:
        score_color = _C_MEDIUM
    else:
        score_color = _C_SAFE

    overview_data = [
        ["指标", "数值", "说明"],
        ["总句数", str(total), "参与检测的句子总数"],
        ["重度问题 (Heavy)", str(heavy_count), "高度疑似 AI 生成，需重点改写"],
        ["中度问题 (Medium)", str(medium_count), "存在一定 AI 特征，建议优化"],
        ["安全句子 (Safe)", str(safe_count), "未检测到显著 AI 特征"],
        [
            "综合评分",
            f"{score} / 100",
            "计算公式: 100 − heavy×5 − medium×2",
        ],
    ]

    col_widths = [5 * cm, 3.5 * cm, 8.5 * cm]
    overview_table = Table(overview_data, colWidths=col_widths)
    overview_table.setStyle(
        TableStyle(
            [
                # Header row
                ("BACKGROUND", (0, 0), (-1, 0), _C_DARK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 11),
                # Alternating row backgrounds
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, _C_LIGHT_GREY],
                ),
                # Grid
                ("GRID", (0, 0), (-1, -1), 0.5, _C_DIVIDER),
                # Padding
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                # Alignment
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                # Score row highlight
                ("TEXTCOLOR", (1, 5), (1, 5), score_color),
                ("FONTNAME", (1, 5), (1, 5), "Helvetica-Bold"),
                ("FONTSIZE", (1, 5), (1, 5), 12),
            ]
        )
    )
    story.append(overview_table)
    story.append(Spacer(1, 20))

    # ── Section 2: Charts ───────────────────────────────────────────────────────
    story.append(
        HRFlowable(width="100%", thickness=0.5, color=_C_DIVIDER, spaceAfter=6)
    )
    story.append(Paragraph("二、分布图表", st["section"]))

    if total > 0:
        story.append(Spacer(1, 6))
        story.append(_build_charts(heavy_count, medium_count, safe_count))
    else:
        story.append(Paragraph("暂无数据，图表不可用。", st["body"]))

    story.append(Spacer(1, 20))

    # ── Section 3: Diff highlight ───────────────────────────────────────────────
    story.append(
        HRFlowable(width="100%", thickness=0.5, color=_C_DIVIDER, spaceAfter=6)
    )
    story.append(
        Paragraph("三、改写前后对比（仅展示已改写句子）", st["section"])
    )

    diff_sentences = [
        s
        for s in sentences
        if s.get("rewritten") and s.get("rewritten") != s.get("text")
    ]

    if not diff_sentences:
        story.append(
            Paragraph(
                "尚未进行改写，或所有改写内容与原文一致。",
                st["body"],
            )
        )
    else:
        _level_color = {
            "heavy": "#d32f2f",
            "medium": "#f57c00",
            "safe": "#388e3c",
        }
        _level_label = {"heavy": "重度", "medium": "中度", "safe": "安全"}

        for s in diff_sentences:
            level = s.get("level", "safe")
            hex_color = _level_color.get(level, "#388e3c")
            label_text = _level_label.get(level, level)
            sid = s.get("id", "?")
            sim = s.get("similarity", "N/A")

            block = [
                Paragraph(
                    f'<font color="{hex_color}"><b>'
                    f"[{label_text}]  ID={sid}  相似度: {sim}"
                    f"</b></font>",
                    st["label"],
                ),
                Spacer(1, 4),
                Paragraph(
                    f'<b>原文：</b><font color="{_C_LABEL.hexval()}">'
                    f'{_escape(s.get("text", ""))}</font>',
                    st["body"],
                ),
                Spacer(1, 4),
                Paragraph(
                    f'<b>改写：</b><font color="{hex_color}">'
                    f'{_escape(s.get("rewritten", ""))}</font>',
                    st["body"],
                ),
                Spacer(1, 8),
                HRFlowable(
                    width="100%",
                    thickness=0.5,
                    color=colors.HexColor("#e0e0e0"),
                    dash=(4, 3),
                    spaceAfter=6,
                ),
            ]
            story.append(KeepTogether(block))

    # ── Footer ──────────────────────────────────────────────────────────────────
    story.append(Spacer(1, 24))
    story.append(HRFlowable(width="100%", thickness=1, color=_C_DARK, spaceAfter=8))
    story.append(
        Paragraph(
            "本报告由 AI 去味降重系统自动生成，结果仅供参考，不构成学术鉴定依据。",
            st["footer"],
        )
    )

    doc.build(story)
    return buffer.getvalue()
