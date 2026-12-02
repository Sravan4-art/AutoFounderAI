import os
from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

def generate_pdf(file_path, business_name, report):
    parent = os.path.dirname(file_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    doc = SimpleDocTemplate(
        file_path, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm,
        topMargin=18*mm, bottomMargin=18*mm
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle", parent=styles["Title"], fontSize=19,
        alignment=TA_CENTER, spaceAfter=18
    )
    heading_style = ParagraphStyle(
        "SectionHeading", parent=styles["Heading2"], fontSize=12,
        spaceBefore=10, spaceAfter=6
    )
    body_style = ParagraphStyle(
        "BodyCustom", parent=styles["BodyText"], fontSize=8.5,
        leading=12, spaceAfter=4, splitLongWords=1
    )
    story = [Paragraph(escape(str(business_name)) + " - Business Report", title_style),
             Spacer(1, 8)]
    for line in str(report).splitlines():
        line = line.strip()
        if not line:
            story.append(Spacer(1, 4))
            continue
        clean = line.lstrip("#").replace("**", "").replace("*", "")
        safe = escape(clean)
        if clean.isupper() and len(clean) < 90:
            story.append(Paragraph(safe, heading_style))
        else:
            story.append(Paragraph(safe, body_style))
    doc.build(story)
    return file_path
