"""
Builds the IEEE-style project report  DMDc_LQR_IEEE_Report.docx  (and a PDF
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
OUT = os.environ.get("REPORT_OUT", os.path.join(HERE, "DMDc_LQR_IEEE_Report.docx"))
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
# References (numbered automatically in order of first citation)
# --------------------------------------------------------------------------- #
REFS = {
    "proctor": 'J. L. Proctor, S. L. Brunton, and J. N. Kutz, "Dynamic mode decomposition with control," '
               '*SIAM J. Appl. Dyn. Syst.*, vol. 15, no. 1, pp. 142–161, 2016.',
    "kutz": 'J. N. Kutz, S. L. Brunton, B. W. Brunton, and J. L. Proctor, *Dynamic Mode Decomposition: '
            'Data-Driven Modeling of Complex Systems*. Philadelphia, PA, USA: SIAM, 2016.',
    "liu": 'Y.-Y. Liu, J.-J. Slotine, and A.-L. Barabási, "Controllability of complex networks," '
           '*Nature*, vol. 473, no. 7346, pp. 167–173, 2011.',
    "brunton": 'S. L. Brunton and J. N. Kutz, *Data-Driven Science and Engineering: Machine Learning, '
               'Dynamical Systems, and Control*. Cambridge, U.K.: Cambridge Univ. Press, 2019.',
    "moler": 'C. B. Moler, *Numerical Computing with MATLAB*. Philadelphia, PA, USA: SIAM, 2004.',
    "schmid": 'P. J. Schmid, "Dynamic mode decomposition of numerical and experimental data," '
              '*J. Fluid Mech.*, vol. 656, pp. 5–28, 2010.',
    "gavish": 'M. Gavish and D. L. Donoho, "The optimal hard threshold for singular values is 4/√3," '
              '*IEEE Trans. Inf. Theory*, vol. 60, no. 8, pp. 5040–5053, 2014.',
    "hemati": 'M. S. Hemati, C. W. Rowley, E. A. Deem, and L. N. Cattafesta, "De-biasing the dynamic mode '
              'decomposition for applied Koopman spectral analysis of noisy datasets," *Theor. Comput. '
              'Fluid Dyn.*, vol. 31, no. 4, pp. 349–368, 2017.',
    "kalman": 'R. E. Kalman, "Mathematical description of linear dynamical systems," *J. SIAM Control '
              'Ser. A*, vol. 1, no. 2, pp. 152–192, 1963.',
    "yuan": 'Z. Yuan, C. Zhao, Z. Di, W.-X. Wang, and Y.-C. Lai, "Exact controllability of complex '
            'networks," *Nat. Commun.*, vol. 4, Art. no. 2447, 2013.',
    "anderson": 'B. D. O. Anderson and J. B. Moore, *Optimal Control: Linear Quadratic Methods*. '
                'Englewood Cliffs, NJ, USA: Prentice-Hall, 1990.',
    "williams": 'M. O. Williams, I. G. Kevrekidis, and C. W. Rowley, "A data-driven approximation of the '
                'Koopman operator: Extending dynamic mode decomposition," *J. Nonlinear Sci.*, vol. 25, '
                'no. 6, pp. 1307–1346, 2015.',
    "korda": 'M. Korda and I. Mezić, "Linear predictors for nonlinear dynamical systems: Koopman operator '
             'meets model predictive control," *Automatica*, vol. 93, pp. 149–160, 2018.',
    "kaiser": 'E. Kaiser, J. N. Kutz, and S. L. Brunton, "Sparse identification of nonlinear dynamics for '
              'model predictive control in the low-data limit," *Proc. R. Soc. A*, vol. 474, no. 2219, '
              'Art. no. 20180335, 2018.',
    "zhang": 'H. Zhang, C. W. Rowley, E. A. Deem, and L. N. Cattafesta, "Online dynamic mode decomposition '
             'for time-varying systems," *SIAM J. Appl. Dyn. Syst.*, vol. 18, no. 3, pp. 1586–1609, 2019.',
    "ronquist": 'S. Ronquist *et al.*, "Algorithm for cellular reprogramming," *Proc. Natl. Acad. Sci. '
                'USA*, vol. 114, no. 45, pp. 11832–11837, 2017.',
}

# --------------------------------------------------------------------------- #
# Content.  Markup inside text:  $latex$  **bold**  *italic*  [@ref,@ref]
#           [#key] -> number of an equation / figure / table
# --------------------------------------------------------------------------- #
C = []
def H1(t): C.append(("h1", t))
def H2(t): C.append(("h2", t))
def P(t, indent=True): C.append(("p", t, indent))
def EQ(latex, key=None): C.append(("eq", latex, key))
def FIG(fname, key, caption, width=3.45): C.append(("fig", fname, key, caption, width))
def TAB(key, title, rows, widths, align=None): C.append(("tab", key, title, rows, widths, align))
def BUL(items): C.append(("bul", items))


H1("Introduction")
P("Classical model-based control of a robot starts from its equations of motion. An engineer derives "
  "them with Newton–Euler or Euler–Lagrange mechanics, measures masses, lengths and friction "
  "coefficients, linearizes the result about an operating point, and only then designs a feedback "
  "law. For soft, flexible, or poorly calibrated robots this is slow and error prone, and the "
  "resulting controller inherits every modeling error. An appealing alternative is to identify the "
  "state transition matrix $A$ and the control matrix $B$ *directly from sensor logs* and to design the "
  "controller from the identified model, without ever writing the physics down.")
P("Dynamic mode decomposition (DMD) [@schmid,@kutz] extracts a best-fit linear operator from "
  "time-shifted snapshot matrices with a truncated singular value decomposition (SVD). Standard DMD, "
  "however, assumes an unforced system; when an actuator is pushing the robot, the effect of the input "
  "is wrongly absorbed into $A$ and the spectrum is corrupted. DMD with control (DMDc) [@proctor] "
  "removes this bias by regressing on the stacked state and control snapshots, and so recovers $A$ and "
  "$B$ separately. Because the SVD keeps only the dominant directions of the data, DMDc also yields a "
  "low-rank model when the robot logs many redundant channels.")
P("This project, carried out for MATH/BIOINF 540, tests whether such an *equation-free* pipeline is "
  "good enough to stabilize an unstable robot. We use the inverted pendulum on a cart, the classical "
  "benchmark for underactuated balance control, simulated with its full nonlinear dynamics and "
  "treated as a black box. The five objectives of the project proposal are: (1) simulate trajectories; "
  "(2) SVD truncation; (3) DMDc identification; (4) controllability and spectrum analysis; and (5) "
  "closed-loop LQR validation. Our contributions are:")
BUL(["a complete, reproducible DMDc → LQR pipeline that uses the course notation and "
     "never accesses the equations of motion;",
     "an analysis of the identified model with Kalman's rank condition, the controllability "
     "Gramian, and the network driver-node count of Liu *et al.* [@liu];",
     "a Monte-Carlo closed-loop comparison against an LQR designed from the exact physics, against "
     "LQRs designed from miscalibrated physics, and against a model-free PD controller;",
     "three studies of data efficiency, noise tolerance, and SVD compression of a 50-channel sensor "
     "array, including a total-least-squares (TLS) de-biasing step [@hemati] that extends the "
     "tolerated sensor noise by a factor of four."])
P("The code, figures and data of this report are available at "
  "https://github.com/madmita-umich/MATH-540-Project.")

H1("Background")
H2("Dynamic Mode Decomposition")
P("Let $x_k \\in \\mathbb{R}^{n}$ be the state measured at time $t_k = k\\Delta t$, $k = 1, \\dots, m$. "
  "DMD arranges the snapshots into the state snapshot matrix "
  "$X = [x_1, \\dots, x_{m-1}]$ and the time-shifted matrix $X' = [x_2, \\dots, x_m]$ and seeks the "
  "matrix $A$ that best satisfies $X' \\approx AX$. The least-squares solution is $A = X'X^{\\dagger}$, "
  "where the pseudoinverse $X^{\\dagger}$ is computed from the truncated SVD $X \\approx U\\Sigma V^{*}$ "
  "[@kutz,@moler]. The eigenvalues $\\lambda$ of $A$ are the DMD eigenvalues; for a sampling interval "
  "$\\Delta t$ they map to continuous-time eigenvalues")
EQ(r"\omega=\frac{\ln\left(\lambda\right)}{\Delta t},", "omega")
P("so a mode is unstable when $|\\lambda| > 1$, or equivalently $\\mathrm{Re}(\\omega) > 0$.", indent=False)
H2("DMD with Control")
P("With control snapshots $u_k \\in \\mathbb{R}^{l}$ collected in "
  "$\\Upsilon = [u_1, \\dots, u_{m-1}]$, DMDc [@proctor] fits the discrete-time model")
EQ(r"x_{k+1}=Ax_{k}+Bu_{k}\quad\Rightarrow\quad X'\approx AX+B\Upsilon=G\Omega,", "model")
P("where $G = \\begin{bmatrix}A & B\\end{bmatrix}$ and $\\Omega = [X;\\, \\Upsilon]$ is the input space. Solving for $G$ "
  "rather than $A$ alone is what separates the natural dynamics from the actuation. The algorithm is "
  "detailed in Section IV-B.", indent=False)
H2("Controllability")
P("A linear system is controllable when any state can be reached from any other in finite time. "
  "Kalman's rank condition [@kalman] states that this is the case if and only if the controllability "
  "matrix")
EQ(r"\mathcal{C}=\left[B,\;AB,\;A^{2}B,\;\dots,\;A^{n-1}B\right]", "ctrb")
P("has $\\mathrm{rank}(\\mathcal{C}) = n$. A rank test is a yes/no answer, so we also use the "
  "discrete-time controllability Gramian over $K$ steps,", indent=False)
EQ(r"W_{c}=\sum_{k=0}^{K-1}A^{k}BB^{T}\left(A^{k}\right)^{T},", "gram")
P("whose trace $\\mathrm{tr}(W_c)$ measures average controllability and whose smallest eigenvalue "
  "measures the energy needed to move the state in its hardest direction. Viewing $A$ as a weighted "
  "network of interacting states, the minimum number of driver nodes $N_D$ that must be actuated is the "
  "largest geometric multiplicity of the eigenvalues of $A$ [@liu,@yuan].", indent=False)
H2("Linear Quadratic Regulator")
P("For a continuous-time linear model $\\dot{x} = \\mathcal{A}x + \\mathcal{B}u$, the LQR "
  "[@anderson,@brunton] chooses the state feedback $u = -Kx$ that minimizes")
EQ(r"J=\int_{0}^{\infty}\left(x^{T}Qx+u^{T}Ru\right)dt,", "cost")
P("with $K = R^{-1}\\mathcal{B}^{T}P$, where $P$ solves the algebraic Riccati equation", indent=False)
EQ(r"\mathcal{A}^{T}P+P\mathcal{A}-P\mathcal{B}R^{-1}\mathcal{B}^{T}P+Q=0.", "riccati")
P("The LQR is not part of the course notes, so this subsection uses the standard notation of "
  "[@brunton].", indent=False)

H1("System and Data")
H2("The Robot: Inverted Pendulum on a Cart")
P("The robot is a cart of mass $M$ moving on a track, carrying a point mass $m$ on a massless rod of "
  "length $L$ (Table [#t:par]). A motor applies a horizontal force $u$ to the cart. The state is "
  "$x = [p,\\, \\dot{p},\\, \\theta,\\, \\dot{\\theta}]^{T}$: cart position and velocity, and the pole "
  "angle from upright and its rate. The Euler–Lagrange equations give")
EQ(r"\ddot{p}=\frac{u-d\dot{p}+mL\dot{\theta}^{2}\sin\theta-mg\sin\theta\cos\theta}{M+m\sin^{2}\theta},", "eom1")
EQ(r"\ddot{\theta}=\frac{g\sin\theta-\ddot{p}\cos\theta}{L}.", "eom2")
P("The upright equilibrium $\\theta = 0$ is unstable: its linearization has a real eigenvalue at "
  "$\\omega = +5.04\\ \\mathrm{s^{-1}}$, so a small tilt doubles about every 0.14 s and the pole falls "
  "in under a second. Equations ([#eom1])–([#eom2]) are integrated with a fourth-order Runge–Kutta "
  "scheme, with the force held constant between samples (zero-order hold) as a digital controller "
  "would do. **The identification pipeline never sees these equations**; they serve only as the "
  "\"real robot\" that produces sensor logs and as a source for the physics-based benchmark "
  "controller.", indent=False)
TAB("t:par", "Cart–Pole and Data-Collection Parameters",
    [["Quantity", "Symbol", "Value"],
     ["Cart mass", "$M$", "1.0 kg"], ["Pendulum mass", "$m$", "0.3 kg"],
     ["Pendulum length", "$L$", "0.5 m"], ["Cart friction", "$d$", "0.1 N·s/m"],
     ["Gravity", "$g$", "9.81 m/s²"], ["Sampling interval", "$\\Delta t$", "0.01 s (100 Hz)"],
     ["Bursts × samples", "—", "40 × 40"], ["Snapshot pairs", "$m-1$", "1,600 (16 s)"],
     ["Input amplitude", "—", "2 N peak"], ["Sensor noise (std)", "—", "0.005"]],
    [2000, 1000, 2040], align=["l", "c", "c"])
H2("Data Extraction")
P("An unstable robot cannot be logged in one long run: the pole falls within a second and the data "
  "would describe only a fallen pendulum. We therefore record 40 short *excitation bursts* "
  "(Fig. [#f:data]). Each burst:")
BUL(["starts near upright, with a random cart position within ±0.2 m, a random tilt within ±3°, and small "
     "random velocities;",
     "applies a persistently exciting force for 0.4 s: the sum of four random sinusoids between 0.2 and "
     "5 Hz plus white noise, scaled to a 2 N peak. Persistent excitation makes the data rich enough to "
     "separate the effect of $A$ from that of $B$;",
     "records the snapshot $x_k$ and the control $u_k$ every $\\Delta t = 10$ ms, adding Gaussian "
     "measurement noise (std 0.005) to what is recorded, but not to the physics;",
     "stops early if the pole passes 0.6 rad (34°), which keeps the data in the region where a linear "
     "model is meaningful."])
FIG("fig0_data_bursts.png", "f:data",
    "Six of the 40 recorded excitation bursts. Top: recorded pole angle; bottom: applied random force. "
    "Each burst lasts 0.4 s and is sampled every 10 ms.")
H2("Snapshot Matrices")
P("Every column of the data is one snapshot pair $(x_k, u_k) \\to x_{k+1}$, so columns from different "
  "bursts can simply be placed side by side. Stacking the 40 bursts gives")
EQ(r"X,\;X'\in\mathbb{R}^{4\times1600},\qquad\Upsilon\in\mathbb{R}^{1\times1600},", "sizes")
P("with $n = 4$ states and $l = 1$ control, i.e., 16 s of data in total.", indent=False)

H1("Methods")
H2("SVD Truncation and Rank Selection")
P("Small singular values of $\\Omega$ mostly describe measurement noise, and inverting them "
  "($1/\\sigma$) amplifies that noise. We therefore keep only the first $p$ singular values. The "
  "truncation value can be fixed, chosen from a scree plot (cumulative energy "
  "$\\sum\\sigma^2$), or chosen automatically with the optimal hard threshold of Gavish and Donoho "
  "[@gavish], which for an unknown noise level keeps the singular values above")
EQ(r"\tau=\left(0.56\beta^{3}-0.95\beta^{2}+1.82\beta+1.43\right)\sigma_{\mathrm{med}},", "tau")
P("where $\\beta$ is the aspect ratio of the matrix and $\\sigma_{\\mathrm{med}}$ is its median "
  "singular value. By the Eckart–Young theorem, the truncated SVD is the best rank-$p$ approximation of "
  "the data.", indent=False)
H2("DMDc Algorithm")
P("Following the course notes and [@proctor], the identification consists of five steps:")
P("*Step 1 — SVD of the input space*, truncated to rank $p$:", indent=False)
EQ(r"\Omega\approx\tilde{U}\tilde{\Sigma}\tilde{V}^{*},\qquad\tilde{U}=\begin{bmatrix}\tilde{U}_{1}\\\tilde{U}_{2}\end{bmatrix},", "svd1")
P("where $\\tilde{U}_1 \\in \\mathbb{R}^{n\\times p}$ holds the state rows and "
  "$\\tilde{U}_2 \\in \\mathbb{R}^{l\\times p}$ the control rows, and $^{*}$ denotes the conjugate "
  "transpose.", indent=False)
P("*Step 2 — approximate* $G = \\begin{bmatrix}A & B\\end{bmatrix}$:", indent=False)
EQ(r"\bar{A}=X'\tilde{V}\tilde{\Sigma}^{-1}\tilde{U}_{1}^{*},\qquad\bar{B}=X'\tilde{V}\tilde{\Sigma}^{-1}\tilde{U}_{2}^{*}.", "abar")
P("*Step 3 — SVD of the output space*, $X' \\approx \\hat{U}\\hat{\\Sigma}\\hat{V}^{*}$, truncated to "
  "rank $r$, which gives the reduced-order model", indent=False)
EQ(r"\tilde{A}=\hat{U}^{*}\bar{A}\hat{U},\qquad\tilde{B}=\hat{U}^{*}\bar{B}.", "atilde")
P("*Step 4 — eigendecomposition* $\\tilde{A}W = W\\Lambda$, which gives the DMD eigenvalues "
  "$\\lambda$ on the diagonal of $\\Lambda$.", indent=False)
P("*Step 5 — DMD modes*:", indent=False)
EQ(r"\Phi=X'\tilde{V}\tilde{\Sigma}^{-1}\tilde{U}_{1}^{*}\hat{U}W.", "modes")
P("With four directly measured states we keep $r = n = 4$, so $\\tilde{A}$ is similar to $\\bar{A}$. "
  "The reduction of Step 3 becomes essential when the robot logs many redundant channels "
  "(Section V-F).", indent=False)
H2("Total-Least-Squares De-Biasing")
P("Ordinary least squares assumes that only $X'$ is noisy. When $X$ is noisy too, the regression is "
  "biased toward zero: the identified eigenvalues shrink, the falling pole looks less unstable than it "
  "is, and the resulting LQR gain is too weak. Noise-free data satisfy $X' = AX + B\\Upsilon$ exactly, so "
  "the stacked matrix $Z = [X;\\, \\Upsilon;\\, X']$ has rank $n + l = 5$. Following the TLS-DMD idea of "
  "Hemati *et al.* [@hemati], extended here to include the control, we project all three blocks onto "
  "the first five right singular vectors of $Z$ before running DMDc. This step is *our addition* to the "
  "standard algorithm.")
H2("From Discrete to Continuous Time")
P("The identified model is discrete ($\\Delta t$ = 10 ms), while the proposal calls for a "
  "continuous-time LQR. As in [@kutz], $\\bar{A} = \\exp(\\mathcal{A}\\Delta t)$; including the "
  "control through the zero-order hold gives")
EQ(r"\exp\left(\begin{bmatrix}\mathcal{A}&\mathcal{B}\\0&0\end{bmatrix}\Delta t\right)=\begin{bmatrix}\bar{A}&\bar{B}\\0&I\end{bmatrix},", "zoh")
P("so a matrix logarithm of the right-hand side returns $\\mathcal{A}$ and $\\mathcal{B}$ exactly.",
  indent=False)
H2("Controller Design and Validation Protocol")
P("The LQR ([#cost])–([#riccati]) is designed on the identified $(\\mathcal{A}, \\mathcal{B})$ with "
  "$Q = \\mathrm{diag}(10, 1, 100, 1)$, which penalizes the pole angle most, and $R = 0.1$. It is tested "
  "on the *nonlinear* simulator from 40 random initial conditions with $|\\theta_0| \\le 0.3$ rad (17°) "
  "and $|p_0| \\le 0.5$ m, sensor noise of std 0.005 in the feedback, a ±30 N force limit, and an 8 s "
  "horizon. A run succeeds if the pole never falls and the state settles with $|\\theta| < 0.02$ rad "
  "(1.1°) and $|p| < 5$ cm. We compare with four baselines: an *oracle* LQR designed from the exact "
  "Jacobian linearization; two *miscalibrated* LQRs whose masses and length are off by factors of 0.7 "
  "and 1.5; and a PD controller acting on the angle only ($k_p = 40$, $k_d = 6$).")

H1("Results")
H2("Identification Accuracy")
P("All five singular values of $\\Omega$ (60.9, 21.7, 4.54, 3.67, 0.99) carry signal, so $p = 5$ "
  "and $r = 4$. With TLS de-biasing, the largest distance between an identified and a true DMD "
  "eigenvalue is 0.0018, against 0.0103 for plain DMD, which ignores the control (Fig. [#f:eig]). "
  "Plain DMD also invents a pair of oscillatory eigenvalues that the robot does not have. The "
  "identified continuous-time model is")
EQ(r"\mathcal{A}_{\mathrm{id}}=\begin{bmatrix}-0.02&1.00&0.07&0.00\\0.02&0.01&-3.07&0.10\\-0.05&0.00&0.05&1.00\\0.07&0.05&25.23&-0.19\end{bmatrix},", "aid")
P("against the true Jacobian", indent=False)
EQ(r"\mathcal{A}=\begin{bmatrix}0&1&0&0\\0&-0.10&-2.94&0\\0&0&0&1\\0&0.20&25.51&0\end{bmatrix},", "atrue")
P("with $\\mathcal{B}_{\\mathrm{id}} = [0.01,\\, 1.01,\\, 0.00,\\, -2.01]^{T}$ against "
  "$\\mathcal{B} = [0,\\, 1,\\, 0,\\, -2]^{T}$. The dominant entries, gravity's effect on the pole "
  "(25.2 vs. 25.5) and the force's effect on cart and pole (1.01 and −2.01 vs. 1 and −2), are recovered "
  "within about 1%. The unstable eigenvalue is found at $\\omega = +4.95\\ \\mathrm{s^{-1}}$ (true "
  "+5.04) and its stable mirror at $-5.08$ (true $-5.06$). On an unseen validation burst, the "
  "one-step relative prediction error is $1.5\\times10^{-3}$, and a free 0.4 s rollout of the model "
  "tracks the nonlinear robot closely (Fig. [#f:pred]).", indent=False)
FIG("fig3_eigenvalues.png", "f:eig",
    "Spectrum analysis. Left: DMD eigenvalues λ near the unit circle; right: continuous-time "
    "eigenvalues ω = ln(λ)/Δt. Black circles: true linearization; red crosses: DMDc; blue triangles: "
    "plain DMD, which ignores the control. Re(ω) > 0 is unstable.")
FIG("fig4_prediction.png", "f:pred",
    "Open-loop prediction on an unseen validation burst. Black: nonlinear robot; red dashed: DMDc "
    "model rollout from the same initial state and forces.")
H2("Spectrum and Controllability")
P("Table [#t:ctrb] compares the controllability analysis of the learned and true models. Both satisfy "
  "Kalman's rank condition with $\\mathrm{rank}(\\mathcal{C}) = 4$ and need a single driver node "
  "($N_D = 1$), i.e., the cart force alone can steer all four states. The quantitative metrics agree as "
  "well: the condition number of $\\mathcal{C}$ is within 4%, and the smallest Gramian eigenvalue is "
  "within 7%. The 1 s Gramian trace is 15% lower for the learned model, a consequence of the slow "
  "cart modes discussed in Section VI.")
TAB("t:ctrb", "Controllability and Spectrum of Learned vs. True Model (K = 100)",
    [["Metric", "DMDc", "True"],
     ["Rank of $\\mathcal{C}$", "4", "4"],
     ["Condition number of $\\mathcal{C}$", "1.19 × 10⁶", "1.15 × 10⁶"],
     ["Smallest eigenvalue of $W_c$", "5.92 × 10⁻⁶", "6.33 × 10⁻⁶"],
     ["Trace $\\mathrm{tr}(W_c)$", "20.5", "24.1"],
     ["Driver nodes $N_D$", "1", "1"],
     ["Spectral radius $\\mathrm{max}|\\lambda|$", "1.051", "1.052"],
     ["Unstable $\\omega$ [s⁻¹]", "+4.95", "+5.04"]],
    [2340, 1350, 1350], align=["l", "c", "c"])
H2("Closed-Loop Stabilization")
P("The LQR designed only from data stabilizes all 40 random starts on the nonlinear robot, with a mean "
  "settling time of 1.60 s against 1.57 s for the oracle LQR and a nearly identical control effort "
  "(Table [#t:cl]). The feedback gains are $K = [-9.42, -11.65, -74.53, -14.75]$ for DMDc and "
  "$[-10.00, -11.80, -74.95, -14.93]$ for the exact physics: the two angle gains differ by less than "
  "1%, and the largest difference (6%) is in the cart-position gain. The miscalibrated LQRs still "
  "stabilize the robot, but a ×0.7 error costs 56% more control effort and a ×1.5 error slows settling "
  "by 34%. The PD controller keeps the pole up but lets the cart drift away and therefore never "
  "settles. Fig. [#f:cl] shows a typical run from $\\theta_0 = 14^\\circ$.")
TAB("t:cl", "Closed-Loop Benchmark on the Nonlinear Robot (40 Random Starts)",
    [["Controller", "Success", "Settle [s]", "$\\int u^2 dt$"],
     ["DMDc-LQR (data only)", "100%", "1.60", "8.2"],
     ["LQR, exact physics", "100%", "1.57", "8.3"],
     ["LQR, parameters ×0.7", "100%", "1.31", "12.9"],
     ["LQR, parameters ×1.5", "100%", "2.14", "8.3"],
     ["PD on angle only", "0%", "—", "2.6"]],
    [2040, 900, 1050, 1050], align=["l", "c", "c", "c"])
FIG("fig5_closed_loop.png", "f:cl",
    "Closed-loop stabilization on the nonlinear robot from θ₀ = 14°, p₀ = 0.3 m with sensor noise. "
    "From top: pole angle, cart position, and applied force. The DMDc-LQR (blue) and the oracle LQR "
    "(black dashed) are almost indistinguishable; the PD controller (red) lets the cart drift away.")
H2("Data Efficiency")
P("Fig. [#f:eff] repeats the full pipeline with 1 to 40 bursts (40 to 1,600 snapshots), three data "
  "seeds and 12 closed-loop tests each. A single 0.4 s burst is not enough for either method. With TLS, "
  "two bursts (80 snapshots, 0.8 s of data) already give a stabilizing controller, and from five bursts "
  "(200 snapshots, 2 s) on both methods succeed in 100% of the tests. The identification error of "
  "plain DMDc stalls near 0.04 because of the noise bias, whereas TLS-DMDc keeps improving to 0.0018.")
FIG("fig6_data_efficiency.png", "f:eff",
    "Experiment A: data efficiency at sensor noise 0.005. Left: largest eigenvalue error; right: "
    "closed-loop success rate, versus the number of snapshots.")
H2("Noise Tolerance")
P("Fig. [#f:noise] increases the sensor noise. Plain DMDc works up to a noise std of 0.005 but "
  "collapses at 0.01 (8% success), because the noise bias makes the pole look less unstable and the "
  "LQR gain too weak. With TLS de-biasing, the eigenvalue error stays at or below 0.01 up to a noise "
  "std of 0.02 and every test still succeeds, a fourfold gain in tolerated noise. At 0.05 both methods "
  "fail.")
FIG("fig7_noise_tolerance.png", "f:noise",
    "Experiment B: noise tolerance with 40 bursts. Left to right: eigenvalue error, closed-loop "
    "success rate, and mean settling time of the successful runs, for plain DMDc and TLS-DMDc.")
H2("SVD Compression of a High-Dimensional Sensor Array")
P("Real robots log many correlated channels: encoders, IMUs, motor currents, and camera features. To "
  "emulate this, we map the four states to 50 sensors through a random matrix, $y = Cx + \\eta$, with "
  "noise of std 0.05. The singular values of $\\Omega = [Y;\\, \\Upsilon]$ show five large values (four "
  "states plus one control) above a flat noise floor, and the optimal hard threshold selects $p = 5$ "
  "automatically (Fig. [#f:svd]). Without truncation the model has 50 states and a cloud of spurious "
  "eigenvalues. Truncation to $r = 4$ reduces it to four states, and adding TLS in the reduced "
  "coordinates $\\tilde{x} = \\hat{U}^{*}y$ brings the eigenvalue error down from 0.21 to 0.003.")
FIG("fig8_sensor_svd.png", "f:svd",
    "Experiment C: 50 noisy sensor channels. Left: singular values of Ω with the optimal hard threshold "
    "(p = 5); right: discrete eigenvalues without truncation, with SVD truncation, and with truncation "
    "plus TLS.")

H1("Discussion and Limitations")
P("The experiments confirm the central claim of the proposal: a controller designed from 16 s of "
  "noisy sensor data, without any equations of motion, performs as well as one designed from the exact "
  "physics, and better than one designed from physics with wrong parameters. They also show that the "
  "two ingredients the proposal emphasized are both necessary. Separating the input (DMDc rather than "
  "DMD) reduces the eigenvalue error by a factor of six, and SVD-based de-noising (truncation and TLS) "
  "is what makes the method robust to realistic sensor noise and redundant sensors.")
P("The study has several limitations. First, the *slow cart modes are poorly identified*: the true "
  "model has eigenvalues at $\\omega = 0$ (cart position) and $\\omega \\approx -0.08$ (friction), "
  "while DMDc estimates +0.18 and −0.19. Bursts of 0.4 s cannot resolve time scales of 5–10 s; the LQR "
  "is insensitive to this error, but longer or closed-loop data collection would fix it. Second, the "
  "model is *linear*, so it is valid only near the upright equilibrium; swing-up from the hanging "
  "position would need a nonlinear model. Third, we assumed that the *full state is measured*. "
  "Fourth, all results are *in simulation*, so friction, backlash, actuator saturation and delays of "
  "a physical robot are absent. Finally, very small data sets give noisy outcomes (e.g., the dip of "
  "TLS-DMDc at three bursts in Fig. [#f:eff]), so results with few snapshots should be averaged over "
  "many seeds.")

H1("Future Scope")
P("The pipeline is generic: nothing in it is specific to the cart-pole except the data. Any system "
  "that can be excited around an operating point and logged at a fixed rate can be treated the same "
  "way, with $n$ states and $l$ control channels in $\\Upsilon$.")
H2("Extension to Other Robots")
BUL(["**Higher-order balancing robots.** Double and triple inverted pendulums, rotary (Furuta) "
     "pendulums, two-wheeled self-balancing robots, and reaction-wheel balancers are all unstable at "
     "their operating point and are natural next steps; their derivations become tedious quickly, "
     "while the DMDc pipeline is unchanged.",
     "**Aerial robots.** A quadrotor at hover has 12 states and four rotor inputs ($l = 4$). DMDc "
     "handles several inputs directly through the rows of $\\Upsilon$, and the controllability "
     "analysis reveals which rotor combinations are needed.",
     "**Legged and humanoid robots.** Balance about a stance posture can be learned from joint encoders "
     "and IMU logs, where contact and compliance make first-principles models inaccurate.",
     "**Flexible manipulators and soft robots.** Continuum and soft robots are notoriously hard to "
     "model but easy to instrument with many markers or strain sensors. Experiment C shows that SVD "
     "truncation compresses such redundant channels to the few states that matter.",
     "**Marine and underwater vehicles.** Hydrodynamic forces are difficult to derive but appear "
     "clearly in motion logs, making data-driven identification attractive.",
     "**Multi-robot teams and swarms.** A formation of robots is a network. The driver-node analysis "
     "of Liu *et al.* [@liu] can then choose the smallest set of *leader* robots that must be actuated "
     "to steer the whole team, connecting this project directly to the network-controllability theme "
     "of the course."])
H2("Methodological Extensions")
BUL(["**Nonlinear models.** Extended DMD [@williams] and Koopman-based models lift the state into "
     "nonlinear observables (e.g., $\\sin\\theta$, $\\dot{\\theta}^2$), which would allow large-angle "
     "maneuvers such as swing-up.",
     "**Model predictive control.** Combining the DMDc model with MPC [@korda,@kaiser] would respect the "
     "force limit and track trajectories rather than only regulate to a point.",
     "**Online, adaptive identification.** Recursive DMD [@zhang] updates $A$ and $B$ with each new "
     "sample, so the controller could adapt to a changing payload, battery level or wear.",
     "**Partial measurements.** Time-delay (Hankel) embeddings combined with a Kalman-filter observer "
     "would remove the full-state assumption, for example when only the angle and cart position are "
     "measured.",
     "**Hardware validation and safe excitation.** Testing on a physical cart-pole, with excitation "
     "designed to be informative yet safe, is the decisive next experiment."])
H2("Applications Beyond Robotics")
P("Because DMDc requires only snapshots of states and inputs, the same tools apply wherever a networked "
  "system is driven by known inputs. In biological networks, the topic of this course, examples are "
  "gene regulatory networks steered toward a desired cell type, in the spirit of the cellular "
  "reprogramming algorithm of Ronquist *et al.* [@ronquist]; neural circuits under electrical "
  "stimulation; and disease spread under interventions such as vaccination. In engineering, the "
  "same pipeline applies to power-grid frequency control, building heating and cooling, and active "
  "flow control [@brunton]. In each case, the controllability Gramian and the driver-node count "
  "indicate *where* to actuate the network, while the LQR indicates *how*.")

H1("Conclusion")
P("We implemented an equation-free control pipeline for an inverted pendulum on a cart that follows "
  "the five objectives of the proposal. DMDc identified the state transition and control matrices from "
  "1,600 noisy snapshots, recovering the unstable eigenvalue within 2%; the identified model passed "
  "Kalman's rank condition and needs a single driver node, exactly like the true system; and the LQR "
  "designed from it stabilized the nonlinear robot in 100% of the trials, as fast as an LQR designed "
  "from the exact physics. SVD truncation and TLS de-biasing made the method tolerate four times more "
  "sensor noise and compress a 50-channel sensor array to a four-state model. These results suggest "
  "that data-driven identification can replace manual modeling for the stabilization of a wide range "
  "of robots and networked systems.")
C.append(("h_un", "Acknowledgment"))
P("This project was completed for MATH/BIOINF 540 at the University of Michigan in Fall 2026. The "
  "authors thank the course instructors for the course notes on dynamic mode decomposition and "
  "network controllability on which the notation of this report is based.")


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
        txt = ("Designing a controller for a robot usually begins with deriving and calibrating its "
               "equations of motion, which is slow and fragile for complex, soft or poorly known "
               "systems. This report studies an equation-free alternative: the state transition and "
               "control matrices are identified directly from sensor data with dynamic mode "
               "decomposition with control (DMDc), and a linear quadratic regulator (LQR) is designed "
               "from the learned model. On a nonlinear inverted pendulum on a cart, treated as a black "
               "box, DMDc identifies the dynamics from 1,600 noisy snapshots (16 s of data). Its DMD "
               "eigenvalues lie within 0.0018 of those of the true linearization, against 0.0103 for "
               "standard DMD, and the unstable eigenvalue is recovered as +4.95 s⁻¹ (true +5.04 s⁻¹). "
               "The learned model satisfies Kalman's rank condition and needs a single driver node. "
               "The LQR designed from data stabilizes all 40 random initial conditions, settling in "
               "1.60 s on average, against 1.57 s for an LQR designed from the exact physics. "
               "Truncating the singular value decomposition and adding a total-least-squares "
               "de-biasing step allows four times more sensor noise and compresses a 50-channel "
               "sensor array to a four-state model. We close with a roadmap for applying the method "
               "to other robots and to biological and engineered networks.")
        for r in [p.add_run(txt)]:
            set_run(r, 9, bold=True)
        p = para_fmt(self.doc.add_paragraph(), first=Inches(0.14), before=6)
        set_run(p.add_run("Index Terms"), 9, bold=True, italic=True)
        set_run(p.add_run("—dynamic mode decomposition with control, system identification, singular "
                          "value decomposition, controllability, linear quadratic regulator, inverted "
                          "pendulum, data-driven control."), 9, bold=True)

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

    def fig(self, fname, key, caption, width):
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
