# Equation-Free Robotic Control: DMDc + LQR on a Cart-Pole

Implementation of the project proposal in `docs/project_proposal.pdf`:

> Use SVD and Dynamic Mode Decomposition with Control (DMDc) on simulated non-linear
> trajectory data (inverted pendulum on a cart) to extract reduced-order state-space
> operators, analyze controllability, and synthesize a data-driven LQR that stabilizes
> the system around its unstable upright equilibrium.

The key idea: **the controller is designed without ever writing down the robot's
equations.** The robot is treated as a black box that produces sensor logs.

---

## 1. Quick start

```powershell
cd C:\Users\Sunita\DMDc_Robotic_Control
pip install -r requirements.txt        # numpy, scipy, matplotlib (already installed on this PC)

python run_pipeline.py --tls           # objectives 1-5, ~20 s  -> results/summary.md + fig1-fig5
python run_experiments.py              # robustness studies, ~1 min -> fig6-fig8 + experiments.csv
python -m unittest -v                  # 6 unit tests
python make_presentation.py              # rebuild the presentation (needs: pip install python-pptx)
```

Useful options for `run_pipeline.py`:

| flag | meaning | default |
|---|---|---|
| `--noise 0.01` | std of sensor noise added to recorded states | 0.005 |
| `--tls` | turn on total-least-squares SVD denoising | off |
| `--episodes 10` | number of data-collection bursts | 40 |
| `--steps 40` | samples per burst (dt = 0.01 s) | 40 |
| `--rank gd` | SVD truncation rule: integer, `gd` (optimal hard threshold) or energy e.g. `0.999` | keep all |
| `--trials 40` | random initial conditions in the closed-loop benchmark | 40 |

Try `python run_pipeline.py --noise 0.02` (without `--tls`) and then with `--tls`: the
first one gives a weak controller that fails, the second works.

---

## 2. Project layout

```
DMDc_Robotic_Control/
├── docs/project_proposal.pdf      your original slides
├── dmdc_control/                  the library (one file per proposal objective)
│   ├── cartpole.py                the "robot": non-linear simulator         (Obj. 1)
│   ├── data.py                    persistent-excitation data collection     (Obj. 1)
│   ├── dmdc.py                    SVD truncation, DMDc, TLS denoising       (Obj. 2, 3)
│   ├── analysis.py                controllability & eigen-spectrum metrics  (Obj. 4)
│   └── control.py                 LQR, baselines, closed-loop benchmark     (Obj. 5)
├── run_pipeline.py                runs objectives 1-5 end to end
├── run_experiments.py             data-efficiency / noise / sensor-SVD studies
├── make_presentation.py           builds DMDc_LQR_Presentation.pptx (10 slides + speaker notes)
├── DMDc_LQR_Presentation.pptx     the project presentation
├── tests/test_dmdc.py             unit tests
└── results/                       generated figures, summary.md, experiments.csv
```

---

## 3. How it works, step by step

### Objective 1: Simulate non-linear trajectories (`cartpole.py`, `data.py`)

**The system.** A cart of mass M = 1 kg on a track, carrying a pole (mass m = 0.3 kg at
length L = 0.5 m). State `x = [p, ṗ, θ, θ̇]`, where θ = 0 means **pole straight up**. The
input `u` is the horizontal force on the cart. The full non-linear Euler–Lagrange equations
are in `cartpole.py` and integrated with Runge–Kutta 4. The input is held constant over each
10 ms sample (zero-order hold), like a real digital controller.

**Why short bursts?** Upright is *unstable*: the pole's angle grows like e^{5t}, so
it doubles every ~0.14 s. One long recording would just show the pole lying on the
ground. So we record **40 bursts of 0.4 s each**. Each starts near upright with a random
small offset and is driven by a **persistently exciting** input (random sinusoids plus white
noise). "Persistent excitation" means the input is rich enough to push the system in every
direction, so the data actually contain the information needed to separate A from B. A burst
is cut short if the pole passes about 34°.

The bursts are stacked into the three DMDc snapshot matrices. The notation follows the
MATH/BIOINF 540 course notes and Proctor, Brunton & Kutz (2016):

```
X  = [x_1  x_2 ... x_{m-1}]     state snapshots x_k              (n × m-1) = (4 × 1,600)
X' = [x_2  x_3 ... x_m]         time-shifted snapshots x_{k+1}   (n × m-1) = (4 × 1,600)
Υ  = [u_1  u_2 ... u_{m-1}]     control snapshots u_k            (l × m-1) = (1 × 1,600)
```

Here n = 4 states and l = 1 control. Each column is one snapshot pair (x_k, u_k) → x_{k+1},
so columns from different bursts can simply be placed side by side. In the code, Υ is
`Upsilon` and X' is `Xp`.

Gaussian **measurement noise** (`--noise`) is added to what is "recorded", not to the
physics, the same way a real sensor works.

### Objective 2: SVD truncation (`dmdc.py`)

We look for the state transition matrix A and control matrix B with
`x_{k+1} = A x_k + B u_k`, i.e. `X' ≈ AX + BΥ = GΩ` with `G = [A B]` and `Ω = [X; Υ]`.
The least-squares answer `G = X'Ω†` needs a pseudoinverse, which we compute with the
**Singular Value Decomposition of the input space** `Ω ≈ Ũ Σ̃ Ṽ*` (∗ is the conjugate
transpose, which is just the transpose ᵀ for our real data). Small singular values are mostly
noise. Inverting them (1/σ) blows that noise up, so we **truncate**: keep only the first *p*.
Rank rules you can choose from:

* a fixed integer,
* an energy fraction (keep e.g. 99.9% of Σσ²), as on a scree plot,
* the **optimal hard threshold** (`gd`, Gavish & Donoho 2014), which picks *p* automatically
  from the noise floor.

A second SVD, of the output space `X' ≈ Û Σ̂ V̂*` (truncated to rank *r*), gives the basis Û
for a **reduced-order model** `Ã = Û*ĀÛ, B̃ = Û*B̄`. With 4 directly measured states r = 4,
so this doesn't shrink anything. SVD becomes essential when the robot logs **many redundant
channels**, as shown in Experiment C, where 50 noisy sensor channels are reduced to the true
4 dimensions.

**TLS de-noising (`--tls`, our addition to standard DMDc).** Ordinary least squares assumes
only X' is noisy, but X is noisy too. That systematically *shrinks* the identified
eigenvalues: the falling pole looks less unstable than it is, so the LQR gain comes out too
weak. Total least squares fixes this. It stacks `[X; Υ; X']`, which has rank exactly
n + l = 5 when the data are noise-free, keeps its top 5 SVD components, and only then runs
DMDc. This is the single biggest factor in noise tolerance (see Experiment B).

### Objective 3: DMDc model identification (`dmdc.py`)

Following the course's DMDc algorithm (Proctor, Brunton & Kutz 2016, §3.4), split
`Ũ = [Ũ₁; Ũ₂]` into its state rows Ũ₁ and control rows Ũ₂:

```
1. Ω ≈ Ũ Σ̃ Ṽ*                         SVD of the input space, rank p
2. Ā = X' Ṽ Σ̃⁻¹ Ũ₁*                    approximation of A
   B̄ = X' Ṽ Σ̃⁻¹ Ũ₂*                    approximation of B
3. X' ≈ Û Σ̂ V̂*                         SVD of the output space, rank r
   Ã = Û* Ā Û,   B̃ = Û* B̄              reduced-order model
4. Ã W = W Λ                           DMD eigenvalues λ (diagonal of Λ)
5. Φ = X' Ṽ Σ̃⁻¹ Ũ₁* Û W                DMD modes
```

The code in `dmdc()` follows these steps with the same names (`U_tilde1`, `A_bar`,
`U_hat`, `A_tilde`, `Lambda`, `Phi`, …).

Step 2 is what **standard DMD cannot do**. Standard DMD fits `X' ≈ AX` (A ≈ X'X†) and
ignores the controls, so the effect of the input gets wrongly folded into A.
`fig3_eigenvalues.png` shows this: the blue triangles (plain DMD) are visibly off, including
fake oscillatory eigenvalues, while DMDc (red ×) lands on the true values (black ○).

The identified model is discrete-time (one Δt = 10 ms step). The proposal asks for a
**continuous** LQR, so `DMDcModel.continuous()` converts it exactly. Following Kutz et al.
(2016, eq. 1.7), `Ā = exp(𝒜Δt)`, and the control matrix is included through the
zero-order-hold block matrix: `exp([[𝒜, ℬ], [0, 0]]·Δt) = [[Ā, B̄], [0, I]]`, so a matrix
logarithm gives the continuous-time 𝒜 and ℬ.

### Objective 4: Controllability and spectrum analysis (`analysis.py`)

* **Eigenvalues.** DMD eigenvalues with |λ| > 1, or equivalently continuous-time eigenvalues
  `ω = ln(λ)/Δt` with Re(ω) > 0, are unstable. The model finds the pole's unstable eigenvalue
  at ω ≈ +4.95 (true value +5.04) and the stable mirror mode at ω ≈ −5.08 (true value −5.06).
* **Kalman's rank condition.** The controllability matrix `C = [B, AB, A²B, …, Aⁿ⁻¹B]` must
  satisfy rank(C) = n. Here rank(C) = 4, so one force on the cart can steer all four states.
* **"How controllable"** goes beyond yes/no. We report the condition number of C and the
  **controllability Gramian** over K = 100 steps (1 s), `W_c = Σ_{k=0}^{K−1} AᵏBBᵀ(Aᵏ)ᵀ`, as in
  PS4. Its trace tr(W_c) measures average controllability, and its smallest eigenvalue
  measures how much energy the hardest direction needs.
* **Network view** (Liu, Slotine & Barabási 2011). The minimum number of driver nodes N_D is
  the largest geometric multiplicity of A's eigenvalues. Here N_D = 1, so a single motor is
  enough.

The DMDc model matches the true linearisation on all of these (table in `results/summary.md`).

### Objective 5: LQR synthesis and closed-loop validation (`control.py`)

LQR is not covered in the course notes, so this section uses the standard notation of
Brunton & Kutz (2019). LQR chooses `u = −Kx` to minimise `J = ∫ (xᵀQx + uᵀRu) dt` for the
continuous-time model (𝒜, ℬ). It does this by solving the Riccati equation
`𝒜ᵀP + P𝒜 − PℬR⁻¹ℬᵀP + Q = 0` and setting `K = R⁻¹ℬᵀP`. We use
`Q = diag(10, 1, 100, 1)`, so the pole angle matters most, and `R = 0.1`.

All controllers are then tested on the **true non-linear simulator** with sensor noise and a
±30 N force limit, from 40 random starting points (up to 17° tilt and 0.5 m off-centre).
"Settled" means |θ| < 1.1° and |p| < 5 cm for the rest of the run.

| controller | where (A, B) comes from |
|---|---|
| **DMDc-LQR** | identified from data only (the proposal) |
| Oracle-LQR | exact Jacobian of the true equations (best-case benchmark) |
| Miscalibrated-LQR ×0.7 / ×1.5 | equations with masses and length 30% low / 50% high |
| PD (angle only) | no model; a hand-tuned PD on the pole angle |

---

## 4. Results (from the runs on your PC)

**Main pipeline** (`python run_pipeline.py --tls`, noise 0.005):

| controller | success | mean settling time |
|---|---|---|
| **DMDc-LQR (data-driven)** | **100%** | **1.60 s** |
| Oracle-LQR (exact physics) | 100% | 1.57 s |
| Miscalibrated-LQR ×0.7 | 100% | 1.31 s (but 55% more control effort, with overshoot) |
| Miscalibrated-LQR ×1.5 | 100% | 2.14 s |
| PD (angle only) | 0% | — (keeps the pole up, but the cart drifts away) |

The data-driven gain `K = [−9.4, −11.7, −74.5, −14.8]` is almost identical to the
physics-based gain `[−10.0, −11.8, −75.0, −14.9]`, even though it was learned from
1,600 noisy samples (16 s of data) with no equations.

**Experiment A: data efficiency** (`fig6`). With noise 0.005, about **200 snapshots (2 s
of data)** were already enough for 100% closed-loop success. TLS-DMDc's eigenvalue error
keeps falling as more data arrive (0.007 → 0.0018). Plain DMDc levels off at ≈0.04 because
of noise bias. One single 0.4 s burst is not enough for either method.

**Experiment B: noise tolerance** (`fig7`). Closed-loop success rate:

| noise std | 0 | 0.002 | 0.005 | 0.01 | 0.02 | 0.05 |
|---|---|---|---|---|---|---|
| plain DMDc | 100% | 100% | 100% | 8% | 0% | 0% |
| TLS-DMDc | 100% | 100% | 100% | 100% | 100% | 19% |

So plain DMDc breaks down around noise 0.01, while SVD/TLS denoising holds up to at least
0.02, about 4× more noise.

**Experiment C: SVD on high-dimensional sensors** (`fig8`). The 4-D state is observed
through 50 noisy, mixed sensor channels. The singular value plot shows **5 dominant values
(4 states + 1 input) followed by a flat noise floor**. The optimal hard threshold finds p = 5 automatically,
and the model shrinks from 50×50 to 4×4. Truncation alone still leaves some noise bias in one
eigenvalue. Truncation plus TLS recovers all 4 true eigenvalues (error 0.003). Without
truncation you get 50 meaningless eigenvalues clustered near zero.

---

## 5. Honest limitations and ideas for extending the project

* **Slow cart modes are poorly identified.** The true model has eigenvalues at ω = 0 (cart
  position) and ω ≈ −0.08 (friction). DMDc estimates about +0.18 and −0.19. With 0.4 s
  bursts, a mode whose time constant is many seconds barely shows up in the data. It doesn't
  hurt the LQR, because the controller dominates those modes, but **longer bursts or
  closed-loop data collection** would fix it.
* **Model-based LQR is quite robust here.** The ±30–50% miscalibrated physics models still
  stabilised the system. The advantage of DMDc in this simple case is *no modelling effort
  with the same performance*. For a stronger "physics fails" story, try larger
  miscalibration, unmodelled friction or motor dynamics in `cartpole.py`, or a soft or
  flexible robot.
* **Full-state measurement is assumed.** A next step is LQR in the reduced coordinates
  `x̃ = Û*y` of Experiment C (controller acting directly on 50 sensors), or adding a Kalman
  filter (LQG).
* **Linear model, small angles.** The LQR is tuned for near-upright operation. Starting
  beyond about 25° needs a swing-up controller or a lifted, Koopman-style model (e.g. extra
  observables such as sin θ, θ̇²).

## 6. References

1. Proctor, Brunton & Kutz, "Dynamic mode decomposition with control," *SIAM J. Appl. Dyn. Syst.* 15(1), 2016.
2. Kutz, Brunton, Brunton & Proctor, *Dynamic Mode Decomposition*, SIAM, 2016.
3. Liu, Slotine & Barabási, "Controllability of complex networks," *Nature* 473, 2011.
4. Brunton & Kutz, *Data-Driven Science and Engineering*, Cambridge UP, 2019.
5. Moler, *Numerical Computing with MATLAB*, SIAM, 2004.
6. Gavish & Donoho, "The optimal hard threshold for singular values is 4/√3," *IEEE Trans. Inf. Theory*, 2014.
7. Hemati, Rowley, Deem & Cattafesta, "De-biasing the dynamic mode decomposition," *Theor. Comput. Fluid Dyn.*, 2017.
