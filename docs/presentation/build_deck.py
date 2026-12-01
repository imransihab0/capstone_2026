"""Build the SE-331 capstone presentation deck.

    python3.12 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python build_deck.py

Produces ``Agrisense_Capstone_Group17.pptx`` — 12 slides in 16:9, following the
required structure (Introduction, Problem Statement, Motivation, Proposed
Solution, Key Features, Implementation, Business Analysis, Conclusion) plus a
title, architecture, verification and team slide.

The deck is generated rather than hand-drawn so it stays in step with the
system: every figure quoted here is one the repository's own test and
verification suites print, and regenerating the deck after a change is one
command rather than an afternoon of editing boxes.

Visual language matches the running product — the same near-black ground,
signal green and tabular monospace numerals as the client — so the slides and
the live demo read as one piece of work.
"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Pt

OUT = Path(__file__).parent / "Agrisense_Capstone_Group17.pptx"

# --- palette (mirrors public/styles.css) ----------------------------------
BG = RGBColor(0x0B, 0x0F, 0x14)
SURFACE = RGBColor(0x11, 0x17, 0x20)
SURFACE_2 = RGBColor(0x16, 0x1D, 0x27)
LINE = RGBColor(0x23, 0x2E, 0x3B)
INK = RGBColor(0xE8, 0xEE, 0xF5)
INK_DIM = RGBColor(0x93, 0xA4, 0xB8)
INK_FAINT = RGBColor(0x6B, 0x7C, 0x90)
ACCENT = RGBColor(0x4A, 0xDE, 0x80)
WARN = RGBColor(0xFB, 0xBF, 0x24)
DANGER = RGBColor(0xF8, 0x71, 0x71)
INFO = RGBColor(0x60, 0xA5, 0xFA)

SANS = "Aptos"          # ships with current Office; falls back gracefully
SANS_ALT = "Calibri"
MONO = "Consolas"

# --- geometry (16:9 at 13.333 x 7.5 in) -----------------------------------
W = Emu(12192000)
H = Emu(6858000)
MARGIN = Emu(685800)          # 0.75"
CONTENT_TOP = Emu(1600200)    # 1.75"
CONTENT_W = W - MARGIN * 2


def inches(value: float) -> Emu:
    return Emu(int(value * 914400))


# ==========================================================================
# Primitives
# ==========================================================================
def new_deck() -> Presentation:
    deck = Presentation()
    deck.slide_width = W
    deck.slide_height = H
    return deck


def blank(deck: Presentation):
    """A slide with the dark ground painted edge to edge."""
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG
    bg.line.fill.background()
    bg.shadow.inherit = False
    return slide


def textbox(slide, left, top, width, height):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = 0
    frame.margin_top = frame.margin_bottom = 0
    return frame


def write(
    frame,
    text,
    *,
    size=18,
    color=INK,
    bold=False,
    font=SANS,
    align=PP_ALIGN.LEFT,
    spacing=1.25,
    space_after=0,
    first=False,
):
    """Add a paragraph. `first` reuses the empty paragraph a frame starts with."""
    para = frame.paragraphs[0] if first else frame.add_paragraph()
    para.alignment = align
    para.line_spacing = spacing
    para.space_after = Pt(space_after)
    run = para.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = font
    return para


def rect(slide, left, top, width, height, fill=SURFACE, line=LINE, radius=True):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        left, top, width, height,
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(1)
    shape.shadow.inherit = False
    if radius:
        # Tighten the default corner radius, which is far too round.
        shape.adjustments[0] = 0.06
    return shape


def accent_rule(slide, top, width=inches(1.1)):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, MARGIN, top, width, Pt(3))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT
    bar.line.fill.background()
    bar.shadow.inherit = False


def slide_header(slide, kicker, title, subtitle=None):
    """The shared header: a mono kicker, a rule, the title, and a standfirst."""
    frame = textbox(slide, MARGIN, inches(0.5), CONTENT_W, inches(0.3))
    write(frame, kicker.upper(), size=11, color=ACCENT, font=MONO, first=True, spacing=1.0)
    accent_rule(slide, inches(0.88))

    frame = textbox(slide, MARGIN, inches(1.02), CONTENT_W, inches(0.6))
    write(frame, title, size=32, color=INK, bold=True, first=True, spacing=1.05)

    if subtitle:
        frame = textbox(slide, MARGIN, inches(1.62), inches(10.6), inches(0.5))
        write(frame, subtitle, size=14, color=INK_DIM, first=True, spacing=1.3)


def footer(slide, page):
    frame = textbox(slide, MARGIN, H - inches(0.52), CONTENT_W, inches(0.25))
    para = frame.paragraphs[0]
    para.line_spacing = 1.0
    run = para.add_run()
    run.text = "AGRISENSE  ·  SE-331 CAPSTONE  ·  DIU GROUP 17"
    run.font.size = Pt(8)
    run.font.color.rgb = INK_FAINT
    run.font.name = MONO

    frame = textbox(slide, W - MARGIN - inches(0.6), H - inches(0.52), inches(0.6), inches(0.25))
    para = frame.paragraphs[0]
    para.alignment = PP_ALIGN.RIGHT
    para.line_spacing = 1.0
    run = para.add_run()
    run.text = f"{page:02d}"
    run.font.size = Pt(8)
    run.font.color.rgb = INK_FAINT
    run.font.name = MONO


def bullets(slide, items, top, *, left=None, width=None, size=15, gap=0.62):
    """Bulleted body copy. Each item is (lead, rest); lead is emphasised."""
    left = left if left is not None else MARGIN
    width = width if width is not None else CONTENT_W
    y = top
    for lead, rest in items:
        dot = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, left, y + Pt(7), Pt(6), Pt(6)
        )
        dot.fill.solid()
        dot.fill.fore_color.rgb = ACCENT
        dot.line.fill.background()
        dot.shadow.inherit = False

        frame = textbox(slide, left + inches(0.3), y, width - inches(0.3), inches(0.5))
        para = frame.paragraphs[0]
        para.line_spacing = 1.3
        run = para.add_run()
        run.text = lead
        run.font.size = Pt(size)
        run.font.bold = True
        run.font.color.rgb = INK
        run.font.name = SANS
        if rest:
            run = para.add_run()
            run.text = "  " + rest
            run.font.size = Pt(size)
            run.font.color.rgb = INK_DIM
            run.font.name = SANS
        y = y + inches(gap)
    return y


def stat_card(slide, left, top, width, height, value, label, note=None, color=ACCENT):
    rect(slide, left, top, width, height, fill=SURFACE)
    pad = inches(0.22)
    frame = textbox(slide, left + pad, top + pad, width - pad * 2, inches(0.55))
    write(frame, value, size=30, color=color, bold=True, font=MONO, first=True, spacing=1.0)
    frame = textbox(slide, left + pad, top + pad + inches(0.55), width - pad * 2, inches(0.3))
    write(frame, label.upper(), size=9, color=INK_FAINT, font=MONO, first=True, spacing=1.1)
    if note:
        frame = textbox(
            slide, left + pad, top + pad + inches(0.82), width - pad * 2, inches(0.5)
        )
        write(frame, note, size=10, color=INK_DIM, first=True, spacing=1.2)


def pipeline_step(slide, left, top, width, height, name, detail, tone=ACCENT):
    card = rect(slide, left, top, width, height, fill=SURFACE)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, Pt(3), height)
    bar.fill.solid()
    bar.fill.fore_color.rgb = tone
    bar.line.fill.background()
    bar.shadow.inherit = False

    pad = inches(0.16)
    frame = textbox(slide, left + pad, top + inches(0.1), width - pad * 2, inches(0.25))
    write(frame, name, size=11, color=tone, bold=True, font=MONO, first=True, spacing=1.0)
    frame = textbox(slide, left + pad, top + inches(0.34), width - pad * 2, height - inches(0.4))
    write(frame, detail, size=9.5, color=INK_DIM, first=True, spacing=1.2)
    return card


# ==========================================================================
# Slides
# ==========================================================================
def slide_01_title(deck):
    slide = blank(deck)

    # A quiet accent field behind the title block.
    panel = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, inches(0.18), H)
    panel.fill.solid()
    panel.fill.fore_color.rgb = ACCENT
    panel.line.fill.background()
    panel.shadow.inherit = False

    frame = textbox(slide, inches(1.0), inches(1.45), inches(9.4), inches(0.4))
    write(
        frame, "SE-331 SOFTWARE ENGINEERING DESIGN CAPSTONE", size=12,
        color=ACCENT, font=MONO, first=True, spacing=1.0,
    )

    frame = textbox(slide, inches(1.0), inches(2.0), inches(10.4), inches(1.5))
    write(frame, "Agrisense", size=66, color=INK, bold=True, first=True, spacing=0.95)

    frame = textbox(slide, inches(1.0), inches(3.25), inches(9.8), inches(1.0))
    write(
        frame,
        "An agentic AI platform for crop planning and fair-price "
        "agricultural trade for smallholder farmers in Bangladesh",
        size=19, color=INK_DIM, first=True, spacing=1.3,
    )

    line = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, inches(1.0), inches(4.42), inches(10.4), Pt(1)
    )
    line.fill.solid()
    line.fill.fore_color.rgb = LINE
    line.line.fill.background()
    line.shadow.inherit = False

    people = [
        ("Imranul Islam Sihab", "232-35-733", "Team Lead · Backend, Agent, Database"),
        ("Imtiaz Ibna Kamal", "232-35-680", "ML Engineer · Model comparison, Inference API"),
        ("Sharmarke Abdi Abdullahi", "232-35-808", "Frontend · Client, Offline, Bilingual UI"),
    ]
    x = inches(1.0)
    for name, student_id, role in people:
        frame = textbox(slide, x, inches(4.72), inches(3.4), inches(0.9))
        write(frame, name, size=13, color=INK, bold=True, first=True, spacing=1.15)
        write(frame, student_id, size=10, color=ACCENT, font=MONO, spacing=1.2)
        write(frame, role, size=9.5, color=INK_FAINT, spacing=1.2)
        x = x + inches(3.5)

    frame = textbox(slide, inches(1.0), inches(6.25), inches(10.4), inches(0.4))
    write(
        frame,
        "Group 17   ·   Supervisor: Md. Rashedul Alam   ·   "
        "Department of Software Engineering, Daffodil International University",
        size=10, color=INK_FAINT, font=MONO, first=True, spacing=1.2,
    )


def slide_02_introduction(deck):
    slide = blank(deck)
    slide_header(
        slide, "01 — Introduction", "Turning a plot description into a costed plan",
        "Agrisense is an agentic AI advisor. A farmer describes their land in their own "
        "words and their own units; the system returns a dated, costed, source-cited "
        "season plan — and can prove where every number came from.",
    )

    cards = [
        ("Who it serves", "Smallholder households farming under 2.5 acres, who make up "
         "roughly 84% of Bangladesh's farms and most of its food output."),
        ("What it produces", "A dated calendar from land preparation to harvest, an "
         "itemised cost and profit projection, fertilizer quantities, pest risk, and a "
         "fair-price comparison of input sellers."),
        ("What makes it different", "It never does arithmetic with a language model, and "
         "every figure is traceable to the tool call and the published document that "
         "produced it."),
    ]
    width = inches(3.72)
    x = MARGIN
    for title, body in cards:
        rect(slide, x, inches(2.55), width, inches(2.5))
        frame = textbox(slide, x + inches(0.24), inches(2.78), width - inches(0.48), inches(0.4))
        write(frame, title, size=14, color=ACCENT, bold=True, first=True, spacing=1.1)
        frame = textbox(slide, x + inches(0.24), inches(3.22), width - inches(0.48), inches(1.7))
        write(frame, body, size=12, color=INK_DIM, first=True, spacing=1.35)
        x = x + width + inches(0.21)

    frame = textbox(slide, MARGIN, inches(5.35), CONTENT_W, inches(0.5))
    write(
        frame,
        "Built as a working system, not a prototype: a live reactive database, a real "
        "agronomy corpus, live weather, trained ML models, and 208 automated tests.",
        size=12, color=INK_FAINT, first=True, spacing=1.3,
    )
    footer(slide, 2)


def slide_03_problem(deck):
    slide = blank(deck)
    slide_header(
        slide, "02 — Problem Statement", "Four compounding bottlenecks",
        "A smallholder planning a season faces four problems at once. Each one is "
        "individually solvable; together they make planning guesswork.",
    )

    problems = [
        ("Incomparable input prices", DANGER,
         "Fertilizer, seed and pesticide are sold in 250 g packets, 1 kg scoops, 50 kg "
         "bags and 100 ml bottles, each with its own delivery charge. A farmer cannot "
         "tell which is genuinely cheaper."),
        ("Unit conversion gap", WARN,
         "Official guidance is published per hectare. Land is held in bigha, katha and "
         "decimal — and a bigha is 33 decimals in most districts but 50 in Rajshahi and "
         "Dinajpur."),
        ("Advice that invents numbers", INFO,
         "General chatbots state fertilizer doses with no source. A wrong dose is not a "
         "bad answer; it is a destroyed season and wasted money."),
        ("Unreliable connectivity", ACCENT,
         "Heavy web applications fail on the 2G and 3G links common in rural upazilas, "
         "exactly where the advice is needed most."),
    ]
    width = inches(5.5)
    positions = [
        (MARGIN, inches(2.5)), (MARGIN + width + inches(0.34), inches(2.5)),
        (MARGIN, inches(4.3)), (MARGIN + width + inches(0.34), inches(4.3)),
    ]
    for (title, tone, body), (x, y) in zip(problems, positions):
        rect(slide, x, y, width, inches(1.62))
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, Pt(3), inches(1.62))
        bar.fill.solid()
        bar.fill.fore_color.rgb = tone
        bar.line.fill.background()
        bar.shadow.inherit = False
        frame = textbox(slide, x + inches(0.24), y + inches(0.18), width - inches(0.48), inches(0.3))
        write(frame, title, size=14, color=tone, bold=True, first=True, spacing=1.1)
        frame = textbox(slide, x + inches(0.24), y + inches(0.56), width - inches(0.48), inches(0.95))
        write(frame, body, size=11, color=INK_DIM, first=True, spacing=1.3)
    footer(slide, 3)


def slide_04_motivation(deck):
    slide = blank(deck)
    slide_header(
        slide, "03 — Motivation", "Why this problem is worth solving",
        "The gap is not knowledge — Bangladesh publishes excellent agronomic guidance. "
        "The gap is arithmetic, comparison and trust between that guidance and a "
        "particular farmer's plot.",
    )

    stats = [
        ("84%", "of farms are smallholdings", "Under 2.5 acres (BBS Agricultural Census)"),
        ("~40%", "of GDP-linked employment", "Agriculture remains the largest employer"),
        ("33 vs 50", "decimals per bigha", "The same word, two sizes, one wrong dose"),
        ("3×", "price spread per kg", "Between pack sizes of the identical product"),
    ]
    width = inches(2.72)
    x = MARGIN
    for value, label, note in stats:
        stat_card(slide, x, inches(2.5), width, inches(1.72), value, label, note)
        x = x + width + inches(0.21)

    rect(slide, MARGIN, inches(4.52), CONTENT_W, inches(1.5), fill=SURFACE_2)
    frame = textbox(slide, MARGIN + inches(0.3), inches(4.75), CONTENT_W - inches(0.6), inches(1.1))
    write(
        frame, "The specific failure we refuse to ship", size=13, color=ACCENT,
        bold=True, first=True, spacing=1.1,
    )
    write(
        frame,
        "Ask a general chatbot for a urea dose for \"2 bigha\" and it will answer "
        "confidently — usually by assuming a 33-decimal bigha, and never by saying which "
        "it assumed. In Rajshahi that under-fertilises the plot by a third. Agrisense "
        "computes 72.6 kg for Bogura and 110 kg for Rajshahi, and shows the working.",
        size=11.5, color=INK_DIM, spacing=1.35,
    )
    footer(slide, 4)


def slide_05_solution(deck):
    slide = blank(deck)
    slide_header(
        slide, "04 — Proposed Solution", "An agent bounded by four invariants",
        "The language model handles language. Every claim of fact and every calculation "
        "is owned by code that can be tested and cited.",
    )

    invariants = [
        ("01", "Zero LLM arithmetic",
         "Unit conversion, dose scaling, price normalisation and all costing run in "
         "unit-tested Python. The model receives results, never operands."),
        ("02", "Approved tools only",
         "The model may call 28 whitelisted functions and nothing else — no database "
         "handle, no filesystem, no shell, no arbitrary URL."),
        ("03", "Traceable ground truth",
         "Every tool call is written to an audit trail with its arguments, result and "
         "latency. Any figure can be traced to the call that produced it."),
        ("04", "Mandatory confirmation",
         "Nothing is charged or deleted without one explicit confirmation, enforced at "
         "the dispatcher rather than requested in a prompt."),
    ]
    width = inches(2.72)
    x = MARGIN
    for number, title, body in invariants:
        rect(slide, x, inches(2.5), width, inches(2.75))
        frame = textbox(slide, x + inches(0.22), inches(2.7), width - inches(0.44), inches(0.3))
        write(frame, number, size=22, color=ACCENT, bold=True, font=MONO, first=True, spacing=1.0)
        frame = textbox(slide, x + inches(0.22), inches(3.12), width - inches(0.44), inches(0.5))
        write(frame, title, size=13, color=INK, bold=True, first=True, spacing=1.15)
        frame = textbox(slide, x + inches(0.22), inches(3.72), width - inches(0.44), inches(1.4))
        write(frame, body, size=10.5, color=INK_DIM, first=True, spacing=1.3)
        x = x + width + inches(0.21)

    frame = textbox(slide, MARGIN, inches(5.5), CONTENT_W, inches(0.5))
    write(
        frame,
        "Each invariant is enforced in code, not asked for in a prompt — which is what "
        "makes it survive a model that ignores instructions.",
        size=12, color=INK_FAINT, first=True, spacing=1.3,
    )
    footer(slide, 5)


def slide_06_features(deck):
    slide = blank(deck)
    slide_header(
        slide, "05 — Key Features", "What the farmer actually gets",
        None,
    )

    features = [
        ("Costed season plan",
         "A dated calendar from nursery to harvest with itemised cost, expected yield, "
         "revenue, net profit, ROI and break-even price."),
        ("Fertilizer, exactly scaled",
         "The published per-acre dose converted to the plot in the farmer's own unit, "
         "using their district's bigha, with the number of 50 kg bags."),
        ("Fair-price comparison",
         "Every seller's offer reduced to one price per common unit including delivery. "
         "Overpricing and adulteration-signature underpricing are both flagged."),
        ("Live weather grounding",
         "A real 14-day Open-Meteo forecast, cross-referenced against the plan so a "
         "nitrogen date moves when heavy rain is coming."),
        ("Pest risk from real conditions",
         "Threats scored from the live temperature and moisture against the crop's "
         "current growth stage, with treatment and indicative cost."),
        ("Visible reasoning",
         "A live trace of every tool call, its arguments, its result and its latency — "
         "shown to the farmer, not hidden in a log."),
        ("Bilingual and offline-ready",
         "Bengali and English throughout, with a service-worker shell that still opens "
         "on an unreliable rural connection."),
        ("Photo diagnosis",
         "A crop photo is assessed visually, then the treatment is grounded against the "
         "pest knowledge base before anything is recommended."),
    ]
    width = inches(5.5)
    y0 = inches(2.2)
    for index, (title, body) in enumerate(features):
        column, row = index % 2, index // 2
        x = MARGIN + column * (width + inches(0.34))
        y = y0 + row * inches(1.1)
        frame = textbox(slide, x + inches(0.26), y, width - inches(0.26), inches(0.28))
        write(frame, title, size=13, color=INK, bold=True, first=True, spacing=1.1)
        frame = textbox(slide, x + inches(0.26), y + inches(0.28), width - inches(0.26), inches(0.7))
        write(frame, body, size=10.5, color=INK_DIM, first=True, spacing=1.25)
        dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, x, y + Pt(5), Pt(6), Pt(6))
        dot.fill.solid()
        dot.fill.fore_color.rgb = ACCENT
        dot.line.fill.background()
        dot.shadow.inherit = False
    footer(slide, 6)


def slide_07_architecture(deck):
    slide = blank(deck)
    slide_header(
        slide, "06 — Implementation", "System architecture",
        "Five layers. The client, the API and the agent all run from one process at a "
        "demo; the database and the model are the only external dependencies.",
    )

    layers = [
        ("CLIENT", "Vanilla ES modules, no build step\nService worker · Bengali + English\nLive agent trace panel", ACCENT),
        ("API", "FastAPI · NDJSON streaming\nPer-dependency health reporting\n28-tool whitelist", INFO),
        ("AGENT", "Gemini tool-calling loop\nDeterministic Agent Graph\nBounded, traced, failover", WARN),
        ("ENGINES", "Land area · fair price · fertilizer\nFinance · season plan · pest risk\nAll unit-tested Python", ACCENT),
        ("DATA", "Convex reactive store\nChromaDB corpus · 195 chunks\nSQLite offline mirror", INFO),
    ]
    width = inches(2.18)
    x = MARGIN
    for name, detail, tone in layers:
        rect(slide, x, inches(2.5), width, inches(1.85))
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, inches(2.5), width, Pt(3))
        bar.fill.solid()
        bar.fill.fore_color.rgb = tone
        bar.line.fill.background()
        bar.shadow.inherit = False
        frame = textbox(slide, x + inches(0.18), inches(2.68), width - inches(0.36), inches(0.25))
        write(frame, name, size=11, color=tone, bold=True, font=MONO, first=True, spacing=1.0)
        frame = textbox(slide, x + inches(0.18), inches(3.0), width - inches(0.36), inches(1.2))
        write(frame, detail, size=9.5, color=INK_DIM, first=True, spacing=1.3)

        if x + width + inches(0.1) < W - MARGIN:
            arrow = slide.shapes.add_shape(
                MSO_SHAPE.RIGHT_ARROW, x + width + Pt(4), inches(3.25), Pt(14), Pt(10)
            )
            arrow.fill.solid()
            arrow.fill.fore_color.rgb = LINE
            arrow.line.fill.background()
            arrow.shadow.inherit = False
        x = x + width + inches(0.26)

    rect(slide, MARGIN, inches(4.6), CONTENT_W, inches(1.45), fill=SURFACE_2)
    frame = textbox(slide, MARGIN + inches(0.3), inches(4.8), CONTENT_W - inches(0.6), inches(1.1))
    write(frame, "External grounding", size=12, color=ACCENT, bold=True, first=True, spacing=1.1)
    write(
        frame,
        "Open-Meteo for live forecasts and geocoding   ·   SRDI soil-texture raster   ·   "
        "BRRI/IRRI AWD suitability raster   ·   BARC FRG, BRRI, DAE, BBS and eight DAM "
        "division price reports   ·   bdapps TAP for mobile-balance checkout",
        size=11, color=INK_DIM, spacing=1.35,
    )
    footer(slide, 7)


def slide_08_agent_graph(deck):
    slide = blank(deck)
    slide_header(
        slide, "06 — Implementation", "The deterministic Agent Graph",
        "An unbounded reasoning loop lets the model decide whether to check the weather. "
        "This pipeline removes the decision: grounding runs in a fixed order, in code, "
        "and the model is called once at the end with its tools removed.",
    )

    steps = [
        ("Intake", "Parse district, plot size, unit, soil, budget, season — deterministically, in both scripts"),
        ("Geo + Soil", "Open-Meteo geocoding, SRDI soil raster, BRRI/IRRI AWD raster"),
        ("Live Weather", "Real 14-day forecast; every weather claim originates here"),
        ("Agronomy RAG", "Vector search over 19 official documents, 195 chunks"),
        ("ML Suitability", "Trained Random Forest / XGBoost / SVM ensemble ranks crops"),
        ("Deterministic Math", "Python financial engine: cost, yield, revenue, net, ROI, break-even"),
        ("Season Plan", "Validated dated calendar, land preparation through harvest"),
        ("Fertilizer", "Published per-acre dose scaled to the plot's real area"),
        ("Pest Risk", "Growth stage scored against the live forecast"),
        ("Synthesis", "The model writes the answer — with no tools, and no new facts"),
    ]
    width = inches(2.18)
    for index, (name, detail) in enumerate(steps):
        column, row = index % 5, index // 5
        x = MARGIN + column * (width + inches(0.26))
        y = inches(2.62) + row * inches(1.42)
        tone = ACCENT if row == 0 else INFO
        pipeline_step(slide, x, y, width, inches(1.2), f"{index + 1:02d} {name}", detail, tone)

    frame = textbox(slide, MARGIN, inches(5.55), CONTENT_W, inches(0.5))
    write(
        frame,
        "If the model is unreachable, the pipeline still answers: it reports the computed "
        "evidence directly. The plan does not depend on the language model — only its "
        "phrasing does.",
        size=11.5, color=INK_FAINT, first=True, spacing=1.3,
    )
    footer(slide, 8)


def slide_09_verification(deck):
    slide = blank(deck)
    slide_header(
        slide, "06 — Implementation", "Verified, not asserted",
        "Every figure below is printed by a command in the repository, so a reviewer can "
        "reproduce it rather than take it on trust.",
    )

    stats = [
        ("208", "automated tests", "pytest, all passing", ACCENT),
        ("28", "whitelisted tools", "5 of which mutate state", INFO),
        ("195", "corpus chunks", "From 19 official documents", ACCENT),
        ("7 / 7", "capstone scenarios", "End-to-end evaluation suite", ACCENT),
    ]
    width = inches(2.72)
    x = MARGIN
    for value, label, note, tone in stats:
        stat_card(slide, x, inches(2.45), width, inches(1.6), value, label, note, color=tone)
        x = x + width + inches(0.21)

    rect(slide, MARGIN, inches(4.3), inches(5.5), inches(1.85), fill=SURFACE)
    frame = textbox(slide, MARGIN + inches(0.26), inches(4.5), inches(5.0), inches(1.5))
    write(frame, "What a reviewer can run", size=12, color=ACCENT, bold=True, first=True, spacing=1.1)
    for command, purpose in [
        ("npm test", "208 unit tests"),
        ("npm run verify", "every layer, reported per dependency"),
        ("npm run eval", "the 7 capstone scenarios end to end"),
    ]:
        para = frame.add_paragraph()
        para.line_spacing = 1.45
        run = para.add_run()
        run.text = command
        run.font.size = Pt(11)
        run.font.name = MONO
        run.font.color.rgb = INK
        run = para.add_run()
        run.text = "   " + purpose
        run.font.size = Pt(10.5)
        run.font.name = SANS
        run.font.color.rgb = INK_DIM

    x2 = MARGIN + inches(5.84)
    rect(slide, x2, inches(4.3), inches(5.5), inches(1.85), fill=SURFACE)
    frame = textbox(slide, x2 + inches(0.26), inches(4.5), inches(5.0), inches(1.5))
    write(frame, "The proof case", size=12, color=ACCENT, bold=True, first=True, spacing=1.1)
    write(
        frame,
        "2 bigha of Boro rice needs 72.6 kg of urea in Bogura and 110 kg in Rajshahi — "
        "the same words, a different district, a 51% difference. Both numbers are "
        "computed, shown with their working, and cited to the BARC guide.",
        size=11, color=INK_DIM, spacing=1.35,
    )
    footer(slide, 9)


def slide_10_business(deck):
    slide = blank(deck)
    slide_header(
        slide, "07 — Business Analysis", "Who pays, and why it holds",
        None,
    )

    columns = [
        ("Market", ACCENT, [
            "~16.5M farm holdings nationally",
            "84% smallholders under 2.5 acres",
            "Input retail is fragmented and unpriced",
            "Beachhead: one division, 3 crops",
        ]),
        ("Revenue model", INFO, [
            "Free for farmers — always",
            "Verified-dealer listing subscription",
            "Commission on fulfilled input orders",
            "Licensed analytics for NGOs and DAE",
        ]),
        ("Cost structure", WARN, [
            "Local embeddings: no per-query cost",
            "LLM only phrases the answer",
            "Scale-to-zero reactive database",
            "No build pipeline, no CDN contract",
        ]),
        ("Defensibility", ACCENT, [
            "Curated corpus of official guidance",
            "District-level land-unit accuracy",
            "Auditable advice trail per farmer",
            "Works where competitors' apps do not",
        ]),
    ]
    width = inches(2.72)
    x = MARGIN
    for title, tone, items in columns:
        rect(slide, x, inches(2.2), width, inches(3.1))
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, inches(2.2), width, Pt(3))
        bar.fill.solid()
        bar.fill.fore_color.rgb = tone
        bar.line.fill.background()
        bar.shadow.inherit = False
        frame = textbox(slide, x + inches(0.22), inches(2.42), width - inches(0.44), inches(0.3))
        write(frame, title, size=13, color=tone, bold=True, first=True, spacing=1.1)
        frame = textbox(slide, x + inches(0.22), inches(2.82), width - inches(0.44), inches(2.3))
        for index, item in enumerate(items):
            write(frame, "— " + item, size=10.5, color=INK_DIM, first=(index == 0), spacing=1.35,
                  space_after=5)
        x = x + width + inches(0.21)

    rect(slide, MARGIN, inches(5.5), CONTENT_W, inches(0.78), fill=SURFACE_2)
    frame = textbox(slide, MARGIN + inches(0.3), inches(5.66), CONTENT_W - inches(0.6), inches(0.5))
    write(
        frame,
        "The honest risk: trust is the product. One wrong dose destroys it — which is why "
        "the architecture refuses to guess rather than degrading quietly.",
        size=11.5, color=INK_DIM, first=True, spacing=1.3,
    )
    footer(slide, 10)


def slide_11_team(deck):
    slide = blank(deck)
    slide_header(
        slide, "Team", "Group 17 — division of work",
        "Three members, three vertical slices, one shared contract: the tool whitelist "
        "and the NDJSON event stream.",
    )

    members = [
        ("Imranul Islam Sihab", "232-35-733", "@imransihab0", "Team Lead", ACCENT, [
            "Agent Graph and the Gemini tool-calling loop",
            "Deterministic engines: land area, fair price, fertilizer",
            "Convex schema, functions and the persistence layer",
            "FastAPI surface, audit trail, verification suites",
        ]),
        ("Imtiaz Ibna Kamal", "232-35-680", "@imtiazdeepto", "ML Engineer", INFO, [
            "Tabular dataset preparation and feature design",
            "Four-algorithm comparison: Random Forest, XGBoost, SVM, regression",
            "FastAPI inference microservice and its schemas",
            "Cross-validated benchmark reporting",
        ]),
        ("Sharmarke Abdi Abdullahi", "232-35-808", "@zharmo", "Frontend Engineer", WARN, [
            "Mission-control client: console, plan, market, audit views",
            "Live agent-trace rendering and the citation strip",
            "Service worker and offline shell for 2G/3G conditions",
            "Bengali and English interface throughout",
        ]),
    ]
    width = inches(3.72)
    x = MARGIN
    for name, student_id, handle, role, tone, work in members:
        rect(slide, x, inches(2.35), width, inches(3.4))
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, inches(2.35), width, Pt(3))
        bar.fill.solid()
        bar.fill.fore_color.rgb = tone
        bar.line.fill.background()
        bar.shadow.inherit = False

        frame = textbox(slide, x + inches(0.24), inches(2.58), width - inches(0.48), inches(0.7))
        write(frame, name, size=14, color=INK, bold=True, first=True, spacing=1.1)
        write(frame, f"{student_id}  ·  {handle}", size=9.5, color=ACCENT, font=MONO, spacing=1.25)
        write(frame, role, size=11, color=tone, bold=True, spacing=1.3)

        frame = textbox(slide, x + inches(0.24), inches(3.62), width - inches(0.48), inches(2.0))
        for index, item in enumerate(work):
            write(frame, "— " + item, size=10, color=INK_DIM, first=(index == 0),
                  spacing=1.3, space_after=5)
        x = x + width + inches(0.21)
    footer(slide, 11)


def slide_12_conclusion(deck):
    slide = blank(deck)
    slide_header(
        slide, "08 — Conclusion", "What we built, and what it proves",
        None,
    )

    bullets(
        slide,
        [
            ("A working system, not a mockup.",
             "Live Convex database, 19-document agronomy corpus, live weather, trained ML "
             "models, 208 passing tests and 7 end-to-end scenarios."),
            ("Hallucination is an architecture problem, not a prompt problem.",
             "Arithmetic lives in tested code, tools are whitelisted, and the deterministic "
             "graph removes the model's discretion entirely."),
            ("Honesty is a feature.",
             "The system says when the corpus is empty, when the model is unreachable and "
             "when a price is web-sourced — and still answers from what it computed."),
            ("Designed for where it will actually run.",
             "Bilingual, no build step, offline shell, and a client that stays legible on a "
             "phone over a 2G link."),
        ],
        inches(2.25),
        size=14,
        gap=0.86,
    )

    rect(slide, MARGIN, inches(5.62), CONTENT_W, inches(0.82), fill=SURFACE_2)
    frame = textbox(slide, MARGIN + inches(0.3), inches(5.78), CONTENT_W - inches(0.6), inches(0.5))
    write(
        frame,
        "Next: field validation with farmers in Bogura, widening the corpus beyond eight "
        "crops, and a dealer onboarding flow for the fair-price marketplace.",
        size=12, color=INK_DIM, first=True, spacing=1.3,
    )
    footer(slide, 12)


def main() -> None:
    deck = new_deck()
    for build in (
        slide_01_title,
        slide_02_introduction,
        slide_03_problem,
        slide_04_motivation,
        slide_05_solution,
        slide_06_features,
        slide_07_architecture,
        slide_08_agent_graph,
        slide_09_verification,
        slide_10_business,
        slide_11_team,
        slide_12_conclusion,
    ):
        build(deck)
    deck.save(OUT)
    print(f"Wrote {OUT} ({len(deck.slides.__iter__.__self__._sldIdLst)} slides)")


if __name__ == "__main__":
    main()
