"""
Builds DMDc_LQR_Presentation.pptx (6 slides, ~3 minutes, speaker notes included).

    python make_presentation.py

Numbers come from results/summary.md and results/experiments_log.txt
(run_pipeline.py --tls and run_experiments.py). Requires: pip install python-pptx
"""
import os

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.path.join(HERE, "DMDc_LQR_Presentation.pptx")

# ---- palette: dark "control-room" slate + signal orange + teal for "works" ----
NAVY = RGBColor(0x14, 0x21, 0x3D)
SLATE = RGBColor(0x3D, 0x4F, 0x6B)
MUTED = RGBColor(0x6B, 0x7A, 0x90)
CARD = RGBColor(0xEE, 0xF2, 0xF7)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ORANGE = RGBColor(0xF2, 0x8C, 0x28)
TEAL = RGBColor(0x1F, 0x9E, 0x89)
RED = RGBColor(0xC8, 0x4B, 0x4B)
ICE = RGBColor(0xC9, 0xD6, 0xEA)
HEAD, BODY = "Cambria", "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# ------------------------------------------------------------------ helpers
def bg(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def text(slide, x, y, w, h, content, size=16, color=NAVY, bold=False, font=BODY,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, italic=False, space_after=0, name=None):
    """content: str, or list of paragraphs; a paragraph is str or list of
    (text, {overrides}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = content if isinstance(content, list) else [content]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        runs = para if isinstance(para, list) else [(para, {})]
        for t, o in runs:
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.color.rgb = o.get("color", color)
    return tb


def shape(slide, kind, x, y, w, h, fill, line=None, name=None):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def card(slide, x, y, w, h, fill=CARD, name=None):
    s = shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, name=name)
    s.adjustments[0] = 0.08
    return s


def badge(slide, x, y, d, label, fill=ORANGE, color=WHITE, size=16):
    c = shape(slide, MSO_SHAPE.OVAL, x, y, d, d, fill)
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size, r.font.bold, r.font.name = Pt(size), True, BODY
    r.font.color.rgb = color
    return c


def title(slide, t, color=NAVY):
    text(slide, 0.6, 0.4, 12.1, 0.9, t, size=32, bold=True, font=HEAD, color=color,
         anchor=MSO_ANCHOR.MIDDLE, name="Title")


def line(slide, x1, y1, x2, y2, color, width=2.0):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    return c


def footer(slide, n, dark=False):
    text(slide, 0.6, 7.0, 9, 0.3, "Equation-Free Robotic Control  ·  DMDc + LQR",
         size=10, color=ICE if dark else MUTED)
    text(slide, 11.7, 7.0, 1.03, 0.3, str(n), size=10, color=ICE if dark else MUTED, align=PP_ALIGN.RIGHT)


def style_chart_text(chart, size=12):
    chart.font.size = Pt(size)
    chart.font.name = BODY
    chart.font.color.rgb = SLATE


# =============================================================== slide 1: title
s = prs.slides.add_slide(BLANK)
bg(s, NAVY)
text(s, 0.8, 1.5, 7.2, 0.4, "COURSE 540  ·  PROJECT", size=14, bold=True, color=ORANGE)
text(s, 0.8, 2.0, 7.2, 2.2, "Equation-Free Robotic Control", size=44, bold=True, font=HEAD, color=WHITE)
text(s, 0.8, 3.75, 7.0, 1.2,
     "Dynamic Mode Decomposition with Control (DMDc) for low-rank system "
     "identification and LQR stabilisation of an inverted pendulum on a cart",
     size=18, color=ICE)
text(s, 0.8, 5.35, 7.0, 0.5,
     [[("Learn the model from data. ", {"bold": True, "color": ORANGE}),
       ("No equations of motion.", {"color": WHITE})]], size=18)

# cart-pole drawing (native shapes)
line(s, 8.4, 5.6, 12.5, 5.6, ICE, 2.5)                                   # track
cart = shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 9.55, 4.65, 1.8, 0.7, SLATE, name="Cart")
cart.adjustments[0] = 0.15
for wx in (9.8, 10.8):
    shape(s, MSO_SHAPE.OVAL, wx, 5.25, 0.32, 0.32, ICE, name="Wheel")
line(s, 10.45, 4.65, 11.25, 2.05, WHITE, 5)                              # pole, tilted
shape(s, MSO_SHAPE.OVAL, 11.0, 1.75, 0.55, 0.55, ORANGE, name="Bob")
line(s, 10.45, 4.65, 10.45, 1.9, ICE, 1.25).line.dash_style = 4          # upright reference
text(s, 10.6, 3.15, 0.5, 0.4, "θ", size=22, bold=True, color=ORANGE, font=HEAD)
arrow = shape(s, MSO_SHAPE.RIGHT_ARROW, 8.45, 4.78, 1.0, 0.45, ORANGE, name="Force arrow")
text(s, 8.45, 4.25, 1.0, 0.4, "u", size=20, bold=True, color=ORANGE, font=HEAD, align=PP_ALIGN.CENTER)
text(s, 8.4, 5.85, 4.1, 0.4, "Unstable upright equilibrium, θ = 0", size=12, color=ICE, align=PP_ALIGN.CENTER)
s.notes_slide.notes_text_frame.text = (
    "(~15 s) Hi everyone. My project is about controlling a robot without first writing down its "
    "physics. I take an inverted pendulum on a cart, which is unstable at the upright position, learn "
    "a linear model of it directly from recorded data with Dynamic Mode Decomposition with Control, "
    "and use that model to design an LQR controller that balances it.")

# ======================================================= slide 2: problem + pipeline
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "Learn the robot's model from data, not from physics")
card(s, 0.6, 1.5, 5.9, 1.5)
text(s, 0.9, 1.7, 5.3, 1.4,
     [[("Classical route", {"bold": True, "size": 18, "color": RED})],
      "Euler–Lagrange modelling → A, B. Expensive, sensitive to parameter errors, "
      "misses unmodelled dynamics. Plain DMD can't separate the input's effect."],
     size=15, space_after=4)
card(s, 6.83, 1.5, 5.9, 1.5)
text(s, 7.13, 1.7, 5.3, 1.4,
     [[("This project", {"bold": True, "size": 18, "color": TEAL})],
      "Record noisy trajectories → identify A, B with SVD + DMDc → design LQR → "
      "test on the true non-linear simulator."],
     size=15, space_after=4)

steps = [("Simulate", "40 bursts × 0.4 s, random persistent excitation, sensor noise"),
         ("SVD truncation", "Drop noise directions; TLS de-biasing"),
         ("DMDc", "X′ ≈ A X + B U  →  separates the robot's own dynamics A from the input's effect B"),
         ("Analyse", "Eigenvalues, controllability, Gramian"),
         ("LQR + test", "u = −Kx on the non-linear robot, 40 random starts")]
xs = [0.6 + i * 2.5 for i in range(5)]
for i, (x, (head, desc)) in enumerate(zip(xs, steps)):
    badge(s, x + 0.75, 3.75, 0.75, str(i + 1), size=20)
    if i < 4:
        line(s, x + 1.6, 4.125, x + 3.15, 4.125, ICE, 2.5)
    text(s, x, 4.7, 2.25, 0.45, head, size=17, bold=True, align=PP_ALIGN.CENTER)
    text(s, x, 5.2, 2.25, 1.5, desc, size=14, color=SLATE, align=PP_ALIGN.CENTER)
footer(s, 2)
s.notes_slide.notes_text_frame.text = (
    "(~35 s) Normally you'd derive the equations of motion and linearise them to get A and B. That is "
    "slow and breaks when parameters are wrong. Standard DMD learns from data but can't handle an "
    "external input. So my pipeline: one, record short bursts of the pendulum under random forcing, "
    "because upright it falls in under a second. Two, an SVD truncates the noisy directions; I add "
    "total-least-squares de-biasing. Three, DMDc solves X-prime = AX + BU, so it separates the "
    "dynamics A from the input B. Four, I check eigenvalues and controllability. Five, I design an "
    "LQR from the learned model and test it on the true non-linear system.")

# ================================================ slide 3: identification results
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "DMDc recovers the true dynamics; plain DMD does not")
pic = s.shapes.add_picture(os.path.join(RES, "fig3_eigenvalues.png"), Inches(0.6), Inches(1.55), width=Inches(7.7))
pic.name = "Eigenvalue plot"
text(s, 0.6, 1.55 + pic.height / 914400 + 0.1, 7.7, 0.35,
     "○ true linearisation   × DMDc   ▲ plain DMD (ignores the input)", size=12, color=MUTED)
stats = [("0.0018", "eigenvalue error, DMDc", "vs 0.0103 for plain DMD (6× worse)", TEAL),
         ("+4.95", "learned unstable mode (1/s)", "true value +5.04: the falling pole", ORANGE),
         ("4 / 4", "controllability rank", "1 actuator (cart force) is enough", NAVY)]
for i, (big, lab, sub, col) in enumerate(stats):
    y = 1.55 + i * 1.75
    card(s, 8.7, y, 4.03, 1.5)
    text(s, 8.95, y + 0.15, 3.6, 0.7, big, size=34, bold=True, color=col, font=HEAD)
    text(s, 8.95, y + 0.82, 3.6, 0.3, lab, size=14, bold=True)
    text(s, 8.95, y + 1.1, 3.6, 0.3, sub, size=12, color=SLATE)
footer(s, 3)
s.notes_slide.notes_text_frame.text = (
    "(~30 s) Here are the learned eigenvalues. The black circles are the true linearised system, the "
    "red crosses are DMDc, and they sit on top of each other: max error 0.0018. Plain DMD, the blue "
    "triangles, ignores the input and gets them wrong, even inventing oscillations. DMDc finds the "
    "unstable falling mode at plus 4.95 per second versus 5.04 true, and the model is fully "
    "controllable from a single force on the cart.")

# ================================================= slide 4: closed-loop results
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "Data-driven LQR matches the exact-physics controller")
cd = CategoryChartData()
cd.categories = ["DMDc-LQR (data only)", "LQR, exact physics", "LQR, params ×0.7", "LQR, params ×1.5"]
cd.add_series("Mean settling time (s)", (1.60, 1.57, 1.31, 2.14))
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.6), Inches(1.5), Inches(7.6), Inches(4.4), cd)
gf.name = "Settling time chart"
ch = gf.chart
style_chart_text(ch)
ch.has_legend = False
ch.has_title = True
ch.chart_title.text_frame.text = "Mean settling time on the non-linear robot (s), 40 random starts"
tr = ch.chart_title.text_frame.paragraphs[0].runs[0].font
tr.size, tr.bold, tr.color.rgb, tr.name = Pt(14), True, NAVY, BODY
plot = ch.plots[0]
plot.gap_width = 60
plot.has_data_labels = True
dl = plot.data_labels
dl.number_format, dl.number_format_is_linked = '0.00" s"', False
dl.position = XL_LABEL_POSITION.OUTSIDE_END
dl.font.size, dl.font.bold, dl.font.color.rgb = Pt(13), True, NAVY
ser = plot.series[0]
for i, col in enumerate([ORANGE, SLATE, ICE, ICE]):
    pt = ser.points[i]
    pt.format.fill.solid()
    pt.format.fill.fore_color.rgb = col
ch.category_axis.reverse_order = True
ch.category_axis.format.line.color.rgb = ICE
ch.category_axis.tick_labels.font.size = Pt(13)
va = ch.value_axis
va.visible = False
va.has_major_gridlines = False
va.maximum_scale = 2.6
va.minimum_scale = 0
text(s, 0.6, 6.0, 7.6, 0.6,
     "PD on angle only (no model): 0 % success. The pole stays up but the cart drifts away. "
     "Noise 0.005, 30 N force limit, starts up to 17° tilt.", size=12, color=MUTED)

card(s, 8.6, 1.5, 4.13, 1.65)
text(s, 8.85, 1.65, 3.7, 0.8, "100 %", size=40, bold=True, color=TEAL, font=HEAD)
text(s, 8.85, 2.45, 3.7, 0.8, "of 40 random starts stabilised by the data-driven controller",
     size=14, color=NAVY)
card(s, 8.6, 3.45, 4.13, 2.0)
text(s, 8.85, 3.6, 3.7, 0.4, "Feedback gains K are almost identical", size=14, bold=True)
text(s, 8.85, 4.1, 3.7, 1.3,
     [[("Learned   ", {"bold": True, "color": ORANGE}), ("[−9.4, −11.7, −74.5, −14.8]", {})],
      [("Physics    ", {"bold": True, "color": SLATE}), ("[−10.0, −11.8, −75.0, −14.9]", {})],
      [("Learned from 16 s of noisy data, without any equations", {"size": 12, "color": MUTED, "italic": True})]],
     size=14, space_after=8)
footer(s, 4)
s.notes_slide.notes_text_frame.text = (
    "(~35 s) Now the real test: each controller runs on the full non-linear simulator from 40 random "
    "starting tilts, with sensor noise and a force limit. The data-driven LQR stabilises all 40, "
    "settling in 1.60 seconds on average, against 1.57 for the controller built from the exact "
    "physics. Its gains are almost the same as the physics-based gains, yet they came purely from "
    "16 seconds of noisy data. A simple angle-only PD controller fails every time because the cart "
    "drifts off.")

# ======================================================== slide 5: robustness
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "SVD denoising makes DMDc robust and data-efficient")
cd = CategoryChartData()
cd.categories = ["0", "0.002", "0.005", "0.01", "0.02", "0.05"]
cd.add_series("Plain DMDc", (100, 100, 100, 8, 0, 0))
cd.add_series("DMDc + SVD/TLS de-biasing", (100, 100, 100, 100, 100, 19))
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.6), Inches(1.5), Inches(7.6), Inches(4.9), cd)
gf.name = "Noise tolerance chart"
ch = gf.chart
style_chart_text(ch)
ch.has_title = True
ch.chart_title.text_frame.text = "Closed-loop success rate (%) vs sensor noise std"
tr = ch.chart_title.text_frame.paragraphs[0].runs[0].font
tr.size, tr.bold, tr.color.rgb, tr.name = Pt(14), True, NAVY, BODY
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.BOTTOM
ch.legend.include_in_layout = False
ch.legend.font.size = Pt(13)
for ser, col in zip(ch.plots[0].series, [RED, TEAL]):
    ser.format.line.color.rgb = col
    ser.format.line.width = Pt(3)
    ser.smooth = False
    ser.marker.size = 9
    ser.marker.format.fill.solid()
    ser.marker.format.fill.fore_color.rgb = col
    ser.marker.format.line.color.rgb = col
va = ch.value_axis
va.maximum_scale, va.minimum_scale, va.major_unit = 100, 0, 25
va.major_gridlines.format.line.color.rgb = CARD
va.format.line.fill.background()
va.tick_labels.font.size = Pt(12)
ch.category_axis.tick_labels.font.size = Pt(12)
ch.category_axis.format.line.color.rgb = ICE

cards = [("4×", "more sensor noise tolerated", "TLS works up to 0.02; plain DMDc fails at 0.01", TEAL),
         ("2 s", "of data is enough", "200 snapshots → 100 % closed-loop success", ORANGE),
         ("50 → 4", "sensor channels → model states", "Gavish–Donoho SVD threshold finds the true rank", NAVY)]
for i, (big, lab, sub, col) in enumerate(cards):
    y = 1.55 + i * 1.75
    card(s, 8.6, y, 4.13, 1.5)
    text(s, 8.85, y + 0.15, 3.6, 0.7, big, size=34, bold=True, color=col, font=HEAD)
    text(s, 8.85, y + 0.82, 3.6, 0.3, lab, size=14, bold=True)
    text(s, 8.85, y + 1.1, 3.6, 0.3, sub, size=12, color=SLATE)
footer(s, 5)
s.notes_slide.notes_text_frame.text = (
    "(~35 s) The proposal asked about noise and data efficiency. Plain least-squares DMDc gets biased "
    "by noise in the inputs to the fit, so the falling mode looks too slow and the controller is too "
    "weak: it collapses at noise 0.01. Projecting the data onto its top singular vectors first, "
    "total-least-squares, keeps 100 percent success up to 0.02, four times more noise. Only about two "
    "seconds of data are needed. And when the four states are hidden in 50 noisy sensor channels, the "
    "SVD threshold automatically finds the low-rank structure and shrinks the model from 50 to 4 "
    "states.")

# ========================================================== slide 6: conclusion
s = prs.slides.add_slide(BLANK)
bg(s, NAVY)
title(s, "Takeaways", color=WHITE)
take = [("1", "No equations needed", "DMDc learned A and B from 16 s of noisy data. The controller "
                                     "matched physics-based LQR: 1.60 s vs 1.57 s, 100 % success."),
        ("2", "Input separation is essential", "DMDc separates the input's effect; plain DMD "
                                               "mis-identifies the dynamics (6× larger eigenvalue error)."),
        ("3", "SVD makes it practical", "Truncation and TLS de-biasing give 4× noise tolerance and "
                                        "compress 50 sensors to a 4-state model.")]
for i, (n, head, desc) in enumerate(take):
    y = 1.6 + i * 1.3
    badge(s, 0.6, y, 0.7, n, size=20)
    text(s, 1.6, y - 0.02, 6.3, 0.4, head, size=19, bold=True, color=WHITE)
    text(s, 1.6, y + 0.42, 6.3, 0.8, desc, size=14, color=ICE)
card(s, 8.4, 1.6, 4.33, 3.2, fill=SLATE)
text(s, 8.7, 1.8, 3.8, 0.4, "Next steps", size=19, bold=True, color=ORANGE)
text(s, 8.7, 2.35, 3.8, 2.9,
     ["Longer bursts or closed-loop data to capture the slow cart modes",
      "Control directly in the reduced SVD coordinates, with a Kalman filter (LQG)",
      "Harder plants: friction, motor dynamics, soft robots"],
     size=14, color=WHITE, space_after=10)
text(s, 0.6, 5.85, 12.1, 0.5,
     "Refs: Proctor, Brunton & Kutz (2016); Kutz et al. (2016); Liu, Slotine & Barabási (2011); "
     "Brunton & Kutz (2019); Gavish & Donoho (2014); Hemati et al. (2017)", size=11, color=ICE)
footer(s, 6, dark=True)
s.notes_slide.notes_text_frame.text = (
    "(~25 s) To sum up: an LQR designed purely from data matches one designed from exact physics. "
    "The control-aware part of DMDc is what makes that possible, and SVD-based denoising is what "
    "makes it robust to real sensor noise. Next I'd collect longer or closed-loop data for the slow "
    "cart modes, control directly in the reduced coordinates, and try harder systems. Thank you, "
    "happy to take questions.")

prs.save(OUT)
print("saved", OUT)
