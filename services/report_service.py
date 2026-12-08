import csv
import json
import uuid
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (Image, ListFlowable, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

import config
from agents.common import VIOLATION_NAMES
from database import db
from services.analytics_service import incident_list

CSV_COLUMNS = ["Project", "Incident ID", "Date and time", "Source file",
               "Worker tracking ID", "Violation", "Detection confidence", "Risk score",
               "Risk category", "Evidence image", "AI explanation", "Recommendations"]


def _new_name(extension):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"safety_report_{stamp}_{uuid.uuid4().hex[:6]}.{extension}"


def _safe_cell(value):
    """Stop spreadsheet programs from running a cell as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def _row(item):
    actions = json.loads(item["corrective_actions"] or "[]")
    return [config.PROJECT_TITLE, item["id"], item["created_at"], item["original_name"],
            item["track_id"], VIOLATION_NAMES[item["violation_type"]],
            round(item["confidence"], 2), item["score"], item["category"],
            item["evidence_name"], item["summary"], " ".join(actions)]


def create_csv(filters=None):
    name = _new_name("csv")
    with open(config.REPORT_DIR / name, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(CSV_COLUMNS)
        for item in incident_list(filters, limit=100000):
            writer.writerow([_safe_cell(v) for v in _row(item)])
    _record(name, "csv", filters)
    return name


def _incident_section(item, styles):
    table = Table([
        ["Incident ID", item["id"], "Date and time", item["created_at"]],
        ["Worker tracking ID", item["track_id"], "Violation",
         VIOLATION_NAMES[item["violation_type"]]],
        ["Detection confidence", f"{item['confidence']:.2f}", "Risk",
         f"{item['score']}/100 {item['category']}"],
    ], colWidths=[3.6 * cm, 3.2 * cm, 3 * cm, 7.2 * cm])
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
        ("BACKGROUND", (2, 0), (2, -1), colors.whitesmoke),
    ]))
    parts = [Paragraph(f"Incident {item['id']}", styles["Heading2"]), table, Spacer(1, 6)]

    evidence = config.EVIDENCE_DIR / (item["evidence_name"] or "missing")
    if evidence.is_file():
        width, height = ImageReader(str(evidence)).getSize()
        scale = min(14 * cm / width, 9 * cm / height)
        parts += [Image(str(evidence), width=width * scale, height=height * scale),
                  Spacer(1, 6)]

    parts.append(Paragraph(f"<b>AI explanation ({escape(item['source'] or '')}):</b> "
                           f"{escape(item['summary'] or '')}", styles["BodyText"]))
    parts.append(Paragraph(f"<b>Score basis:</b> {escape(item['explanation'] or '')}",
                           styles["BodyText"]))
    for title, column in (("Corrective recommendations", "corrective_actions"),
                          ("Preventive measures", "preventive_measures")):
        points = json.loads(item[column] or "[]")
        parts.append(Paragraph(f"<b>{title}</b>", styles["BodyText"]))
        if points:
            parts.append(ListFlowable(
                [Paragraph(escape(p), styles["BodyText"]) for p in points],
                bulletType="bullet"))
    return parts


def create_pdf(filters=None):
    name = _new_name("pdf")
    styles = getSampleStyleSheet()
    incidents = incident_list(filters, limit=200)
    story = [
        Paragraph(config.PROJECT_TITLE, styles["Title"]),
        Paragraph(f"Safety incident report, generated "
                  f"{datetime.now():%Y-%m-%d %H:%M}. Incidents listed: {len(incidents)} "
                  "(highest risk first, at most 200).", styles["BodyText"]),
        Paragraph("Findings are produced by a computer vision model and should be "
                  "verified by a supervisor.", styles["Italic"]),
        Spacer(1, 10),
    ]
    if not incidents:
        story.append(Paragraph("No incidents match this report.", styles["BodyText"]))
    for item in incidents:
        story += _incident_section(item, styles)
        story.append(Spacer(1, 14))
    SimpleDocTemplate(str(config.REPORT_DIR / name), pagesize=A4,
                      leftMargin=2 * cm, rightMargin=2 * cm,
                      title=config.PROJECT_TITLE).build(story)
    _record(name, "pdf", filters)
    return name


def _record(name, kind, filters):
    incident_id = (filters or {}).get("id")
    db.insert("reports", {"incident_id": incident_id, "report_type": kind,
                          "file_name": name, "content": json.dumps(filters or {})})
