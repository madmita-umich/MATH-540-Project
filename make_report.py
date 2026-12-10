"""
Builds the final project report  MATH540_Final_Report.docx  (and a PDF
copy through Microsoft Word, if available).

    pip install python-docx latex2mathml lxml
    python make_report.py

Layout follows the IEEE conference template: US Letter, Times New Roman 10 pt,
two columns, Roman-numeral section headings, numbered equations, "Fig. n."
captions below figures, "TABLE n" captions above tables and IEEE references.
Equations are native Word equations (LaTeX -> MathML -> OMML through Office's
MML2OMML.XSL), so they stay editable in Word.
"""
import copy
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, Twips
from latex2mathml.converter import convert as latex_to_mathml
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.environ.get("REPORT_OUT", os.path.join(HERE, "MATH540_Final_Report.docx"))
XSL_CANDIDATES = [r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL",
                  r"C:\Program Files (x86)\Microsoft Office\root\Office16\MML2OMML.XSL"]
XSL = etree.XSLT(etree.parse(next(p for p in XSL_CANDIDATES if os.path.exists(p))))

FONT = "Times New Roman"
COL_W = 5040          # column width in twips (3.5 in)
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]

# --------------------------------------------------------------------------- #
# Author block -- edit here
# --------------------------------------------------------------------------- #
AUTHORS = [("Madhumita Singh and Leonid Serbinov", ["MATH/BIOINF 540, Fall 2026", "University of Michigan",
                            "Ann Arbor, MI, USA", "madmita@umich.edu"])]
TITLE = ("Equation-Free Robotic Control: Dynamic Mode Decomposition with Control "
         "for Low-Rank System Identification and LQR Stabilization")

# --------------------------------------------------------------------------- #
# References (numbered automatically in order of first citation; course rule: 1-8)
# --------------------------------------------------------------------------- #
REFS = {
    "proctor": 'J. L. Proctor, S. L. Brunton, and J. N. Kutz, "Dynamic mode decomposition with control," '
               '*SIAM J. Appl. Dyn. Syst.*, vol. 15, no. 1, pp. 142–161, 2016.',
    "kutz": 'J. N. Kutz, S. L. Brunton, B. W. Brunton, and J. L. Proctor, *Dynamic Mode Decomposition: '
            'Data-Driven Modeling of Complex Systems*. Philadelphia, PA, USA: SIAM, 2016.',
    "liu": 'Y.-Y. Liu, J.-J. Slotine, and A.-L. Barabási, "Controllability of complex networks," '
           '*Nature*, vol. 473, no. 7346, pp. 167–173, 2011.',
    "yuan": 'Z. Yuan, C. Zhao, Z. Di, W.-X. Wang, and Y.-C. Lai, "Exact controllability of complex '
            'networks," *Nat. Commun.*, vol. 4, Art. no. 2447, 2013.',
    "brunton": 'S. L. Brunton and J. N. Kutz, *Data-Driven Science and Engineering: Machine Learning, '
               'Dynamical Systems, and Control*. Cambridge, U.K.: Cambridge Univ. Press, 2019.',
    "gavish": 'M. Gavish and D. L. Donoho, "The optimal hard threshold for singular values is 4/√3," '
              '*IEEE Trans. Inf. Theory*, vol. 60, no. 8, pp. 5040–5053, 2014.',
    "hemati": 'M. S. Hemati, C. W. Rowley, E. A. Deem, and L. N. Cattafesta, "De-biasing the dynamic mode '
              'decomposition for applied Koopman spectral analysis of noisy datasets," *Theor. Comput. '
              'Fluid Dyn.*, vol. 31, no. 4, pp. 349–368, 2017.',
    "ronquist": 'S. Ronquist *et al.*, "Algorithm for cellular reprogramming," *Proc. Natl. Acad. Sci. '
                'USA*, vol. 114, no. 45, pp. 11832–11837, 2017.',
}

ABSTRACT = ("A robot is a small network: its states (positions and velocities) are nodes, and the physics "
            "couples them through weighted, directed edges that a motor can drive. We ask whether this "
            "network can be learned from sensor data alone, well enough to control the robot. Using dynamic "
            "mode decomposition with control (DMDc), we learn the state network of a nonlinear inverted "
            "pendulum on a cart from 16 s of noisy data. The learned network matches the true one: its "
            "unstable eigenvalue is +4.95 s⁻¹ (true +5.04 s⁻¹), it is fully controllable from a single "
            "driver node, and a linear quadratic regulator (LQR) designed from it stabilizes 100% of 40 "
            "random starts, as fast as a controller designed from the exact physics. SVD-based de-noising "
            "makes the method tolerate four times more sensor noise.")

# --------------------------------------------------------------------------- #
# Content.  Markup inside text:  $latex$  **bold**  *italic*  [@ref,@ref]
#           [#key] -> number of an equation / figure / table
# --------------------------------------------------------------------------- #
C = []
def H1(t): C.append(("h1", t))
def H2(t): C.append(("h2", t))
def P(t, indent=True): C.append(("p", t, indent))
def EQ(latex, key=None): C.append(("eq", latex, key))
def FIG(fname, key, caption, width=3.45, wide=False): C.append(("fig", fname, key, caption, width, wide))
def TAB(key, title, rows, widths, align=None): C.append(("tab", key, title, rows, widths, align))
def BUL(items): C.append(("bul", items))


H1("Introduction")
P("Classical robot control starts from equations of motion: an engineer derives them, measures masses, "
  "lengths and friction, linearizes, and only then designs a feedback law. For soft, flexible or poorly "
  "calibrated robots this is slow, and every modeling error is passed on to the controller.")
P("We take a network view instead. Write the linearized robot as $\\dot{x} = \\mathcal{A}x + "
  "\\mathcal{B}u$. Each state is a *node*, each nonzero entry $\\mathcal{A}_{ij}$ is a weighted, directed "
  "*edge* from state $j$ to state $i$, and the motor force $u$ is an external *driver node* that injects "
  "signal through the edges in $\\mathcal{B}$. Knowing this network, its edges, its stability, and "
  "which nodes must be driven, is exactly what is needed to control the robot.")
P("**Data.** Our network is an inverted pendulum on a cart (cart mass 1 kg, pendulum mass 0.3 kg, "
  "length 0.5 m, cart friction 0.1 N·s/m), the classical benchmark for balancing robots. It has four "
  "states, $x = [p,\\, \\dot{p},\\, \\theta,\\, \\dot{\\theta}]^{T}$ (cart position and velocity, "
  "pole angle from upright and its rate), and one input, the force $u$ on the cart. The robot is "
  "simulated with its full nonlinear equations and treated as a black box: the analysis sees only "
  "recorded sensor logs.")
P("**Question.** Can dynamic mode decomposition with control (DMDc) [@proctor,@kutz] learn this "
  "interaction network from data well enough (i) to recover its key network properties, stability and "
  "controllability [@liu], and (ii) to design a controller that balances the real, nonlinear robot? "
  "And how much data and how much sensor noise can it handle?")

H1("Methods")
H2("Data Extraction")
P("The upright pole falls in under a second, so one long recording would only describe a fallen "
  "pendulum. We therefore record 40 short bursts (Fig. [#f:data]). Each starts near upright (tilt "
  "within ±3°), pushes the cart for 0.4 s with a random force (four random sinusoids of 0.2–5 Hz plus "
  "white noise, 2 N peak) and records the state $x_k$ and force $u_k$ every $\\Delta t = 10$ ms, adding "
  "Gaussian sensor noise (std 0.005). The random force is *persistently exciting*: it pushes the robot "
  "in every direction, so the data can separate the natural dynamics from the effect of the input. "
  "Stacking the bursts gives the snapshot matrices")
EQ(r"X=\left[x_{1},\dots,x_{m-1}\right],\qquad X'=\left[x_{2},\dots,x_{m}\right],", "snap")
EQ(r"\Upsilon=\left[u_{1},\dots,u_{m-1}\right],", "snap2")
P("with $X, X' \\in \\mathbb{R}^{4\\times1600}$ and $\\Upsilon \\in \\mathbb{R}^{1\\times1600}$: "
  "1,600 snapshot pairs, or 16 s of data.", indent=False)
FIG("fig0_data_bursts.png", "f:data",
    "Six of the 40 recorded bursts. Top: recorded pole angle; bottom: random force applied to the cart.",
    width=3.1)
H2("SVD Truncation and DMDc")
P("DMDc [@proctor] fits the discrete-time network $x_{k+1} = Ax_k + Bu_k$, i.e.")
EQ(r"X'\approx AX+B\Upsilon=G\Omega,\qquad G=\begin{bmatrix}A & B\end{bmatrix},\;\Omega=\begin{bmatrix}X\\\Upsilon\end{bmatrix}.", "model")
P("The least-squares solution needs a pseudoinverse of $\\Omega$, which we take from its SVD "
  "truncated to rank $p$, $\\Omega \\approx \\tilde{U}\\tilde{\\Sigma}\\tilde{V}^{*}$. Small singular "
  "values mostly describe noise, so we keep only those above the optimal hard threshold [@gavish]. "
  "Splitting $\\tilde{U} = [\\tilde{U}_1;\\, \\tilde{U}_2]$ into state and input rows gives",
  indent=False)
EQ(r"\bar{A}=X'\tilde{V}\tilde{\Sigma}^{-1}\tilde{U}_{1}^{*},\qquad\bar{B}=X'\tilde{V}\tilde{\Sigma}^{-1}\tilde{U}_{2}^{*}.", "abar")
P("A second SVD, $X' \\approx \\hat{U}\\hat{\\Sigma}\\hat{V}^{*}$ (rank $r$), gives the reduced "
  "model $\\tilde{A} = \\hat{U}^{*}\\bar{A}\\hat{U}$, $\\tilde{B} = \\hat{U}^{*}\\bar{B}$, whose "
  "eigenvalues $\\lambda$ ($\\tilde{A}W = W\\Lambda$) are the DMD eigenvalues. With four measured "
  "states $r = 4$; the reduction matters when there are many redundant sensors (Section III-D). "
  "Plain DMD, which fits $X' \\approx AX$ and ignores $\\Upsilon$, serves as a baseline.", indent=False)
P("Noise in $X$ biases least squares and makes the pole look less unstable than it is. As a "
  "de-noising step (our addition, after [@hemati]), we first project $[X;\\, \\Upsilon;\\, X']$ onto "
  "its top $n + l = 5$ singular vectors, because noise-free data satisfy $X' = AX + B\\Upsilon$ and "
  "this stacked matrix has rank 5. Finally, the continuous-time network $(\\mathcal{A}, \\mathcal{B})$ "
  "follows from $\\bar{A} = \\exp(\\mathcal{A}\\Delta t)$ by a matrix logarithm [@kutz], and each "
  "eigenvalue maps to $\\omega = \\ln(\\lambda)/\\Delta t$; $\\mathrm{Re}(\\omega) > 0$ is unstable.")
H2("Network Analysis: Controllability")
P("A network is controllable if the driver nodes can steer it to any state. By Kalman's rank "
  "condition, this holds if and only if")
EQ(r"\mathcal{C}=\left[B,\;AB,\;A^{2}B,\;A^{3}B\right],\qquad\mathrm{rank}\left(\mathcal{C}\right)=n=4.", "ctrb")
P("To measure *how* controllable the network is, we use the controllability Gramian over $K = 100$ "
  "steps (1 s),", indent=False)
EQ(r"W_{c}=\sum_{k=0}^{K-1}A^{k}BB^{T}\left(A^{k}\right)^{T},", "gram")
P("whose trace measures average controllability and whose smallest eigenvalue measures the energy "
  "needed for the hardest direction. The minimum number of driver nodes $N_D$ is the largest geometric "
  "multiplicity of the eigenvalues of $A$ [@liu,@yuan].", indent=False)
H2("Controller Design and Test")
P("From the learned $(\\mathcal{A}, \\mathcal{B})$ we design an LQR [@brunton]: the feedback "
  "$u = -Kx$ minimizing $\\int (x^{T}Qx + u^{T}Ru)\\, dt$, with $Q = \\mathrm{diag}(10, 1, 100, 1)$ "
  "and $R = 0.1$. We test it on the *nonlinear* robot from 40 random starts (tilt up to 17°, cart up "
  "to 0.5 m off center) with sensor noise and a ±30 N force limit. A run succeeds if the pole settles "
  "within 1.1° and the cart within 5 cm. For comparison, we use an LQR designed from the exact "
  "physics, two LQRs from physics with all masses and the length wrong by ×0.7 and ×1.5, and a PD "
  "controller that uses the angle only.")

H1("Results")
H2("The Learned Network Matches the True Network")
P("All five singular values of $\\Omega$ (60.9, 21.7, 4.54, 3.67, 0.99) carry signal, so $p = 5$. "
  "Fig. [#f:net] compares the learned network with the true linearization. DMDc recovers every strong "
  "edge within about 5%: the destabilizing gravity loop $\\theta \\to \\dot{\\theta}$ (+25.2 vs. "
  "+25.5), the coupling $\\theta \\to \\dot{p}$ (−3.07 vs. −2.94), and both input edges "
  "$u \\to \\dot{p}$ and $u \\to \\dot{\\theta}$ (+1.01 and −2.01 vs. +1 and −2). Only the weak "
  "friction edge $\\dot{p} \\to \\dot{\\theta}$ (+0.20) is missed.")
FIG("fig9_state_network.png", "f:net",
    "The cart–pole as a directed, weighted network. Arrow j → i is the entry 𝒜ᵢⱼ (or ℬᵢ for the input "
    "u, the driver node); green is positive and red negative. Left: true linearization; right: "
    "learned by DMDc from data only.", width=6.6, wide=True)
P("The spectra agree as well (Fig. [#f:eig]). The largest distance between a learned and a true DMD "
  "eigenvalue is 0.0018, while plain DMD, which ignores the input, is six times worse (0.0103) and "
  "invents a pair of oscillatory eigenvalues. The unstable eigenvalue, the falling pole, is found at "
  "$\\omega = +4.95\\ \\mathrm{s^{-1}}$ (true +5.04), and its stable mirror at −5.08 (true −5.06).")
FIG("fig3_eigenvalues.png", "f:eig",
    "Left: DMD eigenvalues λ near the unit circle; right: continuous-time eigenvalues ω = ln(λ)/Δt. "
    "Black circles: true; red crosses: DMDc; blue triangles: plain DMD (ignores the input).", width=6.6, wide=True)
H2("Controllability: One Driver Node Suffices")
P("Both networks satisfy Kalman's rank condition with $\\mathrm{rank}(\\mathcal{C}) = 4$ and have "
  "$N_D = 1$: the single cart force steers all four states (Table [#t:ctrb]). The condition number of "
  "$\\mathcal{C}$ and the smallest Gramian eigenvalue agree within 4% and 7%. The Gramian trace is 15% "
  "lower for the learned network, because the slow cart modes are poorly resolved by 0.4 s bursts "
  "(learned eigenvalues +0.18 and −0.19 vs. true 0 and −0.08).")
TAB("t:ctrb", "Network Properties of the Learned vs. True Model",
    [["Property", "DMDc", "True"],
     ["Rank of $\\mathcal{C}$", "4", "4"],
     ["Condition number of $\\mathcal{C}$", "1.19 × 10⁶", "1.15 × 10⁶"],
     ["Smallest eigenvalue of $W_c$", "5.92 × 10⁻⁶", "6.33 × 10⁻⁶"],
     ["Trace $\\mathrm{tr}(W_c)$", "20.5", "24.1"],
     ["Driver nodes $N_D$", "1", "1"],
     ["Unstable $\\omega$ [s⁻¹]", "+4.95", "+5.04"]],
    [2340, 1350, 1350], align=["l", "c", "c"])
H2("The Learned Network Balances the Real Robot")
P("The LQR designed only from data stabilizes all 40 starts on the nonlinear robot, with a mean "
  "settling time of 1.60 s against 1.57 s for the LQR from the exact physics, and the same control "
  "effort $\\int u^{2}dt$ (Table [#t:cl]). The two angle gains differ by less than 1%. Wrong physics is costly: a ×0.7 "
  "parameter error needs 56% more effort, and a ×1.5 error settles 34% slower. The PD controller keeps "
  "the pole up but lets the cart drift away (Fig. [#f:cl]).")
TAB("t:cl", "Closed-Loop Test on the Nonlinear Robot (40 Random Starts)",
    [["Controller", "Success", "Settle [s]", "Effort"],
     ["DMDc-LQR (data only)", "100%", "1.60", "8.2"],
     ["LQR, exact physics", "100%", "1.57", "8.3"],
     ["LQR, parameters ×0.7", "100%", "1.31", "12.9"],
     ["LQR, parameters ×1.5", "100%", "2.14", "8.3"],
     ["PD on angle only", "0%", "—", "2.6"]],
    [2040, 900, 1050, 1050], align=["l", "c", "c", "c"])
FIG("fig5_closed_loop.png", "f:cl",
    "Balancing the nonlinear robot from a 14° tilt with sensor noise. Top to bottom: pole angle, cart "
    "position and force. The data-driven LQR (blue) and the exact-physics LQR (black dashed) almost "
    "coincide; the PD controller (red) lets the cart drift away.", width=3.2)
H2("How Much Data and Noise? SVD De-Noising Is Key")
P("Repeating the pipeline with 1 to 40 bursts shows that two bursts (0.8 s of data) already give a "
  "stabilizing controller with de-noising, and five bursts (2 s) give 100% success for both variants "
  "(Fig. [#f:eff]). "
  "Fig. [#f:noise] raises the sensor noise. Plain DMDc collapses at a noise std of 0.01 (8% success), "
  "because the noise bias weakens the LQR gain. With de-noising, every test still succeeds at 0.02, a "
  "fourfold gain.")
FIG("fig6_data_efficiency.png", "f:eff",
    "Data efficiency at sensor noise 0.005: eigenvalue error (left) and closed-loop success (right) "
    "versus the number of snapshots, for plain DMDc and DMDc with de-noising.")
FIG("fig7_noise_tolerance.png", "f:noise",
    "Noise tolerance (40 bursts). Left to right: eigenvalue error, closed-loop success, and mean "
    "settling time, for plain DMDc and DMDc with SVD (TLS) de-noising.", width=6.6, wide=True)
P("Real robots log many redundant channels. When we map the four states to 50 noisy sensors "
  "($y = Cx + \\eta$), the singular values of $\\Omega$ show five large values above a flat noise "
  "floor, and the optimal hard threshold picks $p = 5$ automatically (Fig. [#f:svd]). Truncation "
  "shrinks the model from 50 to 4 states, and with de-noising the eigenvalue error drops from 0.21 "
  "to 0.003.")
FIG("fig8_sensor_svd.png", "f:svd",
    "50 noisy sensor channels. Left: singular values of Ω with the optimal hard threshold (p = 5); "
    "right: eigenvalues without truncation, with truncation, and with truncation plus de-noising.", width=6.6, wide=True)

H1("Conclusion")
P("**So what?** A robot's interaction network can be learned from a few seconds of sensor data and "
  "used directly for control. DMDc recovered the edges, the unstable eigenvalue and the controllability "
  "structure of the cart–pole, and a controller built from it balanced the nonlinear robot as well as "
  "one built from the exact physics, and better than one built from slightly wrong physics. Two "
  "ingredients are essential: separating the input from the dynamics (DMDc, not DMD), and SVD-based "
  "de-noising.")
P("**Limitations.** The model is linear, so it is valid only near upright; slow cart modes and weak "
  "friction edges are poorly identified from short bursts; we assumed that all states are measured; "
  "and all results are in simulation.")
P("**Future scope.** Because nothing in the pipeline is specific to the cart–pole, it extends to:")
BUL(["**More robots:** double and rotary pendulums, self-balancing and legged robots, quadrotors "
     "(12 states, 4 inputs in $\\Upsilon$), soft and flexible arms with many redundant sensors, and "
     "underwater vehicles, whose physics is hard to derive;",
     "**Robot teams:** in a swarm, driver-node analysis [@liu] chooses the fewest leader robots that "
     "must be actuated to steer the whole formation;",
     "**Better models and control:** nonlinear Koopman-type extensions for large motions, model "
     "predictive control to respect force limits, online updating as payloads change, and partial "
     "measurements via observers [@brunton];",
     "**Biological networks:** the same question, which nodes to drive and how, arises in steering gene "
     "regulatory networks during cellular reprogramming [@ronquist], neural stimulation, and disease "
     "control."])


# --------------------------------------------------------------------------- #
# Rendering helpers
# --------------------------------------------------------------------------- #
MML = "{http://www.w3.org/1998/Math/MathML}"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
ACCENTS = {"\u02d9": "\u0307", "\u00a8": "\u0308", "~": "\u0303", "^": "\u0302", "\u00af": "\u0305"}
PAIRS = {"(": ")", "[": "]", "{": "}", "|": "|"}


def _fix_mathml(root):
    """Make latex2mathml output friendlier for Office's MML2OMML.XSL:
    accents become real accents, and bracket pairs become stretchy fences."""
    for mo in root.iter(MML + "mover"):
        acc = mo[-1]
        if acc.tag == MML + "mo" and (acc.text or "") in ACCENTS:
            mo.set("accent", "true")
    # bmatrix: <mo>[</mo><mtable/><mo>]</mo> as siblings inside a longer row
    for el in list(root.iter()):
        kids = list(el)
        for i in range(len(kids) - 2):
            a, mid, b = kids[i], kids[i + 1], kids[i + 2]
            if (a.tag == b.tag == MML + "mo" and mid.tag == MML + "mtable"
                    and a.text in PAIRS and b.text == PAIRS[a.text]):
                fenced = etree.Element(MML + "mfenced", open=a.text, close=b.text, separators="")
                el.replace(a, fenced)
                fenced.append(mid)
                el.remove(b)
    for mrow in list(root.iter(MML + "mrow")):
        kids = list(mrow)
        if len(kids) < 2:
            continue
        a, b = kids[0], kids[-1]
        if (a.tag == b.tag == MML + "mo" and a.text in PAIRS and b.text == PAIRS[a.text]
                and (a.get("fence") == "true" or any(k.tag == MML + "mtable" for k in kids))):
            fenced = etree.Element(MML + "mfenced", open=a.text, close=b.text, separators="")
            inner = etree.SubElement(fenced, MML + "mrow")
            for k in kids[1:-1]:
                inner.append(k)
            parent = mrow.getparent()
            if parent is None:
                continue
            parent.replace(mrow, fenced)
    return root


def omml(latex, size=None, display=False):
    root = _fix_mathml(etree.fromstring(latex_to_mathml(latex).encode()))
    om = copy.deepcopy(XSL(root).getroot())
    for jc in om.iter(f"{{{M_NS}}}mcJc"):
        jc.set(f"{{{M_NS}}}val", "right")
    for chr_ in om.iter(f"{{{M_NS}}}chr"):
        v = chr_.get(f"{{{M_NS}}}val")
        if v in ACCENTS:
            chr_.set(f"{{{M_NS}}}val", ACCENTS[v])
    if size:
        for r in om.iter(f"{{{M_NS}}}r"):
            rpr = OxmlElement("w:rPr")
            sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(int(size * 2)))
            rpr.append(sz)
            t = r.find(f"{{{M_NS}}}t")
            r.insert(list(r).index(t), rpr)
    if display:
        para = etree.Element(f"{{{M_NS}}}oMathPara")
        para.append(om)
        return para
    return om


def set_run(run, size=10, bold=None, italic=None, small_caps=None):
    run.font.name = FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    run.font.size = Pt(size)
    if bold is not None: run.bold = bold
    if italic is not None: run.italic = italic
    if small_caps is not None: run.font.small_caps = small_caps
    return run


def para_fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, before=0, after=0, first=None, keep=False):
    f = p.paragraph_format
    p.alignment = align
    f.space_before, f.space_after = Pt(before), Pt(after)
    f.line_spacing = 1.0
    if first is not None: f.first_line_indent = first
    if keep: f.keep_with_next = True
    return p


TOKEN = re.compile(r"(\$[^$]+\$|\*\*[^*]+\*\*|\*[^*]+\*|\[@[^\]]+\]|\[#[^\]]+\])")


class Builder:
    def __init__(self):
        self.doc = Document()
        self.numbers = {}
        self.cites = {}

    # --- inline text with markup --------------------------------------------
    def rich(self, p, text, size=10, italic=False):
        parts = TOKEN.split(text)
        for i, tok in enumerate(parts):
            if not tok.startswith("$"):
                tok = re.sub(r'"([^"]*)"', "\u201c\\1\u201d", tok).replace("'", "\u2019")
                parts[i] = tok
        for tok in parts:
            if not tok:
                continue
            if tok.startswith("$") and tok.endswith("$") and len(tok) > 1:
                p._p.append(omml(tok[1:-1], size=size if size != 10 else None))
            elif tok.startswith("**"):
                set_run(p.add_run(tok[2:-2]), size, bold=True, italic=italic)
            elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
                set_run(p.add_run(tok[1:-1]), size, italic=not italic)
            elif tok.startswith("[@"):
                nums = []
                for key in [k.strip().lstrip("@") for k in tok[2:-1].split(",")]:
                    if key not in self.cites:
                        self.cites[key] = len(self.cites) + 1
                    nums.append(f"[{self.cites[key]}]")
                set_run(p.add_run(", ".join(nums)), size, italic=italic)
            elif tok.startswith("[#"):
                set_run(p.add_run(str(self.numbers[tok[2:-1]])), size, italic=italic)
            else:
                set_run(p.add_run(tok), size, italic=italic)

    # --- blocks ---------------------------------------------------------------
    def number_items(self):
        n_eq = n_fig = n_tab = 0
        for item in C:
            if item[0] == "eq":
                n_eq += 1
                if item[2]: self.numbers[item[2]] = n_eq
            elif item[0] == "fig":
                n_fig += 1; self.numbers[item[2]] = n_fig
            elif item[0] == "tab":
                n_tab += 1; self.numbers[item[1]] = ROMAN[n_tab - 1]

    def title_block(self):
        d = self.doc
        p = para_fmt(d.paragraphs[0] if d.paragraphs else d.add_paragraph(),
                     WD_ALIGN_PARAGRAPH.CENTER, after=12)
        set_run(p.add_run(TITLE), 24)
        for name, lines in AUTHORS:
            p = para_fmt(d.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER)
            set_run(p.add_run(name), 11)
            for ln in lines:
                p = para_fmt(d.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER)
                set_run(p.add_run(ln), 10, italic=(ln == lines[0]))
        para_fmt(d.add_paragraph(), after=6)

    def two_columns(self):
        sec = self.doc.add_section(WD_SECTION.CONTINUOUS)
        cols = sec._sectPr.find(qn("w:cols"))
        if cols is None:
            cols = OxmlElement("w:cols"); sec._sectPr.append(cols)
        cols.set(qn("w:num"), "2"); cols.set(qn("w:space"), "360")

    def abstract(self):
        p = para_fmt(self.doc.add_paragraph(), first=Inches(0.14))
        set_run(p.add_run("Abstract"), 9, bold=True, italic=True)
        set_run(p.add_run("—"), 9, bold=True)
        set_run(p.add_run(ABSTRACT), 9, bold=True)

    def h1(self, t, numbered=True):
        self.h1n = getattr(self, "h1n", 0) + (1 if numbered else 0)
        self.h2n = 0
        p = para_fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, before=8, after=4, keep=True)
        label = f"{ROMAN[self.h1n - 1]}. {t}" if numbered else t
        set_run(p.add_run(label), 10, small_caps=True)

    def h2(self, t):
        self.h2n += 1
        p = para_fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, before=6, after=3, keep=True)
        set_run(p.add_run(f"{chr(64 + self.h2n)}. {t}"), 10, italic=True)

    def p(self, t, indent=True):
        p = para_fmt(self.doc.add_paragraph(), first=Inches(0.14) if indent else Inches(0))
        self.rich(p, t)

    def eq(self, latex, key):
        self.eqn = getattr(self, "eqn", 0) + 1
        t = self.doc.add_table(rows=1, cols=2)
        t.autofit = False
        widths = (COL_W - 500, 500)
        for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
            gc.set(qn("w:w"), str(w))
        mar = OxmlElement("w:tblCellMar")
        for side in ("left", "right"):
            e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), "0"); e.set(qn("w:type"), "dxa"); mar.append(e)
        t._tbl.tblPr.append(mar)
        c0, c1 = t.cell(0, 0), t.cell(0, 1)
        c0.width, c1.width = Twips(widths[0]), Twips(widths[1])
        p0 = para_fmt(c0.paragraphs[0], WD_ALIGN_PARAGRAPH.CENTER, before=2, after=2)
        p0._p.append(omml(latex, display=True))
        p1 = para_fmt(c1.paragraphs[0], WD_ALIGN_PARAGRAPH.RIGHT, before=2, after=2)
        c1.vertical_alignment = 1
        set_run(p1.add_run(f"({self.eqn})"), 10)

    def bullets(self, items):
        for it in items:
            p = para_fmt(self.doc.add_paragraph(), first=Inches(-0.14))
            p.paragraph_format.left_indent = Inches(0.28)
            p.paragraph_format.tab_stops.add_tab_stop(Inches(0.28))
            set_run(p.add_run("•\t"), 10)
            self.rich(p, it)

    def set_cols(self, n):
        sec = self.doc.add_section(WD_SECTION.CONTINUOUS)
        cols = sec._sectPr.find(qn("w:cols"))
        if cols is None:
            cols = OxmlElement("w:cols"); sec._sectPr.append(cols)
        cols.set(qn("w:num"), str(n)); cols.set(qn("w:space"), "360")

    def fig(self, fname, key, caption, width, wide=False):
        if wide:
            self.set_cols(1)
        self._fig(fname, key, caption, width)
        if wide:
            self.set_cols(2)

    def _fig(self, fname, key, caption, width):
        p = para_fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, before=6, keep=True)
        p.add_run().add_picture(os.path.join(RES, fname), width=Inches(width))
        p = para_fmt(self.doc.add_paragraph(), after=8)
        set_run(p.add_run(f"Fig. {self.numbers[key]}.  "), 8)
        self.rich(p, caption, size=8)

    def tab(self, key, title, rows, widths, align):
        p = para_fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, before=8, keep=True)
        set_run(p.add_run(f"TABLE {self.numbers[key]}"), 8)
        p = para_fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, after=3, keep=True)
        set_run(p.add_run(title), 8, small_caps=True)
        t = self.doc.add_table(rows=len(rows), cols=len(rows[0]))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        tblPr = t._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "bottom"):
            e = OxmlElement(f"w:{edge}")
            e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "8"); e.set(qn("w:color"), "000000")
            borders.append(e)
        tblPr.append(borders)
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = t.cell(i, j)
                cell.width = Twips(widths[j])
                cp = cell.paragraphs[0]
                a = (align or ["c"] * len(row))[j]
                para_fmt(cp, WD_ALIGN_PARAGRAPH.LEFT if a == "l" else WD_ALIGN_PARAGRAPH.CENTER,
                         before=1, after=1, keep=i < len(rows) - 1)
                trPr = t.rows[i]._tr.get_or_add_trPr()
                if trPr.find(qn("w:cantSplit")) is None:
                    trPr.append(OxmlElement("w:cantSplit"))
                if i == 0:
                    tcPr = cell._tc.get_or_add_tcPr()
                    b = OxmlElement("w:tcBorders"); bt = OxmlElement("w:bottom")
                    bt.set(qn("w:val"), "single"); bt.set(qn("w:sz"), "4"); bt.set(qn("w:color"), "000000")
                    b.append(bt); tcPr.append(b)
                    self.rich(cp, f"**{val}**" if "$" not in val else val, size=8)
                else:
                    self.rich(cp, val, size=8)
        grid = t._tbl.tblGrid
        for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
            gc.set(qn("w:w"), str(w))
        para_fmt(self.doc.add_paragraph(), after=4)

    def references(self):
        self.h1("References", numbered=False)
        order = sorted(self.cites, key=self.cites.get)
        unused = [k for k in REFS if k not in self.cites]
        assert not unused, f"uncited references: {unused}"
        for key in order:
            p = para_fmt(self.doc.add_paragraph(), after=1, first=Inches(-0.3))
            p.paragraph_format.left_indent = Inches(0.3)
            p.paragraph_format.tab_stops.add_tab_stop(Inches(0.3))
            set_run(p.add_run(f"[{self.cites[key]}]\t"), 8)
            self.rich(p, REFS[key], size=8)

    def build(self):
        d = self.doc
        sec = d.sections[0]
        sec.page_width, sec.page_height = Inches(8.5), Inches(11)
        sec.top_margin, sec.bottom_margin = Inches(0.75), Inches(1.0)
        sec.left_margin = sec.right_margin = Inches(0.625)
        st = d.styles["Normal"]
        st.font.name, st.font.size = FONT, Pt(10)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        self.number_items()
        self.title_block()
        self.two_columns()
        self.abstract()
        for item in C:
            kind = item[0]
            if kind == "h1": self.h1(item[1])
            elif kind == "h_un": self.h1(item[1], numbered=False)
            elif kind == "h2": self.h2(item[1])
            elif kind == "p": self.p(item[1], item[2])
            elif kind == "eq": self.eq(item[1], item[2])
            elif kind == "bul": self.bullets(item[1])
            elif kind == "fig": self.fig(*item[1:])
            elif kind == "tab": self.tab(*item[1:])
        self.references()
        d.core_properties.title = TITLE
        d.core_properties.author = AUTHORS[0][0]
        d.save(OUT)
        print("saved", OUT)


if __name__ == "__main__":
    Builder().build()
