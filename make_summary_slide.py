"""
Builds the one-slide project summary  MATH540_Summary_Slide.pptx  (the course
asks for a single summary slide, submitted as PDF; export it from PowerPoint).

    python make_network_figure.py      # makes results/fig9_state_network.png
    python make_summary_slide.py
"""
import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.environ.get("SLIDE_OUT", os.path.join(HERE, "MATH540_Summary_Slide.pptx"))

NAVY = RGBColor(0x14, 0x21, 0x3D)
SLATE = RGBColor(0x3D, 0x4F, 0x6B)
MUTED = RGBColor(0x6B, 0x7A, 0x90)
CARD = RGBColor(0xEE, 0xF2, 0xF7)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ORANGE = RGBColor(0xF2, 0x8C, 0x28)
TEAL = RGBColor(0x1F, 0x9E, 0x89)
ICE = RGBColor(0xC9, 0xD6, 0xEA)
HEAD, BODY, MATH = "Cambria", "Calibri", "Cambria Math"


def text(slide, x, y, w, h, content, size=14, color=NAVY, bold=False, font=BODY,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space_after=0, bullets=False):
    """content: str or list of paragraphs; a paragraph is str or list of (text, overrides)."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, para in enumerate(content if isinstance(content, list) else [content]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        if bullets:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(Emu(Inches(0.18))))
            pPr.set("indent", str(-Emu(Inches(0.18))))
            pPr.append(pPr.makeelement(qn("a:buChar"), {"char": "•"}))
        for t, o in (para if isinstance(para, list) else [(para, {})]):
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False)
            f.color.rgb = o.get("color", color)
            if o.get("sub"):
                r.font._rPr.set("baseline", "-25000")
    return tb


def box(slide, x, y, w, h, fill, kind=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.06
    return s


def label(slide, x, y, t, color=ORANGE):
    text(slide, x, y, 4, 0.3, t.upper(), size=11, bold=True, color=color)


def m(t, **o):
    return (t, {"font": MATH, **o})


def build():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    s = prs.slides.add_slide(prs.slide_layouts[6])

    # ---------------------------------------------------------------- header
    box(s, 0, 0, 13.333, 1.2, NAVY, MSO_SHAPE.RECTANGLE)
    text(s, 0.45, 0.2, 12.4, 0.55, "Equation-Free Robotic Control: Learning a Robot's Network with DMDc",
         size=26, bold=True, color=WHITE, font=HEAD)
    text(s, 0.45, 0.78, 12.4, 0.3, "Madhumita Singh and Leonid Serbinov  ·  MATH/BIOINF 540 Final Project  ·  "
         "University of Michigan", size=13, color=ICE)

    # ---------------------------------------------------------- left column
    X, W = 0.45, 3.85
    label(s, X, 1.45, "Question")
    text(s, X, 1.75, W, 1.0,
         "Can the interaction network of an unstable robot be learned from sensor data alone, well "
         "enough to balance it, with no equations of motion?", size=13)
    label(s, X, 2.6, "Data")
    text(s, X, 2.9, W, 1.1,
         [[("Inverted pendulum on a cart, simulated with full nonlinear physics and treated as a "
            "black box. ", {}),
           ("40 bursts × 0.4 s", {"bold": True}),
           (" of random pushes, sampled every 10 ms with sensor noise: ", {}),
           ("1,600 snapshots (16 s)", {"bold": True}), (".", {})]], size=13)
    label(s, X, 3.95, "Method")
    steps = [
        [m("X, X′, Υ"), (": snapshot matrices of states and forces", {})],
        [("SVD of ", {}), m("Ω = [X; Υ]"), (", optimal hard threshold + de-noising", {})],
        [("DMDc: ", {}), m("X′ ≈ AX + BΥ"), (" learns edges ", {}), m("A"), (", ", {}), m("B")],
        [("Eigenvalues, rank(", {}), m("C"), ("), Gramian ", {}), m("W"),
         m("c", sub=True), (", driver nodes ", {}), m("N"), m("D", sub=True)],
        [("LQR from the learned model, tested on the real robot", {})],
    ]
    y = 4.25
    for i, st in enumerate(steps):
        c = box(s, X, y + 0.04, 0.28, 0.28, ORANGE, MSO_SHAPE.OVAL)
        text(s, X, y + 0.04, 0.28, 0.28, str(i + 1), size=11, bold=True, color=WHITE,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        text(s, X + 0.4, y, W - 0.4, 0.4, [st], size=12)
        y += 0.47

    # -------------------------------------------------------- center column
    CX, CW = 4.6, 5.25
    label(s, CX, 1.45, "Key result: learned network = true network")
    s.shapes.add_picture(os.path.join(RES, "fig9_state_network.png"), Inches(CX), Inches(1.8), width=Inches(CW))
    text(s, CX, 3.9, CW, 0.5,
         "States are nodes, entries of A are weighted edges (green +, red −), the force u is the driver "
         "node. DMDc recovers every strong edge within 5%.", size=11, color=SLATE)
    # closed-loop mini table
    label(s, CX, 4.55, "Balancing the nonlinear robot (40 random starts)")
    rows = [("Controller", "Success", "Settling"),
            ("LQR from data (DMDc)", "100%", "1.60 s"),
            ("LQR from exact physics", "100%", "1.57 s"),
            ("LQR from wrong physics (×1.5)", "100%", "2.14 s"),
            ("PD on angle only", "0%", "—")]
    tbl = s.shapes.add_table(len(rows), 3, Inches(CX), Inches(4.85), Inches(CW), Inches(1.5)).table
    for j, wdt in enumerate((3.05, 1.1, 1.1)):
        tbl.columns[j].width = Inches(wdt)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if i == 0 else (RGBColor(0xFD, 0xEB, 0xD7) if i == 1 else CARD)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            tf = cell.text_frame
            tf.paragraphs[0].alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            r = tf.paragraphs[0].add_run()
            r.text = val
            r.font.size = Pt(12)
            r.font.name = BODY
            r.font.bold = i <= 1
            r.font.color.rgb = WHITE if i == 0 else NAVY

    # --------------------------------------------------------- right column
    RX, RW = 10.15, 2.75
    label(s, RX, 1.45, "Numbers")
    stats = [
        ("+4.95 s⁻¹", "unstable eigenvalue learned", "true +5.04; eigenvalue error 0.0018, 6× better than DMD"),
        ("1 driver node", "rank(C) = 4: fully controllable", "the cart force alone steers all 4 states, as in the true model"),
        ("4× more noise", "tolerated with SVD de-noising", "and 50 redundant sensors compress to a 4-state model"),
    ]
    y = 1.8
    for big, mid, small in stats:
        box(s, RX, y, RW, 1.42, CARD)
        text(s, RX + 0.18, y + 0.1, RW - 0.3, 0.5, big, size=24, bold=True, color=TEAL, font=HEAD)
        text(s, RX + 0.18, y + 0.62, RW - 0.3, 0.3, mid, size=12, bold=True)
        text(s, RX + 0.18, y + 0.9, RW - 0.3, 0.5, small, size=10.5, color=MUTED)
        y += 1.55

    # ------------------------------------------------------------- so what
    box(s, 0.45, 6.6, 12.43, 0.65, NAVY)
    text(s, 0.7, 6.6, 12.0, 0.65,
         [[("So what?  ", {"bold": True, "color": ORANGE}),
           ("16 s of data replaced the equations of motion: the data-driven controller matched exact "
            "physics. The same pipeline extends to other robots, robot swarms, and biological networks.",
            {"color": WHITE})]], size=14, anchor=MSO_ANCHOR.MIDDLE)

    prs.save(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    build()
