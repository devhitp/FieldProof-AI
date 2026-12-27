#!/usr/bin/env python3
"""Generate the FieldProof AI EY Techathon 7.0 Round 1 proposal PDF."""
from __future__ import annotations

import os
from datetime import date

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as canvasmod
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

_FONT_DIR = "C:/Windows/Fonts"
pdfmetrics.registerFont(TTFont("AR", _FONT_DIR + "/arial.ttf"))
pdfmetrics.registerFont(TTFont("AR-B", _FONT_DIR + "/arialbd.ttf"))
pdfmetrics.registerFont(TTFont("AR-I", _FONT_DIR + "/ariali.ttf"))
pdfmetrics.registerFont(TTFont("AR-BI", _FONT_DIR + "/arialbi.ttf"))
pdfmetrics.registerFontFamily("AR", normal="AR", bold="AR-B", italic="AR-I", boldItalic="AR-BI")
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Flowable,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
)

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
NAVY = colors.HexColor("#16294A")
NAVY_DARK = colors.HexColor("#0F1E36")
TEAL = colors.HexColor("#0E7C86")
TEAL_LIGHT = colors.HexColor("#E3F1F4")
AMBER = colors.HexColor("#C8861E")
AMBER_LIGHT = colors.HexColor("#FBF3E4")
INK = colors.HexColor("#212833")
MUTED = colors.HexColor("#5B6470")
LINE = colors.HexColor("#D8DEE6")
BG_LIGHT = colors.HexColor("#F4F6F9")
CARD = colors.HexColor("#FFFFFF")

PAGE_W, PAGE_H = A4
MARGIN = 20 * mm

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
def st(name, **kw):
    base = dict(
        fontName="AR",
        fontSize=10,
        leading=15,
        textColor=INK,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
    )
    base.update(kw)
    return ParagraphStyle(name, **base)

S = {
    "cover_kicker": st("cover_kicker", fontName="AR-B", fontSize=11,
                       leading=14, textColor=TEAL, alignment=TA_CENTER, spaceAfter=4),
    "cover_title": st("cover_title", fontName="AR-B", fontSize=30,
                      leading=36, textColor=NAVY, alignment=TA_CENTER, spaceAfter=10),
    "cover_sub": st("cover_sub", fontSize=13, leading=19, textColor=MUTED,
                    alignment=TA_CENTER, spaceAfter=6),
    "h1": st("h1", fontName="AR-B", fontSize=16, leading=20,
             textColor=NAVY, spaceBefore=4, spaceAfter=4, alignment=TA_LEFT),
    "h2": st("h2", fontName="AR-B", fontSize=12.5, leading=16,
             textColor=TEAL, spaceBefore=8, spaceAfter=4, alignment=TA_LEFT),
    "h3": st("h3", fontName="AR-B", fontSize=10.5, leading=14,
             textColor=INK, spaceBefore=4, spaceAfter=2, alignment=TA_LEFT),
    "body": st("body", spaceAfter=4),
    "body_small": st("body_small", fontSize=9, leading=13, textColor=MUTED,
                     alignment=TA_LEFT),
    "bullet": st("bullet", leftIndent=10, bulletIndent=2, spaceAfter=1,
                 alignment=TA_LEFT),
    "caption": st("caption", fontSize=8.5, leading=11, textColor=MUTED,
                  alignment=TA_CENTER, spaceAfter=6),
    "chip": st("chip", fontSize=8.5, leading=11, textColor=colors.white,
               alignment=TA_CENTER),
    "table_cell": st("table_cell", fontSize=8.5, leading=11, textColor=INK,
                     alignment=TA_LEFT, spaceAfter=0),
    "table_cell_b": st("table_cell_b", fontName="AR-B", fontSize=8.5,
                       leading=11, textColor=NAVY, alignment=TA_LEFT, spaceAfter=0),
    "table_head": st("table_head", fontName="AR-B", fontSize=8.5,
                     leading=11, textColor=colors.white, alignment=TA_LEFT,
                     spaceAfter=0),
    "quote": st("quote", fontSize=9.5, leading=14, textColor=NAVY,
                leftIndent=14, rightIndent=14, spaceAfter=6, alignment=TA_LEFT),
    "ref_url": st("ref_url", fontSize=8, leading=11, textColor=TEAL,
                  alignment=TA_LEFT, spaceAfter=0),
}

# ---------------------------------------------------------------------------
# Diagram flowables (vector, drawn on canvas)
# ---------------------------------------------------------------------------
class Diagram(Flowable):
    """Base class: a fixed-size vector diagram drawn on the canvas."""
    def __init__(self, width, height, draw_fn):
        super().__init__()
        self.width = width
        self.height = height
        self.draw_fn = draw_fn

    def wrap(self, aw, ah):
        return (self.width, self.height)

    def draw(self):
        c = self.canv
        c.saveState()
        self.draw_fn(c, self.width, self.height)
        c.restoreState()


def _box(c, x, y, w, h, fill, stroke=None, radius=4, stroke_w=0.8):
    c.setFillColor(fill)
    if stroke:
        c.setStrokeColor(stroke)
        c.setLineWidth(stroke_w)
        c.roundRect(x, y, w, h, radius, stroke=1, fill=1)
    else:
        c.roundRect(x, y, w, h, radius, stroke=0, fill=1)


def _text(c, x, y, text, size=8.5, color=INK, bold=False, center=False):
    c.setFont("AR-B" if bold else "AR", size)
    c.setFillColor(color)
    if center:
        c.drawCentredString(x, y, text)
    else:
        c.drawString(x, y, text)


def _arrow(c, x1, y1, x2, y2, color=TEAL, w=1.4, head=5):
    c.setStrokeColor(color)
    c.setLineWidth(w)
    c.line(x1, y1, x2, y2)
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    c.line(x2, y2, x2 - head * math.cos(ang - 0.4), y2 - head * math.sin(ang - 0.4))
    c.line(x2, y2, x2 - head * math.cos(ang + 0.4), y2 - head * math.sin(ang + 0.4))


# Diagram 1: System Architecture
def arch_diagram(c, W, H):
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    # title band
    _text(c, W/2, H-22, "System Architecture", size=10, color=colors.white,
          bold=True, center=True)
    # layers
    layers = [
        ("Client (field worker)", "Mobile / web app — voice notes, photos, documents", TEAL),
        ("Speech & language", "Multilingual ASR, Indian languages, code-mixing", TEAL),
        ("Evidence ingestion", "Image/document intake, OCR, audio transcripts", TEAL),
        ("Task orchestration", "Task-pack-driven checklist & workflow state", NAVY_DARK),
        ("Validation engine", "Allowlisted deterministic rules + provenance", NAVY_DARK),
        ("Human review", "Expert reviewer dashboard — evidence-linked dossier", AMBER),
    ]
    n = len(layers)
    bh = (H - 60) / n
    for i, (title, desc, col) in enumerate(layers):
        yy = H - 50 - i * bh
        _box(c, 18, yy-8, W-36, bh-6, col if col != NAVY_DARK else NAVY_DARK,
             radius=6)
        _text(c, 28, yy+8, title, size=8.5, color=colors.white, bold=True)
        _text(c, 28, yy-6, desc, size=7.3, color=colors.HexColor("#CFE3E6") if col==TEAL else colors.HexColor("#D9E2EE"))
    _text(c, W/2, 14, "Task pack (JSON) drives all rules & boundaries · No arbitrary code execution", size=7,
          color=colors.HexColor("#9FB3C8"), center=True)


# Diagram 2: Worker journey
def journey_diagram(c, W, H):
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    _text(c, W/2, H-18, "End-to-End Worker Journey", size=10, color=colors.white,
          bold=True, center=True)
    steps = [
        ("1", "Open assigned inspection task"),
        ("2", "Voice-guided checklist in Indian language"),
        ("3", "Capture photos, documents, spoken notes"),
        ("4", "Extract fields; link each to evidence ID & location"),
        ("5", "Detect missing / blurry / contradictory evidence"),
        ("6", "Apply task-pack validation rules (deterministic)"),
        ("7", "Generate review-ready evidence dossier"),
        ("8", "Escalate safety / subsidy decisions to human reviewer"),
    ]
    n = len(steps)
    row_h = (H - 50) / n
    cx = 34
    for i, (num, label) in enumerate(steps):
        yy = H - 40 - i * row_h
        # step circle
        c.setFillColor(TEAL if i % 2 == 0 else AMBER)
        c.circle(cx, yy, 10, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("AR-B", 9)
        c.drawCentredString(cx, yy-3, num)
        # connecting line to next step
        if i < n - 1:
            c.setStrokeColor(colors.HexColor("#2E4A73"))
            c.setLineWidth(1.2)
            c.line(cx, yy - 11, cx, yy - row_h + 11)
        # step label
        _text(c, cx + 22, yy - 3, label, size=7.6, color=colors.white, bold=True)
    _text(c, W/2, 16, "Each step produces evidence the next step can verify — nothing moves forward unsupported.",
          size=7, color=colors.HexColor("#9FB3C8"), center=True)


# Diagram 3: AI pipeline
def pipeline_diagram(c, W, H):
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    _text(c, W/2, H-20, "AI / Evidence Processing Pipeline", size=10, color=colors.white,
          bold=True, center=True)
    stages = [
        ("Voice input", "ASR → structured text"),
        ("Image / document", "OCR → structured fields"),
        ("Evidence association", "Link value → evidence ID + location"),
        ("Deterministic rules", "Allowlisted registry — no eval/exec"),
        ("Provenance gate", "Quality + source-type/location check"),
        ("Escalation", "Human reviewer for safety boundaries"),
    ]
    n = len(stages)
    bh = (H - 50) / n
    for i, (title, desc) in enumerate(stages):
        yy = H - 42 - i * bh
        _box(c, 18, yy-7, W-36, bh-5, TEAL_LIGHT, stroke=TEAL, stroke_w=1, radius=5)
        _text(c, 26, yy+6, title, size=8.5, color=NAVY, bold=True)
        _text(c, 26, yy-5, desc, size=7.3, color=MUTED)


# Diagram 4: Evidence-linked dossier
def dossier_diagram(c, W, H):
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    _text(c, W/2, H-20, "Click-to-Verify Evidence Dossier", size=10, color=colors.white,
          bold=True, center=True)
    # claimed value card (left)
    _box(c, 20, H-90, W-40, 40, CARD, stroke=LINE, stroke_w=0.8, radius=5)
    _text(c, 30, H-55, "Reported value: 6 modules × 580 W = 3.48 kWp", size=8.5, color=NAVY, bold=True)
    _text(c, 30, H-72, "Reviewer taps the value → jumps to supporting evidence", size=7, color=MUTED)
    # evidence items row
    items = ["Photo: module array", "Document: invoice p.1", "Audio: worker note"]
    iw = (W - 60 - 2*20) / 3
    for i, it in enumerate(items):
        xx = 20 + i * (iw + 20)
        _box(c, xx, H-185, iw, 70, CARD, stroke=LINE, stroke_w=0.8, radius=5)
        _text(c, xx + iw/2, H-125, it, size=7.5, color=TEAL, bold=True, center=True)
        _text(c, xx + iw/2, H-145, "crop / page / timestamp", size=6.8, color=MUTED, center=True)
        _arrow(c, xx + iw/2, H-90, xx + iw/2, H-180, color=AMBER, w=1.2, head=4)
    _text(c, W/2, 20, "No supporting evidence? The dossier shows the gap — never a silent pass.", size=7,
          color=colors.HexColor("#9FB3C8"), center=True)


# Diagram 5: Escalation & authority boundary
def esc_diagram(c, W, H):
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    _text(c, W/2, H-20, "Authority Boundaries & Human Escalation", size=10, color=colors.white,
          bold=True, center=True)
    # Worker side
    _box(c, 20, H-110, W-40, 70, CARD, stroke=LINE, stroke_w=0.8, radius=5)
    _text(c, 30, H-50, "FieldProof AI — prepares evidence, never decides", size=8.5, color=NAVY, bold=True)
    _text(c, 30, H-68, "Worker conclusion · flagged missing/unresolved · rule-matched condition", size=7, color=MUTED)
    # boundary line
    c.setStrokeColor(AMBER)
    c.setLineWidth(2)
    c.line(20, H-125, W-20, H-125)
    _text(c, W/2, H-132, "AUTHORITY BOUNDARY — professional decision reserved to qualified human",
          size=7, color=AMBER, bold=True, center=True)
    # reviewer side
    _box(c, 20, 40, W-40, 70, AMBER_LIGHT, stroke=AMBER, stroke_w=1, radius=5)
    _text(c, 30, 90, "Qualified reviewer — electrical / structural / subsidy", size=8.5, color=NAVY, bold=True)
    _text(c, 30, 72, "Escalation item carries: field, value, evidence id, source type, location, reason",
          size=7, color=MUTED)
    _text(c, 30, 55, "Reviewer approves / rejects — system records, never auto-approves", size=7, color=MUTED)
    _arrow(c, W/2, H-110, W/2, H-128, color=AMBER, w=1.6, head=5)


# ---------------------------------------------------------------------------
# KPI card
# ---------------------------------------------------------------------------
def kpi_card(c, x, y, w, h, value, label, color):
    _box(c, x, y, w, h, CARD, stroke=LINE, stroke_w=0.8, radius=6)
    c.setFillColor(color)
    c.rect(x, y+h-4, w, 4, stroke=0, fill=1)
    _text(c, x+10, y+h-30, value, size=16, color=color, bold=True)
    _text(c, x+10, y+10, label, size=7.5, color=MUTED)


# ---------------------------------------------------------------------------
# Header / footer
# ---------------------------------------------------------------------------
def header_footer(c, doc):
    c.saveState()
    # header rule
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(MARGIN, PAGE_H - 14*mm, PAGE_W - MARGIN, PAGE_H - 14*mm)
    _text(c, MARGIN, PAGE_H - 12*mm, "FieldProof AI  ·  EY Techathon 7.0  ·  Mission 2 — AI for Every Worker",
          size=7, color=MUTED)
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 12*mm, "Round 1 Idea Submission")
    # footer
    c.setStrokeColor(LINE)
    c.line(MARGIN, 14*mm, PAGE_W - MARGIN, 14*mm)
    c.drawRightString(PAGE_W - MARGIN, 9*mm, f"Page {doc.page}")
    c.restoreState()


# ---------------------------------------------------------------------------
# Build document
# ---------------------------------------------------------------------------
def build(out_path):
    doc = BaseDocTemplate(out_path, pagesize=A4,
                          leftMargin=MARGIN, rightMargin=MARGIN,
                          topMargin=22*mm, bottomMargin=18*mm,
                          title="FieldProof AI — EY Techathon 7.0 Round 1 Proposal",
                          author="FieldProof AI Team")
    frame = Frame(MARGIN, 18*mm, PAGE_W - 2*MARGIN, PAGE_H - 40*mm, id="main")
    doc.addPageTemplates([PageTemplate(id="all", frames=[frame],
                                       onPage=header_footer)])

    story = []

    # ============ COVER ============
    story.append(Spacer(1, 18*mm))
    story.append(Paragraph("EY TECHATHON 7.0  ·  MISSION 2 — AI FOR EVERY WORKER", S["cover_kicker"]))
    story.append(Spacer(1, 6*mm))
    story.append(Paragraph("FieldProof AI", S["cover_title"]))
    story.append(Paragraph("An evidence-first, multilingual voice-and-vision copilot "
                           "for frontline field tasks", S["cover_sub"]))
    story.append(Spacer(1, 8*mm))
    # cover value prop box
    vp = Table([[Paragraph("<b>One-line value proposition</b>", S["table_cell_b"])],
                [Paragraph("Every material claim is traceable to evidence; every check follows "
                           "explicit, task-pack-supplied rules; every uncertainty stays visible; "
                           "professional decisions stay with qualified humans.", S["body"])]],
               colWidths=[PAGE_W - 2*MARGIN])
    vp.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), TEAL_LIGHT),
        ("BOX", (0,0), (-1,-1), 0.8, TEAL),
        ("LEFTPADDING", (0,0), (-1,-1), 14),
        ("RIGHTPADDING", (0,0), (-1,-1), 14),
        ("TOPPADDING", (0,0), (-1,0), 10),
        ("BOTTOMPADDING", (0,-1), (-1,-1), 10),
    ]))
    story.append(vp)
    story.append(Spacer(1, 12*mm))
    meta = Table([
        [Paragraph("<b>Submission</b>", S["table_cell_b"]),
         Paragraph("Round 1 Idea Submission", S["table_cell"])],
        [Paragraph("<b>Format</b>", S["table_cell_b"]),
         Paragraph("PDF proposal", S["table_cell"])],
        [Paragraph("<b>Mission</b>", S["table_cell_b"]),
         Paragraph("Mission 2 — AI for Every Worker", S["table_cell"])],
        [Paragraph("<b>Illustrative scenario</b>", S["table_cell_b"]),
         Paragraph("Post-installation rooftop solar evidence documentation (provisional example)", S["table_cell"])],
        [Paragraph("<b>Status</b>", S["table_cell_b"]),
         Paragraph("Final Refinement", S["table_cell"])],
    ], colWidths=[42*mm, PAGE_W - 2*MARGIN - 42*mm])
    meta.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (0,-1), BG_LIGHT),
        ("BOX", (0,0), (-1,-1), 0.8, LINE),
        ("INNERGRID", (0,0), (-1,-1), 0.4, LINE),
        ("LEFTPADDING", (0,0), (-1,-1), 10),
        ("RIGHTPADDING", (0,0), (-1,-1), 10),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))
    story.append(meta)
    story.append(NextPageTemplate("all"))
    story.append(PageBreak())

    # ============ EXECUTIVE SUMMARY ============
    story.append(Paragraph("1. Executive Summary", S["h1"]))
    story.append(Paragraph(
        "Frontline workers in India — solar installers, electricians, field inspectors — spend "
        "hours on paperwork: capturing photos, filling forms, and preparing reports that a "
        "qualified expert must later review. The burden falls on the worker, evidence is often "
        "incomplete or illegible, and safety-critical conclusions (electrical safety, structural "
        "integrity, subsidy eligibility) are sometimes recorded by someone not authorised to make them.",
        S["body"]))
    story.append(Paragraph(
        "<b>FieldProof AI</b> is an evidence-first, multilingual voice-and-vision copilot that "
        "guides a worker through a prescribed checklist task, captures spoken notes, photographs "
        "and documents, extracts task-relevant fields, links every material claim to its supporting "
        "evidence, applies only the validation rules supplied by the active task pack, and produces "
        "a review-ready evidence dossier. It never certifies safety, never approves subsidy, and "
        "never turns missing evidence into a passing result — it escalates those decisions to a "
        "qualified human reviewer.",
        S["body"]))
    story.append(Paragraph(
        "This Round 1 proposal covers the problem, the proposed solution, its end-to-end user "
        "journey, core features, system architecture, trust/safety boundaries, technology stack, "
        "feasibility roadmap, and evaluation plan. The illustrative scenario is post-installation "
        "rooftop solar documentation; the architecture is task-pack-driven so any organiser-supplied "
        "task protocol can be adopted without rewriting the engine.", S["body"]))

    # KPIs
    story.append(Spacer(1, 4*mm))
    kpi = Table([
        [Paragraph("<b>Task-pack driven</b><br/>Any organiser protocol loads without engine changes", S["table_cell"]),
         Paragraph("<b>Allowlisted rules only</b><br/>No eval/exec — six deterministic rule types", S["table_cell"]),
         Paragraph("<b>Evidence-linked</b><br/>Every claim traces to a photo, page, or timestamp", S["table_cell"])],
    ], colWidths=[(PAGE_W-2*MARGIN-10)/3]*3)
    kpi.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), BG_LIGHT),
        ("BOX", (0,0), (-1,-1), 0.8, LINE),
        ("INNERGRID", (0,0), (-1,-1), 0.6, LINE),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
        ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ]))
    story.append(kpi)
    story.append(Spacer(1, 4*mm))

    story.append(Paragraph(
        "<b>Differentiator.</b> Most field tools are either generic chatbots or rigid form-fillers. "
        "FieldProof AI pairs a task-pack-driven deterministic engine with explicit evidence provenance "
        "and authority boundaries — so a reviewer can tap any reported value and jump straight to the "
        "exact supporting photo region, document page, or audio timestamp. If no evidence exists, the "
        "dossier shows the gap clearly.", S["body"]))

    # ============ PROBLEM STATEMENT ============
    story.append(Paragraph("2. Problem Statement", S["h1"]))
    story.append(Paragraph(
        "Field workers execute checklist-driven tasks under time pressure and noisy conditions. "
        "Today they capture evidence (photos, documents, voice memos) by hand, transcribe values "
        "into forms, and hope nothing is missed. When a qualified expert reviews the job days later, "
        "illegible photos, missing documents, and unreadable notes surface too late to fix.",
        S["body"]))
    story.append(Paragraph("Key friction points:", S["h3"]))
    for b in [
        "<b>Evidence gaps:</b> photos are blurry, documents are unreadable, voice notes are inaudible — and no one knows until review.",
        "<b>Manual transcription errors:</b> workers copy values from a photo into a form by hand; a slipped digit changes the result.",
        "<b>Missing links:</b> a reported number has no traceable connection to the evidence that supports it.",
        "<b>Unsafe conclusions:</b> safety, structural, and subsidy judgments are sometimes recorded by workers who are not authorised to make them.",
        "<b>Language barrier:</b> English-only tools exclude workers most comfortable in Hindi, Tamil, Telugu, Bengali, Marathi, Gujarati, Kannada, Malayalam, Punjabi, or Odia.",
    ]:
        story.append(Paragraph("• " + b, S["bullet"]))
    story.append(Paragraph(
        "<b>Evidence of the problem.</b> Field documentation challenges in India are well documented: "
        "noisy worksites degrade speech recognition; multilingual, code-mixed speech is common; "
        "paper-based inspection workflows delay expert review. These are our hypotheses about the "
        "specific worker context and should be validated with pilot users — they are not organiser "
        "claims.", S["body"]))

    # ============ TARGET USERS ============
    story.append(Paragraph("3. Target Users and Use Case", S["h1"]))
    story.append(Paragraph(
        "<b>Primary users:</b> frontline field workers (solar installers, electricians, field "
        "inspectors, technicians) who perform prescribed checklist tasks and capture evidence on site.",
        S["body"]))
    story.append(Paragraph(
        "<b>Secondary users:</b> qualified expert reviewers (licensed electricians, structural "
        "engineers, scheme-authority officers) who review dossiers and make professional decisions.",
        S["body"]))
    story.append(Paragraph(
        "<b>Field conditions:</b> worksites with intermittent connectivity, high ambient noise, "
        "workers comfortable in regional Indian languages, and mixed literacy levels. Voice is the "
        "primary input because typing on a phone in the field is slow and error-prone.",
        S["body"]))
    story.append(Paragraph(
        "<b>Illustrative use case (provisional):</b> post-installation rooftop solar documentation. "
        "The worker records module count and wattage from a photo, declares capacity from an invoice, "
        "and captures electrical/structural/subsidy evidence. FieldProof AI checks that 6 modules × "
        "580 W = 3.48 kWp (within tolerance), flags blurry photos, links each value to its evidence, "
        "and escalates safety and subsidy decisions to a qualified reviewer.", S["body"]))
    story.append(Paragraph(
        "<b>Assumption:</b> rooftop solar is our illustrative scenario only. The organiser's "
        "task pack, when available, takes precedence and the engine adapts with zero code changes.",
        S["body"]))

    # ============ SOLUTION ============
    story.append(Paragraph("4. Proposed Solution", S["h1"]))
    story.append(Paragraph(
        "FieldProof AI is a copilot, not an autopilot. It supports the worker through the task and "
        "prepares evidence for a human expert. It does not certify safety, approve subsidy, or make "
        "professional engineering decisions.", S["body"]))
    story.append(Paragraph("Why voice is essential", S["h3"]))
    story.append(Paragraph(
        "Field workers need their hands free and their eyes on the installation. Speaking observations "
        "in their own language is faster and more natural than typing forms. Voice input is central to "
        "the workflow — not a decorative feature — because it is the practical way to capture notes "
        "on a noisy rooftop.", S["body"]))
    story.append(Paragraph("Why multimodal evidence is necessary", S["h3"]))
    story.append(Paragraph(
        "A single photo, document, or voice note is rarely enough. FieldProof AI accepts images, "
        "documents, and audio, extracts structured fields from each, and links every extracted value "
        "back to its evidence ID and source location (crop, page, timestamp).", S["body"]))
    story.append(Paragraph("Why it is not just another chatbot", S["h3"]))
    story.append(Paragraph(
        "Generic assistants answer open-ended questions from training data. FieldProof AI is scoped "
        "to one defined frontline task and relies exclusively on the task protocol and case packs "
        "the organiser supplies. All validation runs through an allowlisted deterministic registry — "
        "no arbitrary code execution, no eval of task-pack expressions.", S["body"]))

    # ============ USER JOURNEY ============
    story.append(Paragraph("5. End-to-End User Journey", S["h1"]))
    story.append(Diagram(160*mm, 95*mm, journey_diagram))
    story.append(Paragraph("Figure 1 — Worker journey from task intake and voice-guided evidence capture through deterministic validation to reviewer escalation.", S["caption"]))
    story.append(Paragraph(
        "The end-to-end journey guides the frontline worker from task intake to review-ready evidence dossier "
        "and expert escalation. Every step produces verified evidence, ensuring nothing moves forward unsupported.",
        S["body"]))

    # ============ CORE FEATURES ============
    story.append(Paragraph("6. Core Features", S["h1"]))
    features = [
        ("Multilingual speech", "Voice input and guidance in supported Indian languages, handling code-mixing."),
        ("Image & document intake", "Photos and documents captured on site; OCR produces structured fields."),
        ("Evidence quality gate", "Evidence is assessed for clarity; blurry or unreadable items fail quality checks rather than silently passing."),
        ("Provenance tracking", "Every extracted value carries its evidence ID, source type (image/audio/document/manual_entry), source location, confidence, and verification status."),
        ("Deterministic validation", "Six allowlisted rule types (required_field, required_evidence, evidence_quality, multiplication, value_mismatch, threshold). No eval/exec/compile."),
        ("Contradiction detection", "Computed values are compared against declared values within tolerance; mismatches are flagged."),
        ("Authority boundaries", "Electrical safety, structural safety, and subsidy eligibility escalate to qualified reviewers — never auto-approved."),
        ("Review-ready dossier", "Click-to-verify dossier linking each reported value to its exact supporting evidence."),
    ]
    feat_rows = [[Paragraph("<b>Feature</b>", S["table_head"]), Paragraph("<b>What it does</b>", S["table_head"])]]
    for name, desc in features:
        feat_rows.append([Paragraph(f"<b>{name}</b>", S["table_cell"]), Paragraph(desc, S["table_cell"])])
    ft = Table(feat_rows, colWidths=[44*mm, PAGE_W - 2*MARGIN - 44*mm], repeatRows=1)
    ft.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), NAVY),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, BG_LIGHT]),
        ("BOX", (0,0), (-1,-1), 0.8, LINE),
        ("INNERGRID", (0,0), (-1,-1), 0.4, LINE),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
        ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))
    story.append(ft)
    story.append(Paragraph("Table 1 — Core features.", S["caption"]))

    # ============ ARCHITECTURE ============
    story.append(Paragraph("7. System Architecture", S["h1"]))
    story.append(Diagram(160*mm, 110*mm, arch_diagram))
    story.append(Paragraph("Figure 2 — Layered architecture: client, speech/language, evidence ingestion, task orchestration, validation engine, human review.", S["caption"]))
    story.append(Paragraph(
        "The architecture is provider-independent. The task pack (JSON) drives all rules, evidence "
        "requirements, and authority boundaries, so the same engine can serve a different organiser "
        "task without modification. The validation engine never executes arbitrary expressions from "
        "a task pack — dispatch is through an explicit allowlist.", S["body"]))

    # ============ AI PIPELINE ============
    story.append(Paragraph("8. AI Pipeline", S["h1"]))
    story.append(Diagram(160*mm, 105*mm, pipeline_diagram))
    story.append(Paragraph("Figure 3 — Processing pipeline from multimodal input to human escalation.", S["caption"]))
    story.append(Paragraph(
        "Speech recognition converts voice to text; OCR converts images/documents to structured "
        "fields; an evidence-association layer links each value to its evidence; deterministic rules "
        "validate; a provenance gate checks quality and source consistency; anything that cannot be "
        "confirmed is escalated to a human reviewer rather than passed silently.", S["body"]))

    # ============ EVIDENCE DOSSIER ============
    story.append(Paragraph("9. Evidence-Linked Dossier", S["h1"]))
    story.append(Diagram(160*mm, 85*mm, dossier_diagram))
    story.append(Paragraph("Figure 4 — Reviewer taps any reported value to jump to its supporting evidence; gaps are shown explicitly, never silently passed.", S["caption"]))

    # ============ ESCALATION & AUTHORITY ============
    story.append(Paragraph("10. Authority Boundaries & Human Escalation", S["h1"]))
    story.append(Diagram(160*mm, 85*mm, esc_diagram))
    story.append(Paragraph("Figure 5 — Authority boundary: FieldProof AI prepares evidence; qualified reviewers make professional decisions; the system never auto-approves.", S["caption"]))

    # ============ TRUST SAFETY ============
    story.append(Paragraph("11. Trust, Safety and Privacy", S["h1"]))
    story.append(Paragraph("Authority boundaries", S["h3"]))
    story.append(Paragraph(
        "FieldProof AI must never: certify electrical safety; certify structural integrity; approve "
        "engineering compliance; determine subsidy eligibility; certify installation quality; approve "
        "commissioning; fabricate measurements; or turn missing/unreadable evidence into a pass. These "
        "decisions are reserved to qualified humans via structured escalation items carrying the "
        "field, value, evidence id, source type, source location, and reason.", S["body"]))
    story.append(Paragraph("Human-in-the-loop", S["h3"]))
    story.append(Paragraph(
        "Every safety-related boundary has a human reviewer. The system records the reviewer's "
        "decision; it never auto-approves. Missing or unresolved observations trigger escalation, not "
        "a silent pass.", S["body"]))
    story.append(Paragraph("Data minimization & privacy", S["h3"]))
    story.append(Paragraph(
        "Only task-relevant evidence is collected. Audio transcripts and images are retained only as "
        "long as needed for the review cycle. Access is limited to the worker and their assigned "
        "reviewer. No personal data beyond what the task pack requires is stored.", S["body"]))
    story.append(Paragraph("Refusal & safe failure", S["h3"]))
    story.append(Paragraph(
        "When speech is inaudible, an image is blurry, or a document is unreadable, the system refuses "
        "to infer a value and reports the check as missing/unreadable. Confidence scores are never "
        "treated as proof of correctness.", S["body"]))

    # ============ TECH STACK ============
    story.append(Paragraph("12. Technology Stack", S["h1"]))
    stack = [
        ("Client", "Mobile/web field app (Flutter or React Native); voice capture, camera, document picker."),
        ("Speech / language", "Open-source ASR (e.g., Whisper, Indic ASR) for Indian languages; language detection for code-mixing."),
        ("Evidence ingestion", "OCR (Tesseract or cloud OCR); image/audio/document intake; source metadata capture."),
        ("Task orchestration", "Python backend; JSON task-pack schema (draft-07); Pydantic v2 models (frozen, extra=forbid)."),
        ("Validation engine", "Allowlisted deterministic rule registry; pydantic v2.13.4; jsonschema validation."),
        ("Storage", "Encrypted object storage for evidence; structured metadata for provenance and dossier."),
        ("Human review", "Reviewer dashboard (web) with click-to-verify evidence links and escalation queue."),
        ("Prototype approach", "Free/low-cost open-source stack; local-first prototype; no cloud commitment at Round 1."),
    ]
    stack_rows = [[Paragraph("<b>Layer</b>", S["table_head"]), Paragraph("<b>Technology (options)</b>", S["table_head"])]]
    for name, desc in stack:
        stack_rows.append([Paragraph(f"<b>{name}</b>", S["table_cell"]), Paragraph(desc, S["table_cell"])])
    st_ = Table(stack_rows, colWidths=[44*mm, PAGE_W - 2*MARGIN - 44*mm], repeatRows=1)
    st_.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), NAVY),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, BG_LIGHT]),
        ("BOX", (0,0), (-1,-1), 0.8, LINE),
        ("INNERGRID", (0,0), (-1,-1), 0.4, LINE),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
        ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))
    story.append(st_)
    story.append(Paragraph("Table 2 — Technology stack (realistic, provider-independent).", S["caption"]))

    # ============ FEASIBILITY ============
    story.append(Paragraph("13. Feasibility and Roadmap", S["h1"]))
    roadmap = [
        ("Phase 1 — MVP", "Task-pack loader, validation engine, provenance checks, CLI/report output. Verified with unit tests."),
        ("Phase 2 — Evidence ingestion", "Image/document capture, OCR, audio transcripts, source metadata."),
        ("Phase 3 — Voice workflow", "Multilingual ASR, voice-guided checklist, spoken observations."),
        ("Phase 4 — Dossier & review", "Click-to-verify dossier, reviewer dashboard, escalation queue."),
        ("Phase 5 — Pilot", "Controlled pilot with field workers and reviewers; measure task completion, speech robustness, evidence reliability, reviewer efficiency."),
    ]
    for name, desc in roadmap:
        story.append(Paragraph(f"<b>{name}.</b> {desc}", S["body"]))
    story.append(Paragraph(
        "<b>Current maturity.</b> The Sprint 0 implementation (task-pack schema, reference pack, "
        "pydantic models, loader, allowlisted rule engine, provenance checks, orchestration, tests) "
        "is implemented and verified — 33 tests pass. Voice recognition, production OCR, multimodal "
        "AI, mobile apps, and cloud deployment are planned/proposed, not yet implemented.", S["body"]))

    # ============ EVALUATION ============
    story.append(Paragraph("14. Evaluation and Expected Impact", S["h1"]))
    eval_rows = [[Paragraph("<b>Criterion</b>", S["table_head"]), Paragraph("<b>How we measure</b>", S["table_head"])]]
    eval_data = [
        ("Task completion quality", "% of checklist steps completed with all required evidence present."),
        ("Speech robustness", "Word error rate on Indian-language field recordings in noisy conditions."),
        ("Evidence reliability", "% of reported values traceable to a supporting evidence item."),
        ("Safe failure", "% of blurry/missing/unreadable checks flagged rather than silently passed."),
        ("Reviewer efficiency", "Time saved per dossier vs. manual evidence assembly."),
        ("Latency & cost", "End-to-end processing time and per-task compute cost."),
    ]
    for name, desc in eval_data:
        eval_rows.append([Paragraph(f"<b>{name}</b>", S["table_cell"]), Paragraph(desc, S["table_cell"])])
    et = Table(eval_rows, colWidths=[44*mm, PAGE_W - 2*MARGIN - 44*mm], repeatRows=1)
    et.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), NAVY),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, BG_LIGHT]),
        ("BOX", (0,0), (-1,-1), 0.8, LINE),
        ("INNERGRID", (0,0), (-1,-1), 0.4, LINE),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
        ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))
    story.append(et)
    story.append(Paragraph("Table 3 — Evaluation criteria and measurement approach.", S["caption"]))
    story.append(Paragraph(
        "These metrics map to the published EY Techathon 7.0 evaluation emphasis on outcome quality, "
        "Indian speech performance, reliability and safe failure, evidence and evaluation, and "
        "latency and cost. Exact targets will be set after the pilot baseline is measured — we do "
        "not invent performance or business figures.", S["body"]))

    # ============ INNOVATION ============
    innov_items = [Paragraph("15. Innovation and Differentiation", S["h1"])]
    for b in [
        "<b>Task-pack-driven architecture:</b> the organiser's protocol defines rules, evidence, and boundaries — no engine rewrite for a new task.",
        "<b>Evidence-linked claims:</b> every reported value traces to a photo region, document page, or audio timestamp (click-to-verify).",
        "<b>Deterministic validation:</b> an allowlisted rule registry replaces ad-hoc AI judgment; no eval/exec of task-pack expressions.",
        "<b>Explicit uncertainty:</b> missing, unreadable, and unresolved checks are surfaced, never silently passed.",
        "<b>Human-authorized decisions:</b> safety, structural, and subsidy boundaries escalate to qualified humans; the system never certifies or approves.",
    ]:
        innov_items.append(Paragraph("• " + b, S["bullet"]))
    story.append(KeepTogether(innov_items))

    # ============ PROJECT CLOSING & REFERENCES ============
    story.append(Spacer(1, 10*mm))
    story.append(Paragraph("16. Project Closing & References", S["h1"]))
    story.append(Spacer(1, 2*mm))

    # Closing Header Box
    closing_hdr = Table([
        [Paragraph("<b>FieldProof AI</b>", st("ch_title", fontName="AR-B", fontSize=18, leading=22, textColor=TEAL, alignment=TA_CENTER))],
        [Paragraph("<b>From Field Evidence to Trusted Human Review</b>", st("ch_sub", fontName="AR-B", fontSize=11, leading=15, textColor=NAVY, alignment=TA_CENTER))],
        [Paragraph("A multilingual, evidence-first approach to making frontline task documentation more reliable.", st("ch_desc", fontSize=9, leading=13, textColor=MUTED, alignment=TA_CENTER))]
    ], colWidths=[PAGE_W - 2*MARGIN])
    closing_hdr.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), TEAL_LIGHT),
        ("BOX", (0,0), (-1,-1), 0.8, TEAL),
        ("LEFTPADDING", (0,0), (-1,-1), 12),
        ("RIGHTPADDING", (0,0), (-1,-1), 12),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ]))
    story.append(closing_hdr)
    story.append(Spacer(1, 6*mm))

    # Four Key Differentiators (2x2 Card Layout)
    story.append(Paragraph("Core Differentiators", S["h3"]))
    diff_table = Table([
        [Paragraph("<b>1. Evidence-backed claims</b><br/><font color='#5B6470'>Every reported value links directly to its supporting photo region, document page, or audio timestamp.</font>", S["table_cell"]),
         Paragraph("<b>2. Deterministic validation</b><br/><font color='#5B6470'>Task-pack-defined rules replace arbitrary AI judgments with allowlisted deterministic logic.</font>", S["table_cell"])],
        [Paragraph("<b>3. Explicit uncertainty</b><br/><font color='#5B6470'>Missing, unreadable, and contradictory evidence stays visible — never converted into a silent pass.</font>", S["table_cell"]),
         Paragraph("<b>4. Human-authorized decisions</b><br/><font color='#5B6470'>Professional safety and subsidy approvals remain exclusively with qualified human reviewers.</font>", S["table_cell"])]
    ], colWidths=[(PAGE_W - 2*MARGIN - 10)/2, (PAGE_W - 2*MARGIN - 10)/2])
    diff_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), BG_LIGHT),
        ("BOX", (0,0), (-1,-1), 0.8, LINE),
        ("INNERGRID", (0,0), (-1,-1), 0.6, LINE),
        ("LEFTPADDING", (0,0), (-1,-1), 10),
        ("RIGHTPADDING", (0,0), (-1,-1), 10),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))
    story.append(diff_table)
    story.append(Spacer(1, 6*mm))

    # What's Next — Development Roadmap
    story.append(Paragraph("What's Next — Future Development Roadmap", S["h3"]))
    story.append(Paragraph("The following activities represent proposed future development priorities and are planned for post-Round 1 execution:", S["body"]))
    for r_item in [
        "Adapt the engine to the official organiser-provided task pack upon release.",
        "Complete multimodal evidence capture and OCR extraction pipelines.",
        "Implement multilingual voice-guided workflows supporting Indian regional languages.",
        "Build the click-to-verify evidence dossier and expert reviewer dashboard.",
        "Validate system robustness through realistic field trials and expert reviews.",
    ]:
        story.append(Paragraph("• " + r_item, S["bullet"]))
    story.append(Spacer(1, 4*mm))

    # Official References
    story.append(Paragraph("Official References & Repository", S["h3"]))
    ref_links = [
        "EY Techathon 7.0 programme page: <a href='https://www.ey.com/en_in/techathon-7'><b><u>https://www.ey.com/en_in/techathon-7</u></b></a>",
        "EY Techathon 7.0 Mission 2 problem statement: <a href='https://www.ey.com/en_in/techathon-7/problem-statement-2-ai-for-every-worker'><b><u>https://www.ey.com/en_in/techathon-7/problem-statement-2-ai-for-every-worker</u></b></a>",
        "EY newsroom announcement: <a href='https://www.ey.com/en_in/newsroom/2026/12/ey-launches-techathon-7-challenging-students-to-build-voice-first-ai-solutions-for-india'><b><u>https://www.ey.com/en_in/newsroom/2026/12/ey-launches-techathon-7-challenging-students-to-build-voice-first-ai-solutions-for-india</u></b></a>",
        "GitHub repository: <a href='https://github.com/devhitp/FieldProof-AI.git'><b><u>https://github.com/devhitp/FieldProof-AI.git</u></b></a>",
    ]
    for rl in ref_links:
        story.append(Paragraph("• " + rl, S["body_small"]))
    story.append(Spacer(1, 2*mm))
    story.append(Paragraph("<b>Note on scenario:</b> The rooftop solar installation scenario is an illustrative example only and does not imply organiser approval. The organiser-supplied task pack takes precedence.", S["body_small"]))
    story.append(Spacer(1, 4*mm))

    # Final Closing Visual Banner
    final_banner = Table([
        [Paragraph("<b>AI assists. Evidence supports. Humans decide.</b>", st("fb1", fontName="AR-B", fontSize=11, leading=14, textColor=colors.white, alignment=TA_CENTER))],
        [Paragraph("<font color='#0E7C86'><b>FieldProof AI</b></font> · EY Techathon 7.0 · Mission 2 — AI for Every Worker", st("fb2", fontSize=8.5, leading=12, textColor=colors.HexColor("#CFE3E6"), alignment=TA_CENTER))]
    ], colWidths=[PAGE_W - 2*MARGIN])
    final_banner.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), NAVY_DARK),
        ("BOX", (0,0), (-1,-1), 0.8, TEAL),
        ("LEFTPADDING", (0,0), (-1,-1), 10),
        ("RIGHTPADDING", (0,0), (-1,-1), 10),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ]))
    story.append(final_banner)

    doc.build(story)
    return out_path


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "FieldProof_AI_EY_Techathon7_Round1_Proposal.pdf"
    build(out)
    print("Built:", out)
