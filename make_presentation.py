"""
Builds DMDc_LQR_Presentation.pptx: 10 self-explanatory slides (goal, system,
data extraction, method, results, takeaways), with a speaker script in the notes.

    python make_presentation.py

Numbers come from results/summary.md and results/experiments_log.txt
(run_pipeline.py --tls and run_experiments.py). The data-burst figure is
regenerated here. Requires: pip install python-pptx
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from dmdc_control import CartPoleParams, generate_snapshots

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.environ.get("DECK_OUT", os.path.join(HERE, "DMDc_LQR_Presentation.pptx"))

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
HEAD, BODY, MATH = "Cambria", "Calibri", "Cambria Math"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
N_SLIDES = 10


# ------------------------------------------------------------------ helpers
def bg(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def eq(t, **o):
    """A run in the math font (for equations)."""
    return (t, {"font": MATH, **o})


def text(slide, x, y, w, h, content, size=16, color=NAVY, bold=False, font=BODY,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, italic=False, space_after=0,
         bullets=False, name=None):
    """content: str, or list of paragraphs; a paragraph is str or list of
    (text, {overrides}) runs. bullets=True gives every paragraph a real bullet."""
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
        if bullets:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(Emu(Inches(0.22))))
            pPr.set("indent", str(-Emu(Inches(0.22))))
            bu = pPr.makeelement(qn("a:buChar"), {"char": "•"})
            pPr.append(bu)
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
            if o.get("sub"):
                r.font._rPr.set("baseline", "-25000")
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
    s.adjustments[0] = 0.06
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
    text(slide, 11.7, 7.0, 1.03, 0.3, f"{n} / {N_SLIDES}", size=10, color=ICE if dark else MUTED,
         align=PP_ALIGN.RIGHT)


def notes(slide, t):
    slide.notes_slide.notes_text_frame.text = t


def style_chart_text(chart, size=12):
    chart.font.size = Pt(size)
    chart.font.name = BODY
    chart.font.color.rgb = SLATE


def chart_title(chart, t):
    chart.has_title = True
    chart.chart_title.text_frame.text = t
    f = chart.chart_title.text_frame.paragraphs[0].runs[0].font
    f.size, f.bold, f.color.rgb, f.name = Pt(14), True, NAVY, BODY


def cartpole_drawing(s, x0, y0, track, cart, pole, bob, ref, fg_text):
    """Native-shape cart-pole; (x0, y0) is the top-left of a ~4.4 x 3.4 in box."""
    line(s, x0 + 0.0, y0 + 3.0, x0 + 4.4, y0 + 3.0, track, 2.5)
    c = shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x0 + 1.5, y0 + 2.05, 1.8, 0.7, cart, name="Cart")
    c.adjustments[0] = 0.15
    for wx in (1.75, 2.75):
        shape(s, MSO_SHAPE.OVAL, x0 + wx, y0 + 2.65, 0.32, 0.32, ref, name="Wheel")
    line(s, x0 + 2.4, y0 + 2.05, x0 + 3.2, y0 + 0.45, pole, 5)
    shape(s, MSO_SHAPE.OVAL, x0 + 2.95, y0 + 0.15, 0.55, 0.55, ORANGE, name="Pole mass")
    line(s, x0 + 2.4, y0 + 2.05, x0 + 2.4, y0 + 0.3, ref, 1.25).line.dash_style = 4
    text(s, x0 + 2.52, y0 + 0.95, 0.5, 0.4, "θ", size=22, bold=True, color=ORANGE, font=HEAD)
    shape(s, MSO_SHAPE.RIGHT_ARROW, x0 + 0.35, y0 + 2.18, 1.0, 0.45, ORANGE, name="Force arrow")
    text(s, x0 + 0.35, y0 + 1.65, 1.0, 0.4, "u", size=20, bold=True, color=ORANGE, font=HEAD,
         align=PP_ALIGN.CENTER)


def make_data_figure(path):
    """Pole angle and applied force for a few of the recorded bursts."""
    d = generate_snapshots(CartPoleParams(), n_episodes=40, steps_per_episode=40, dt=0.01,
                           noise_std=0.005, seed=0)
    rng = np.random.default_rng(5)
    fig, ax = plt.subplots(2, 1, figsize=(6.2, 4.6), sharex=True)
    cols = ["#F28C28", "#1F9E89", "#3D4F6B", "#C84B4B", "#7A8CC2", "#B08A3E"]
    for (traj, u), c in zip(d.episodes[:6], cols):
        t = np.arange(traj.shape[1]) * d.dt
        meas = traj[2] + 0.005 * rng.standard_normal(traj.shape[1])
        ax[0].plot(t, np.degrees(meas), color=c, lw=1.4)
        ax[1].step(t[:-1], u[0], where="post", color=c, lw=1.0)
    ax[0].set_ylabel("recorded pole angle θ [deg]")
    ax[1].set_ylabel("applied force u [N]")
    ax[1].set_xlabel("time within a burst [s]")
    ax[0].set_title("6 of the 40 recorded bursts (each 0.4 s, sampled every 10 ms)", fontsize=11)
    for a in ax:
        a.grid(alpha=0.3)
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


os.makedirs(RES, exist_ok=True)
DATA_FIG = os.path.join(RES, "fig0_data_bursts.png")
make_data_figure(DATA_FIG)

# =============================================================== 1: title
s = prs.slides.add_slide(BLANK)
bg(s, NAVY)
text(s, 0.8, 1.5, 7.2, 0.4, "MATH 540  ·  PROJECT", size=14, bold=True, color=ORANGE)
text(s, 0.8, 2.0, 7.2, 2.2, "Equation-Free Robotic Control", size=44, bold=True, font=HEAD, color=WHITE)
text(s, 0.8, 3.75, 7.0, 1.2,
     "Dynamic Mode Decomposition with Control (DMDc) for low-rank system "
     "identification and LQR stabilisation of an inverted pendulum on a cart",
     size=18, color=ICE)
text(s, 0.8, 5.35, 7.0, 0.5,
     [[("Learn the model from data. ", {"bold": True, "color": ORANGE}),
       ("No equations of motion.", {"color": WHITE})]], size=18)
cartpole_drawing(s, 8.1, 1.55, ICE, SLATE, WHITE, ORANGE, ICE, WHITE)
text(s, 8.1, 4.8, 4.4, 0.4, "Unstable upright equilibrium, θ = 0", size=12, color=ICE, align=PP_ALIGN.CENTER)
notes(s, "Hi everyone. My project is about controlling a robot without first writing down its "
         "physics. I take an inverted pendulum on a cart, which is unstable when upright, learn a "
         "linear model of it directly from recorded data using Dynamic Mode Decomposition with "
         "Control, and use that model to design a controller that balances it.")

# =============================================================== 2: goal
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "Goal: balance an unstable robot using only data")
card(s, 0.6, 1.5, 5.75, 2.45)
text(s, 0.9, 1.7, 5.15, 2.2,
     [[("The problem", {"bold": True, "size": 18, "color": RED})],
      "Classical control first derives the equations of motion (Euler–Lagrange) to get the "
      "state transition matrix A and control matrix B. For complex, soft or poorly calibrated robots this is slow, "
      "sensitive to wrong parameters, and misses unmodelled effects."],
     size=16, space_after=6)
card(s, 0.6, 4.15, 5.75, 2.6, fill=NAVY)
text(s, 0.9, 4.35, 5.15, 2.3,
     [[("Our goal", {"bold": True, "size": 18, "color": ORANGE})],
      [("Learn A and B directly from sensor data with DMDc, then use them to design an LQR "
        "controller that holds the pendulum upright, and check it works as well as a "
        "controller built from the exact physics.", {"color": WHITE})]],
     size=16, space_after=6)
text(s, 6.85, 1.5, 5.9, 0.4, "Objectives (from the proposal)", size=18, bold=True)
objs = [("Simulate non-linear trajectories", "Record cart-pole data under random, persistently exciting forces"),
        ("SVD truncation", "Filter measurement noise and keep only the dominant directions"),
        ("Data-driven model identification", "Extract the state transition matrix A and control matrix B with DMDc"),
        ("Controllability & spectrum analysis", "Eigenvalues (stability) and controllability (control authority)"),
        ("Closed-loop validation", "Design LQR from the learned model; benchmark against baselines")]
for i, (h, d) in enumerate(objs):
    y = 2.05 + i * 0.95
    badge(s, 6.85, y, 0.55, str(i + 1), size=16)
    text(s, 7.6, y - 0.03, 5.1, 0.35, h, size=16, bold=True)
    text(s, 7.6, y + 0.32, 5.1, 0.5, d, size=14, color=SLATE)
footer(s, 2)
notes(s, "Normally, to control a robot you first derive its equations of motion to get the matrices "
         "A and B. That is slow and breaks when the parameters are wrong. My goal is to learn A and B "
         "from data instead, using DMDc, and then design an LQR controller that keeps the pendulum "
         "upright. The proposal had five objectives, shown on the right, and I'll follow them in order.")

# =============================================================== 3: the system
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "The system: an inverted pendulum on a cart")
cartpole_drawing(s, 0.8, 1.45, SLATE, SLATE, NAVY, ORANGE, ICE, NAVY)
text(s, 0.6, 4.6, 4.8, 0.3, "A motor pushes the cart left or right to keep the pole upright",
     size=12, color=MUTED, align=PP_ALIGN.CENTER)
card(s, 0.6, 5.05, 4.8, 1.7)
text(s, 0.85, 5.2, 4.3, 1.45,
     [[("Why it's hard: ", {"bold": True, "color": RED}),
       ("upright is unstable. A small tilt doubles every ≈ 0.14 s, so the pole falls in under a second.", {})],
      [("Black box: ", {"bold": True, "color": TEAL}),
       ("the simulator plays the real robot. The learning method never sees its equations, only its recorded data.", {})]],
     size=14, space_after=6)

rows = [("Symbol", "What it measures", "Unit"),
        ("p", "cart position along the track", "m"),
        ("dp/dt", "cart velocity", "m/s"),
        ("θ", "pole angle from upright (θ = 0 is upright)", "rad"),
        ("dθ/dt", "pole angular velocity", "rad/s"),
        ("u", "input: horizontal force on the cart", "N")]
tbl = s.shapes.add_table(len(rows), 3, Inches(5.9), Inches(1.5), Inches(6.83), Inches(2.9)).table
tbl.columns[0].width, tbl.columns[1].width, tbl.columns[2].width = Inches(1.1), Inches(4.73), Inches(1.0)
for r, row in enumerate(rows):
    for c, val in enumerate(row):
        cell = tbl.cell(r, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY if r == 0 else (CARD if r % 2 else WHITE)
        cell.margin_left = cell.margin_right = Inches(0.12)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.text = val
        f = tf.paragraphs[0].runs[0].font
        f.size = Pt(15 if r else 14)
        f.bold = r == 0 or (c == 0)
        f.name = MATH if (c == 0 and r) else BODY
        f.color.rgb = WHITE if r == 0 else (ORANGE if (c == 0 and r == 5) else NAVY)
text(s, 5.9, 4.55, 6.83, 0.3,
     [[("State x = [p, dp/dt, θ, dθ/dt]", {"bold": True}), ("  (4 numbers)    ", {}),
       ("Input u", {"bold": True, "color": ORANGE}), ("  (1 number)", {})]], size=15)
card(s, 5.9, 5.05, 6.83, 1.7)
text(s, 6.15, 5.2, 6.35, 0.35, "Simulation settings", size=15, bold=True)
text(s, 6.15, 5.6, 6.35, 1.1,
     ["Cart mass 1 kg  ·  pole mass 0.3 kg  ·  pole length 0.5 m  ·  friction 0.1 N·s/m",
      "Full non-linear equations, Runge–Kutta 4 integration",
      "Sampled every 10 ms (100 Hz); force held constant between samples"],
     size=14, color=SLATE, space_after=3, bullets=True)
footer(s, 3)
notes(s, "The system is a pole balanced on a cart. A motor pushes the cart with force u. The state has "
         "four numbers: cart position and velocity, pole angle and angular velocity. Upright is "
         "unstable: a small tilt doubles about every 0.14 seconds. I simulate it with the full "
         "non-linear equations, but the simulator only plays the role of the real robot. The learning "
         "method never sees those equations, only the data it records.")

# =============================================================== 4: data extraction
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "How we extract the data: 40 short excitation experiments")
steps = [("Start near upright",
          "Random start each time: cart within ±0.2 m, pole tilt within ±3°, small random velocities."),
         ("Push with a random force",
          "For 0.4 s apply 4 random sine waves (0.2–5 Hz) plus white noise, peak ≈ 2 N. This "
          "“persistent excitation” moves the system in every direction."),
         ("Record the snapshots",
          [[("Every ", {}), eq("Δt = 10 ms"), (" log the snapshot ", {}), eq("xₖ"),
            (" (4 states) and control ", {}), eq("uₖ"), (", with sensor noise (std 0.005). "
            "Stop if the tilt passes 34°.", {})]]),
         ("Repeat 40 times",
          "Short bursts are needed: one long run would just show a fallen pole.")]
for i, (h, d) in enumerate(steps):
    y = [1.5, 2.6, 3.85, 5.05][i]
    badge(s, 0.6, y, 0.6, str(i + 1), size=18)
    text(s, 1.4, y - 0.02, 5.3, 0.35, h, size=17, bold=True)
    text(s, 1.4, y + 0.36, 5.3, 0.8, d, size=14, color=SLATE)
pic = s.shapes.add_picture(DATA_FIG, Inches(7.0), Inches(1.45), width=Inches(5.73))
pic.name = "Recorded bursts"
card(s, 0.6, 6.2, 12.13, 0.6, fill=NAVY)
text(s, 0.85, 6.2, 11.7, 0.6,
     [[("Result: ", {"bold": True, "color": ORANGE}),
       ("40 bursts × 40 samples = 1,600 snapshot pairs  ", {"color": WHITE}),
       eq("(xₖ, uₖ) → xₖ₊₁", color=WHITE), ("  (16 s of data)", {"color": WHITE})]],
     size=16, anchor=MSO_ANCHOR.MIDDLE)
footer(s, 4)
notes(s, "This is how the data is collected. Because the upright pendulum falls so fast, I can't record "
         "one long experiment. Instead I run 40 short ones. Each starts close to upright with a small "
         "random offset. I push the cart for 0.4 seconds with a random force, a mix of sine waves and "
         "noise, so that every direction of motion gets excited. Every 10 milliseconds I record the "
         "four states and the force, with sensor noise added like a real sensor. The plot shows six of "
         "these bursts. In total that's 1,600 snapshots, about 16 seconds of data.")

# =============================================================== 5: method SVD + DMDc
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "Method 1: learn A and B with SVD + DMDc")
mats = [("X", "4 × 1,600", "state snapshots xₖ", 1.1),
        ("X′", "4 × 1,600", "time-shifted snapshots xₖ₊₁", 1.1),
        ("Υ", "1 × 1,600", [[("controls ", {}), eq("Υ = [u₁, …, uₘ₋₁]")]], 0.55)]
for i, (nm, dim, cap, h) in enumerate(mats):
    x = 0.6 + i * 2.55
    b = shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 1.45 + (1.1 - h) / 2, 2.3, h, ORANGE if nm == "Υ" else SLATE)
    b.adjustments[0] = 0.12
    text(s, x, 1.45 + (1.1 - h) / 2, 2.3, h,
         [[eq(nm + "  ", size=22, bold=True, color=WHITE), (dim, {"size": 13, "color": WHITE})]],
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x - 0.1, 2.62, 2.5, 0.3, cap, size=13, color=SLATE, align=PP_ALIGN.CENTER)
card(s, 8.35, 1.45, 4.38, 1.5, fill=NAVY)
text(s, 8.5, 1.55, 4.08, 1.3,
     [[("Find the unknown A and B such that", {"color": ICE, "size": 14})],
      [eq("X′ ≈ AX + BΥ = GΩ", size=24, bold=True, color=WHITE)],
      [eq("G = [A B],  Ω = [X; Υ]", color=ICE, size=13), ("  ·  columnwise: ", {"color": ICE, "size": 12}),
       eq("xₖ₊₁ = Axₖ + Buₖ", color=ICE, size=13)]],
     align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, space_after=2)

boxes = [("SVD of the input space Ω (rank p)",
          [[eq("Ω ≈ Ũ Σ̃ Ṽ*"), (" with ", {}), eq("Ũ = [Ũ₁; Ũ₂]"), (" (∗ = conjugate transpose).", {})],
           "Keep the first p singular values (optimal hard threshold); the rest is mostly noise."]),
         ("Approximate G = [A B]",
          [[eq("Ā = X′ Ṽ Σ̃⁻¹ Ũ₁*       B̄ = X′ Ṽ Σ̃⁻¹ Ũ₂*")],
           [("The state rows ", {}), eq("Ũ₁"), (" and control row ", {}), eq("Ũ₂"),
            (" separate A from B; plain DMD (", {}), eq("X′ ≈ AX"), (") cannot.", {})]]),
         ("SVD of the output space X′ (rank r)",
          [[eq("X′ ≈ Û Σ̂ V̂*"), (",  ", {}), eq("Ã = Û*ĀÛ"), (",  ", {}), eq("B̃ = Û*B̄"), (". Here n = 4, so r = 4.", {})],
           [eq("ÃW = WΛ"), (" gives the DMD eigenvalues λ and modes ", {}), eq("Φ = X′ṼΣ̃⁻¹Ũ₁*ÛW"), (".", {})]]),
         ("Our addition: remove the noise bias (TLS)",
          [[("Noise in X makes least squares under-estimate how unstable the pole is. Before step 1 we "
             "project ", {}), eq("[X; Υ; X′]"), (" onto its top n + l = 5 singular vectors (total least squares).", {})]])]
for i, (h, body) in enumerate(boxes):
    x = 0.6 + (i % 2) * 6.17
    y = 3.15 + (i // 2) * 1.9
    card(s, x, y, 5.96, 1.75)
    badge(s, x + 0.2, y + 0.2, 0.45, str(i + 1), size=14)
    text(s, x + 0.8, y + 0.2, 4.95, 0.4, h, size=16, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.8, y + 0.68, 4.95, 1.0, body, size=14, color=SLATE, space_after=3)
footer(s, 5)
notes(s, "The recordings go into three matrices: X holds the state snapshots, X-prime the same snapshots "
         "one step later, and Upsilon the controls. We want the state transition matrix A and the "
         "control matrix B with X-prime ≈ A X + B Upsilon, which we write as G times Omega. Step 1: "
         "take the SVD of the input space Omega and keep the first p singular values, using the optimal "
         "hard threshold. Step 2: this gives A-bar and B-bar; splitting U-tilde into its state rows and "
         "control row is what separates A from B, which plain DMD can't do. Step 3: an SVD of the output "
         "space X-prime gives the reduced model A-tilde and B-tilde; its eigendecomposition gives the DMD "
         "eigenvalues lambda and modes Phi. With four states, r is four. Step 4, my addition: sensor "
         "noise biases the fit, so I first clean the data with a total-least-squares projection.")

# =============================================================== 6: method analysis + LQR + test
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "Method 2: analyse the model, design LQR, test it")
cols = [("Analyse the model", TEAL,
         [[("Eigenvalues: ", {"bold": True}), eq("|λ| > 1"), (", i.e. ", {}), eq("Re(ω) > 0"), (" with ", {}),
           eq("ω = ln(λ)/Δt"), (", is an unstable mode (the falling pole).", {})],
          [("Kalman's rank condition: ", {"bold": True}), eq("C = [B, AB, …, Aⁿ⁻¹B]"),
           (", rank(C) = n = 4: one force can steer all 4 states.", {})],
          [("Gramian ", {"bold": True}), eq("W"), eq("c", sub=True), eq(" = Σ AᵏBBᵀ(Aᵏ)ᵀ"), (": tr(", {}),
           eq("W"), eq("c", sub=True), (") = average controllability.", {})],
          [("Driver nodes ", {"bold": True}), eq("N"), eq("D", sub=True), (" (Liu et al.): one input is enough.", {})]]),
        ("Design the controller (LQR)", ORANGE,
         [[("Continuous time: ", {"bold": True}), eq("Ā = exp(𝒜Δt)"), (", so ", {}),
           eq("exp([𝒜 ℬ; 0 0]Δt) = [Ā B̄; 0 I]"), (" gives 𝒜, ℬ.", {})],
          [("Feedback law ", {"bold": True}), eq("u = −Kx"), (" minimising ", {}), eq("J = ∫(xᵀQx + uᵀRu)dt"), (".", {})],
          [eq("Q = diag(10, 1, 100, 1)"), (": pole angle matters most; ", {}), eq("R = 0.1"), (".", {})],
          [eq("K = R⁻¹ℬᵀP"), (", where P solves the Riccati equation.", {})]]),
        ("Test on the non-linear robot", NAVY,
         [[("40 random starts: tilt up to 17°, cart up to 0.5 m off centre.", {})],
          [("Sensor noise on, force limited to ±30 N.", {})],
          [("Success: ", {"bold": True}), ("pole within 1.1° and cart within 5 cm, and staying there.", {})],
          [("Compared with: ", {"bold": True}), ("LQR from exact physics, LQR from wrong "
           "physics (parameters ×0.7, ×1.5), PD on angle only.", {})]])]
for i, (h, col, items) in enumerate(cols):
    x = 0.6 + i * 4.13
    card(s, x, 1.5, 3.87, 4.3)
    shape(s, MSO_SHAPE.OVAL, x + 0.25, 1.72, 0.45, 0.45, col)
    text(s, x + 0.85, 1.67, 2.85, 0.6, h, size=17, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.25, 2.45, 3.4, 3.25, items, size=14, color=SLATE, space_after=8, bullets=True)
card(s, 0.6, 6.0, 12.13, 0.75, fill=NAVY)
text(s, 0.85, 6.0, 11.7, 0.75,
     [[("Key point: ", {"bold": True, "color": ORANGE}),
       ("our controller is designed only from the learned A and B. The true equations are used only to "
        "build the comparison controllers and to simulate the robot.", {"color": WHITE})]],
     size=15, anchor=MSO_ANCHOR.MIDDLE)
footer(s, 6)
notes(s, "With A and B learned, I first analyse them: DMD eigenvalues lambda with magnitude above one, or "
         "omega = ln(lambda)/Delta-t with positive real part, are unstable modes. Kalman's rank condition "
         "on the controllability matrix C checks that one force can steer all four states, and the "
         "trace of the Gramian W_c measures average controllability. Then I convert the model to "
         "continuous time with a matrix logarithm and design an LQR controller, u = −Kx. It picks the gain K that balances keeping the "
         "state small against using too much force; I weight the pole angle most heavily. Finally I "
         "test the controller on the full non-linear simulator from 40 random starting positions, with "
         "sensor noise and a force limit, and compare it with controllers built from the exact physics, "
         "from deliberately wrong physics, and a simple PD controller.")

# =============================================================== 7: identification results
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "Result 1: DMDc learns the true dynamics")
pic = s.shapes.add_picture(os.path.join(RES, "fig3_eigenvalues.png"), Inches(0.6), Inches(1.5), width=Inches(7.7))
pic.name = "Eigenvalue plot"
ytxt = 1.5 + pic.height / 914400 + 0.15
text(s, 0.6, ytxt, 7.7, 1.3,
     [[("How to read it: ", {"bold": True, "color": NAVY}),
       ("each marker is one DMD eigenvalue λ (left) or its continuous-time version ", {}),
       eq("ω = ln(λ)/Δt"), (" (right). Black ○ = true model, red × = DMDc, blue ▲ = plain DMD, "
        "which ignores the controls. ", {}), eq("Re(ω) > 0"), (" is unstable. Red × on black ○ means the "
        "learned model is correct.", {})]],
     size=14, color=SLATE)
stats = [("0.0018", "max error vs the true eigenvalues λ", "vs 0.0103 for plain DMD (6× worse)", TEAL),
         ("ω = +4.95", "learned unstable eigenvalue (1/s)", "true value +5.04: the falling pole", ORANGE),
         ("rank(C) = 4", "Kalman's rank condition holds", "1 driver node: the cart force alone is enough", NAVY)]
for i, (big, lab, sub, col) in enumerate(stats):
    y = 1.5 + i * 1.75
    card(s, 8.7, y, 4.03, 1.5)
    text(s, 8.95, y + 0.15, 3.6, 0.7, big, size=34, bold=True, color=col, font=HEAD)
    text(s, 8.95, y + 0.82, 3.6, 0.3, lab, size=14, bold=True)
    text(s, 8.95, y + 1.1, 3.6, 0.3, sub, size=12, color=SLATE)
footer(s, 7)
notes(s, "First result: did we learn the right model? Each marker is a DMD eigenvalue lambda, or on the "
         "right its continuous-time version omega. "
         "The black circles are the true model, the red crosses are DMDc, and they sit on top of each "
         "other, with a maximum error of 0.0018. Plain DMD, the blue triangles, ignores the force and "
         "gets them wrong, even inventing oscillations. DMDc finds the unstable eigenvalue omega at plus "
         "4.95 per second versus 5.04 in reality, and the controllability matrix has full rank, so one "
         "driver input, the cart force, is enough.")

# =============================================================== 8: closed-loop results
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "Result 2: data-driven LQR matches exact physics")
cd = CategoryChartData()
cd.categories = ["DMDc-LQR (data only)", "LQR, exact physics", "LQR, params ×0.7", "LQR, params ×1.5"]
cd.add_series("Mean settling time (s)", (1.60, 1.57, 1.31, 2.14))
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.6), Inches(1.5), Inches(7.6), Inches(4.3), cd)
gf.name = "Settling time chart"
ch = gf.chart
style_chart_text(ch)
ch.has_legend = False
chart_title(ch, "Mean time to settle upright (s), 40 random starts; shorter is better")
plot = ch.plots[0]
plot.gap_width = 60
plot.has_data_labels = True
dl = plot.data_labels
dl.number_format, dl.number_format_is_linked = '0.00" s"', False
dl.position = XL_LABEL_POSITION.OUTSIDE_END
dl.font.size, dl.font.bold, dl.font.color.rgb = Pt(13), True, NAVY
for i, col in enumerate([ORANGE, SLATE, ICE, ICE]):
    pt = plot.series[0].points[i]
    pt.format.fill.solid()
    pt.format.fill.fore_color.rgb = col
ch.category_axis.reverse_order = True
ch.category_axis.format.line.color.rgb = ICE
ch.category_axis.tick_labels.font.size = Pt(13)
va = ch.value_axis
va.visible = False
va.has_major_gridlines = False
va.maximum_scale, va.minimum_scale = 2.6, 0
text(s, 0.6, 5.95, 7.6, 0.8,
     [[("Every LQR stabilised all 40 starts. ", {"bold": True, "color": NAVY}),
       ("PD on the angle only (no model) failed every time: the pole stays up but the cart drifts away.", {})]],
     size=14, color=SLATE)
card(s, 8.6, 1.5, 4.13, 1.65)
text(s, 8.85, 1.62, 3.7, 0.8, "100 %", size=40, bold=True, color=TEAL, font=HEAD)
text(s, 8.85, 2.42, 3.7, 0.7, "of 40 random starts stabilised by the data-driven controller",
     size=14, color=NAVY)
card(s, 8.6, 3.4, 4.13, 2.75)
text(s, 8.85, 3.55, 3.7, 0.4, "Feedback gains K are almost identical", size=15, bold=True)
text(s, 8.85, 4.05, 3.7, 2.6,
     [[("Learned   ", {"bold": True, "color": ORANGE}), ("[−9.4, −11.7, −74.5, −14.8]", {})],
      [("Physics    ", {"bold": True, "color": SLATE}), ("[−10.0, −11.8, −75.0, −14.9]", {})],
      [("K says how hard to push for each state error. Matching gains mean the data-driven "
        "controller behaves like the physics one, but it was learned from 16 s of noisy data "
        "with no equations.", {"size": 13, "color": SLATE})]],
     size=14, space_after=8)
footer(s, 8)
notes(s, "Second result: does the controller work? Each controller runs on the full non-linear "
         "simulator from 40 random starting tilts, with noise and a force limit. The data-driven LQR "
         "stabilises all 40, settling in 1.60 seconds on average, versus 1.57 for the controller built "
         "from the exact physics. Its gains are almost identical to the physics gains, even though they "
         "came purely from 16 seconds of noisy data. A simple angle-only PD controller fails every "
         "time because the cart drifts off.")

# =============================================================== 9: robustness
s = prs.slides.add_slide(BLANK)
bg(s, WHITE)
title(s, "Result 3: SVD de-noising makes DMDc robust")
cd = CategoryChartData()
cd.categories = ["0", "0.002", "0.005", "0.01", "0.02", "0.05"]
cd.add_series("Plain DMDc", (100, 100, 100, 8, 0, 0))
cd.add_series("DMDc + SVD/TLS de-noising", (100, 100, 100, 100, 100, 19))
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.6), Inches(1.5), Inches(7.6), Inches(4.45), cd)
gf.name = "Noise tolerance chart"
ch = gf.chart
style_chart_text(ch)
chart_title(ch, "Closed-loop success rate (%) vs amount of sensor noise (std)")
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
text(s, 0.6, 6.1, 7.6, 0.7,
     [[("How to read it: ", {"bold": True, "color": NAVY}),
       ("moving right = noisier sensors. Plain DMDc (red) collapses at 0.01; with SVD/TLS "
        "de-noising (teal) it still works at 0.02.", {})]], size=14, color=SLATE)
cards = [("4×", "more sensor noise tolerated", "TLS works up to 0.02; plain DMDc fails at 0.01", TEAL),
         ("2 s", "of data is enough", "5 bursts (200 snapshots) → 100 % success", ORANGE),
         ("50 → 4", "sensor channels → model states", "Optimal hard threshold keeps p = 5 (4 states + 1 input)", NAVY)]
for i, (big, lab, sub, col) in enumerate(cards):
    y = 1.5 + i * 1.75
    card(s, 8.6, y, 4.13, 1.5)
    text(s, 8.85, y + 0.15, 3.6, 0.7, big, size=34, bold=True, color=col, font=HEAD)
    text(s, 8.85, y + 0.82, 3.6, 0.3, lab, size=14, bold=True)
    text(s, 8.85, y + 1.1, 3.7, 0.3, sub, size=12, color=SLATE)
footer(s, 9)
notes(s, "Third result: how robust is it? Moving right on the chart means noisier sensors. Plain DMDc "
         "collapses at noise 0.01, because noise makes the pole look less unstable than it is, so the "
         "controller is too weak. With the SVD-based clean-up, total least squares, it keeps 100 percent "
         "success up to 0.02, four times more noise. Only about two seconds of data are needed. And if "
         "the four states are hidden inside 50 noisy sensor channels, the SVD automatically finds that "
         "only four directions matter and builds a 4-state model.")

# =============================================================== 10: takeaways
s = prs.slides.add_slide(BLANK)
bg(s, NAVY)
title(s, "Takeaways", color=WHITE)
take = [("1", "No equations needed", "DMDc learned A and B from 16 s of noisy data. The controller "
                                     "matched physics-based LQR: 1.60 s vs 1.57 s, 100 % success."),
        ("2", "Input separation is essential", "DMDc separates the control matrix B from the state "
                                               "transition matrix A; plain DMD mis-identifies it (6× larger error)."),
        ("3", "SVD makes it practical", "Truncation and TLS de-noising give 4× noise tolerance and "
                                        "compress 50 sensors to a 4-state model.")]
for i, (n, head, desc) in enumerate(take):
    y = 1.6 + i * 1.3
    badge(s, 0.6, y, 0.7, n, size=20)
    text(s, 1.6, y - 0.02, 11.1, 0.4, head, size=19, bold=True, color=WHITE)
    text(s, 1.6, y + 0.42, 11.1, 0.8, desc, size=15, color=ICE)
text(s, 0.6, 5.85, 12.1, 0.5,
     "Refs: Proctor, Brunton & Kutz (2016); Kutz et al. (2016); Liu, Slotine & Barabási (2011); "
     "Brunton & Kutz (2019); Gavish & Donoho (2014); Hemati et al. (2017)", size=11, color=ICE)
footer(s, 10, dark=True)
notes(s, "To sum up: a controller designed purely from data matches one designed from the exact "
         "physics. The control-aware part of DMDc is what makes that possible, and SVD-based "
         "de-noising makes it robust to realistic sensor noise. Thank you, I'm happy to take questions.")

prs.save(OUT)
print("saved", OUT)
