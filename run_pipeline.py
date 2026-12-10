"""
End-to-end pipeline for the project (objectives 1-5 of the proposal).

    python run_pipeline.py                     # defaults
    python run_pipeline.py --noise 0.01 --tls  # noisy sensors + TLS denoising
    python run_pipeline.py --help

Writes figures and results/summary.md to the results/ folder.
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.linalg import expm

from dmdc_control import (CartPoleParams, STATE_NAMES, benchmark, controllability_report,
                          default_weights, dmd, dmdc, eig_match_error, generate_snapshots,
                          linearize, lqr_continuous, one_step_error, pd_angle_controller,
                          simulate_closed_loop, state_feedback)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--episodes", type=int, default=40, help="number of short data-collection bursts")
    ap.add_argument("--steps", type=int, default=40, help="samples per burst")
    ap.add_argument("--dt", type=float, default=0.01, help="sample period [s]")
    ap.add_argument("--noise", type=float, default=0.005, help="measurement noise std")
    ap.add_argument("--tls", action="store_true", help="use total-least-squares SVD denoising")
    ap.add_argument("--rank", default=None,
                    help="SVD truncation for Omega: int, 'gd' (optimal hard threshold) or energy e.g. 0.9999")
    ap.add_argument("--trials", type=int, default=40, help="Monte-Carlo closed-loop trials")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rank = args.rank
    if rank is not None and rank != "gd":
        rank = float(rank) if "." in rank else int(rank)

    os.makedirs(OUT, exist_ok=True)
    prm, dt = CartPoleParams(), args.dt
    lines = ["# DMDc + LQR pipeline results", "",
             f"Settings: episodes={args.episodes}, steps/episode={args.steps}, dt={dt}, "
             f"noise_std={args.noise}, TLS={args.tls}, rank rule={args.rank}, seed={args.seed}", ""]

    # ------------------------------------------------------------------ 1. data
    print("[1/5] Simulating non-linear cart-pole bursts with persistent excitation...")
    data = generate_snapshots(prm, n_episodes=args.episodes, steps_per_episode=args.steps,
                              dt=dt, noise_std=args.noise, seed=args.seed)
    print(f"      snapshot matrices: X {data.X.shape}, X' {data.Xp.shape}, Upsilon {data.Upsilon.shape}")
    plot_training_data(data)

    # ------------------------------------------------------ 2+3. SVD + DMDc
    print("[2/5] SVD truncation + [3/5] DMDc identification...")
    model = dmdc(data.X, data.Xp, data.Upsilon, dt, rank_omega=rank, tls=args.tls)
    Ac_true, Bc_true = linearize(prm)
    Ad_true = expm(Ac_true * dt)
    Ac_id, Bc_id = model.continuous()
    A_dmd = dmd(data.X, data.Xp)                # plain DMD, ignores u

    val = generate_snapshots(prm, n_episodes=10, steps_per_episode=args.steps, dt=dt,
                             noise_std=0.0, seed=args.seed + 999)
    err_1step = one_step_error(model.A_bar, model.B_bar, val.X, val.Xp, val.Upsilon)
    eig_err = eig_match_error(model.lam, np.linalg.eigvals(Ad_true))
    eig_err_dmd = eig_match_error(np.linalg.eigvals(A_dmd), np.linalg.eigvals(Ad_true))
    print(f"      rank p={model.p}, r={model.r}; eigenvalue error DMDc={eig_err:.4f}, "
          f"plain DMD={eig_err_dmd:.4f}; one-step error={err_1step:.2e}")
    plot_singular_values(model)
    plot_eigenvalues(model, Ad_true, A_dmd, dt)
    plot_prediction(model, val)

    np.set_printoptions(precision=3, suppress=True)
    lines += ["## Identification", "",
              f"* SVD rank kept: p = {model.p} (of {data.X.shape[0] + 1}), r = {model.r}",
              f"* Singular values of Omega: {np.array2string(model.sigma_omega, precision=3)}",
              f"* Eigenvalue error vs true linearisation: DMDc = {eig_err:.4f}, "
              f"plain DMD (ignores u) = {eig_err_dmd:.4f}",
              f"* One-step relative prediction error on clean validation data: {err_1step:.2e}", "",
              "Identified continuous-time model (from matrix log):", "", "```",
              f"A_id =\n{Ac_id}", f"B_id = {Bc_id.ravel()}", "",
              f"A_true (Jacobian, for comparison) =\n{Ac_true}", f"B_true = {Bc_true.ravel()}", "```", ""]

    # ------------------------------------------------ 4. controllability
    print("[4/5] Controllability & spectrum analysis...")
    rep = controllability_report(model.A_bar, model.B_bar, dt)
    rep_true = controllability_report(Ad_true, expm_B(Ac_true, Bc_true, dt), dt)
    lines += ["## Controllability & spectrum", "",
              "| metric | DMDc model | true linearisation |", "|---|---|---|"]
    for key, label in [("rank", "rank of controllability matrix"),
                       ("ctrb_condition_number", "condition number of ctrb matrix"),
                       ("gramian_min_eig", "min eigenvalue of 1 s Gramian"),
                       ("gramian_trace", "trace of 1 s Gramian"),
                       ("min_driver_nodes", "min driver nodes (network view)"),
                       ("spectral_radius", "spectral radius |lambda|max"),
                       ("n_unstable", "unstable modes (|lambda| > 1.001)"),
                       ("n_marginal", "marginal modes (|lambda| ~ 1)")]:
        a, b = rep[key], rep_true[key]
        fmt = (lambda v: f"{v:.4g}") if isinstance(a, float) else str
        lines.append(f"| {label} | {fmt(a)} | {fmt(b)} |")
    lines += ["", "Continuous-time eigenvalues (DMDc): "
              + ", ".join(f"{s.real:+.3f}{s.imag:+.3f}j" for s in sorted(rep["eig_continuous"], key=lambda z: z.real)),
              "", "Continuous-time eigenvalues (true): "
              + ", ".join(f"{s.real:+.3f}{s.imag:+.3f}j" for s in sorted(rep_true["eig_continuous"], key=lambda z: z.real)), ""]
    print(f"      controllable: rank {rep['rank']}/{rep['n']}, unstable modes: {rep['n_unstable']}")

    # ------------------------------------------------ 5. LQR + validation
    print(f"[5/5] LQR synthesis and closed-loop benchmark ({args.trials} random initial conditions)...")
    Q, R = default_weights()
    K_id, _ = lqr_continuous(Ac_id, Bc_id, Q, R)
    K_true, _ = lqr_continuous(Ac_true, Bc_true, Q, R)
    controllers = [state_feedback("DMDc-LQR (data-driven)", K_id),
                   state_feedback("Oracle-LQR (exact physics)", K_true)]
    for f in (0.7, 1.5):
        Am, Bm = linearize(prm.scaled(f))
        controllers.append(state_feedback(f"Miscalibrated-LQR (params x{f})", lqr_continuous(Am, Bm, Q, R)[0]))
    controllers.append(pd_angle_controller())

    bench = benchmark(controllers, n_trials=args.trials, meas_noise=args.noise, dt=dt)
    lines += ["## LQR gains", "", "```"] + [f"{c.name:35s} K = {np.array2string(c.K.ravel(), precision=2)}"
                                           for c in controllers if c.K is not None] + ["```", "",
              "## Closed-loop benchmark on the TRUE non-linear robot", "",
              f"{args.trials} random initial conditions (|theta0| <= 0.3 rad ~ 17 deg, |p0| <= 0.5 m), "
              f"sensor noise {args.noise}, force limit 30 N. Settled = |theta| < 0.02 rad and |p| < 5 cm.", "",
              "| controller | success rate | mean settling time [s] | median [s] | mean effort int(u^2)dt |",
              "|---|---|---|---|---|"]
    for name, b in bench.items():
        lines.append(f"| {name} | {b['success_rate']*100:.0f}% | {b['settling_mean']:.2f} | "
                     f"{b['settling_median']:.2f} | {b['effort_mean']:.1f} |")
        print(f"      {name:35s} success {b['success_rate']*100:5.1f}%   settle {b['settling_mean']:.2f} s")
    plot_closed_loop(controllers, prm, dt, args.noise)

    lines += ["", "## Figures", ""] + [f"* `{f}`" for f in sorted(os.listdir(OUT)) if f.endswith(".png")]
    with open(os.path.join(OUT, "summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"\nDone. Figures + summary.md written to {OUT}")


def expm_B(Ac, Bc, dt):
    n, q = Bc.shape
    M = expm(np.block([[Ac, Bc], [np.zeros((q, n + q))]]) * dt)
    return M[:n, n:]


# ----------------------------------------------------------------- plotting
def plot_training_data(data, n_show=6):
    fig, axs = plt.subplots(5, 1, figsize=(9, 10), sharex=True)
    for traj, u in data.episodes[:n_show]:
        t = np.arange(traj.shape[1]) * data.dt
        for i in range(4):
            axs[i].plot(t, traj[i], lw=1)
        axs[4].plot(t[:-1], u[0], lw=1)
    for i, name in enumerate(STATE_NAMES + ["input force u [N]"]):
        axs[i].set_ylabel(name, fontsize=8)
    axs[-1].set_xlabel("time within burst [s]")
    fig.suptitle(f"Objective 1: training bursts (showing {n_show} of {len(data.episodes)})")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig1_training_data.png"), dpi=130)
    plt.close(fig)


def plot_singular_values(model):
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    ax[0].semilogy(range(1, len(model.sigma_omega) + 1), model.sigma_omega, "o-")
    ax[0].axvline(model.p + 0.5, color="r", ls="--", label=f"kept p = {model.p}")
    ax[0].set(title=r"Singular values of $\Omega = [X;\ \Upsilon]$", xlabel="index", ylabel="sigma")
    ax[0].legend()
    s = model.sigma_omega
    ax[1].plot(range(1, len(s) + 1), np.cumsum(s**2) / np.sum(s**2), "o-")
    ax[1].set(title="Cumulative energy", xlabel="rank", ylabel="fraction of sum sigma^2", ylim=(0, 1.02))
    fig.suptitle("Objective 2: SVD truncation (see run_experiments.py for the high-dim sensor case)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig2_singular_values.png"), dpi=130)
    plt.close(fig)


def plot_eigenvalues(model, Ad_true, A_dmd, dt):
    fig, ax = plt.subplots(1, 2, figsize=(11, 5))
    th = np.linspace(0, 2 * np.pi, 400)
    ax[0].plot(np.cos(th), np.sin(th), "k-", lw=0.7, label="unit circle (stability boundary)")
    for lam, mk, lab in [(np.linalg.eigvals(Ad_true), "ko", "true linearisation"),
                         (model.lam, "rx", "DMDc"),
                         (np.linalg.eigvals(A_dmd), "b^", "plain DMD (no control)")]:
        ax[0].plot(lam.real, lam.imag, mk, ms=9, mfc="none" if mk == "ko" else None, label=lab)
        omega = np.log(lam.astype(complex)) / dt          # omega = ln(lambda)/dt (Kutz et al. 2016)
        ax[1].plot(omega.real, omega.imag, mk, ms=9, mfc="none" if mk == "ko" else None, label=lab)
    ax[0].set(xlim=(0.9, 1.1), ylim=(-0.1, 0.1), title=r"DMD eigenvalues $\lambda$ (zoomed near 1)",
              xlabel=r"Re($\lambda$)", ylabel=r"Im($\lambda$)")
    ax[0].legend(fontsize=8)
    ax[1].axvline(0, color="k", lw=0.7)
    ax[1].set(title=r"Continuous-time eigenvalues $\omega = \ln(\lambda)/\Delta t$",
              xlabel=r"Re($\omega$)  (>0 = unstable)", ylabel=r"Im($\omega$)")
    ax[1].legend(fontsize=8)
    fig.suptitle("Objective 4: spectrum analysis")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig3_eigenvalues.png"), dpi=130)
    plt.close(fig)


def plot_prediction(model, val):
    traj, u = val.episodes[0]
    pred = model.predict(traj[:, 0], u)
    t = np.arange(traj.shape[1]) * val.dt
    fig, axs = plt.subplots(2, 2, figsize=(10, 6), sharex=True)
    for i, ax in enumerate(axs.ravel()):
        ax.plot(t, traj[i], "k", label="true non-linear")
        ax.plot(t, pred[i], "r--", label="DMDc model rollout")
        ax.set_ylabel(STATE_NAMES[i], fontsize=8)
    axs[0, 0].legend(fontsize=8)
    for ax in axs[1]:
        ax.set_xlabel("time [s]")
    fig.suptitle("Objective 3: open-loop prediction on an unseen validation burst")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig4_prediction.png"), dpi=130)
    plt.close(fig)


def plot_closed_loop(controllers, prm, dt, noise):
    x0 = np.array([0.3, 0.0, 0.25, 0.0])
    fig, axs = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
    for c in controllers:
        r = simulate_closed_loop(c, x0, prm, dt=dt, meas_noise=noise)
        lab = f"{c.name} (settle {r.settling_time:.2f}s)" if r.success else f"{c.name} (did not settle)"
        sty = dict(ls="--", color="k", lw=1.5) if c.name.startswith("Oracle") else {}
        axs[0].plot(r.t, np.degrees(r.x[2]), label=lab, **sty)
        axs[1].plot(r.t, r.x[0], **sty)
        axs[2].plot(r.t[:-1], r.u, lw=0.8, **{k: v for k, v in sty.items() if k != "lw"})
    axs[0].set_ylabel("pole angle [deg]")
    axs[1].set_ylabel("cart position [m]")
    axs[2].set_ylabel("force [N]")
    axs[2].set_xlabel("time [s]")
    axs[0].legend(fontsize=8)
    for ax in axs:
        ax.grid(alpha=0.3)
    axs[0].set_ylim(-40, 40)
    axs[1].set_ylim(-3, 3)
    fig.suptitle(f"Objective 5: closed-loop stabilisation from theta0 = 14 deg, p0 = 0.3 m (noise {noise})")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig5_closed_loop.png"), dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
