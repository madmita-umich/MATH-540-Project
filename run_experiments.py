"""
Studies the three things the proposal says are "unverified" about DMDc:

  A. DATA EFFICIENCY  - how many snapshots are needed for a stabilising LQR?
  B. NOISE TOLERANCE  - how does sensor noise affect identification and control,
                        and does SVD/TLS denoising help?
  C. SVD TRUNCATION   - with a redundant high-dimensional sensor array (like
                        real robot logs), does SVD find the true low rank and
                        filter noise?

    python run_experiments.py            # ~1-2 minutes
    python run_experiments.py --quick    # fewer seeds/trials

Writes fig6-fig8 and experiments.csv to results/.
"""
import argparse
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.linalg import expm

from dmdc_control import (CartPoleParams, benchmark, default_weights, dmdc, eig_match_error,
                          generate_snapshots, linearize, lqr_continuous, state_feedback)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")
PRM, DT = CartPoleParams(), 0.01
AC_TRUE, BC_TRUE = linearize(PRM)
LAM_TRUE = np.linalg.eigvals(expm(AC_TRUE * DT))
Q, R = default_weights()


def evaluate(data, tls, trials, noise):
    """Identify -> LQR -> closed-loop test. Returns (eig error, success, settle)."""
    m = dmdc(data.X, data.Xp, data.Upsilon, DT, tls=tls)
    err = eig_match_error(m.lam, LAM_TRUE)
    try:
        A, B = m.continuous()
        K, _ = lqr_continuous(A, B, Q, R)
        b = benchmark([state_feedback("c", K)], n_trials=trials, meas_noise=noise, dt=DT)["c"]
        return err, b["success_rate"], b["settling_mean"]
    except Exception:          # e.g. Riccati equation has no stabilising solution
        return err, 0.0, np.nan


def exp_data_efficiency(seeds, trials, rows):
    print("A. data efficiency")
    sizes = [1, 2, 3, 5, 10, 20, 40]
    noise = 0.005
    res = {False: [], True: []}
    for tls in (False, True):
        for n_ep in sizes:
            vals = []
            for s in range(seeds):
                d = generate_snapshots(PRM, n_episodes=n_ep, steps_per_episode=40, noise_std=noise, seed=s)
                e, sr, ts = evaluate(d, tls, trials, noise)
                vals.append((d.X.shape[1], e, sr, ts))
                rows.append(["data_efficiency", "TLS-DMDc" if tls else "DMDc", n_ep, d.X.shape[1], noise, s, e, sr, ts])
            v = np.array(vals, dtype=float)
            res[tls].append((np.mean(v[:, 0]), np.mean(v[:, 1]), np.mean(v[:, 2]), np.nanmean(v[:, 3]) if np.any(~np.isnan(v[:, 3])) else np.nan))
            print(f"   {'TLS ' if tls else 'plain'} episodes={n_ep:3d} snapshots~{res[tls][-1][0]:6.0f} "
                  f"eig_err={res[tls][-1][1]:.4f} success={res[tls][-1][2]*100:5.1f}%")
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for tls, mk in ((False, "o-"), (True, "s-")):
        r = np.array(res[tls])
        lab = "TLS-DMDc" if tls else "DMDc"
        ax[0].loglog(r[:, 0], r[:, 1], mk, label=lab)
        ax[1].semilogx(r[:, 0], 100 * r[:, 2], mk, label=lab)
    ax[0].set(xlabel="number of snapshots m", ylabel="max eigenvalue error", title="Identification accuracy")
    ax[1].set(xlabel="number of snapshots m", ylabel="closed-loop success [%]", title="LQR stabilisation", ylim=(-5, 105))
    for a in ax:
        a.grid(alpha=0.3, which="both")
        a.legend()
    fig.suptitle(f"Experiment A: data efficiency (sensor noise {noise})")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig6_data_efficiency.png"), dpi=130)
    plt.close(fig)


def exp_noise(seeds, trials, rows):
    print("B. noise tolerance")
    levels = [0.0, 0.002, 0.005, 0.01, 0.02, 0.05]
    res = {False: [], True: []}
    for tls in (False, True):
        for nz in levels:
            vals = []
            for s in range(seeds):
                d = generate_snapshots(PRM, n_episodes=40, steps_per_episode=40, noise_std=nz, seed=s)
                e, sr, ts = evaluate(d, tls, trials, nz)
                vals.append((e, sr, ts))
                rows.append(["noise", "TLS-DMDc" if tls else "DMDc", 40, d.X.shape[1], nz, s, e, sr, ts])
            v = np.array(vals, dtype=float)
            res[tls].append((np.mean(v[:, 0]), np.mean(v[:, 1]),
                             np.nanmean(v[:, 2]) if np.any(~np.isnan(v[:, 2])) else np.nan))
            print(f"   {'TLS ' if tls else 'plain'} noise={nz:.3f} eig_err={res[tls][-1][0]:.4f} "
                  f"success={res[tls][-1][1]*100:5.1f}% settle={res[tls][-1][2]:.2f}s")
    fig, ax = plt.subplots(1, 3, figsize=(14, 4))
    x = np.array(levels)
    for tls, mk in ((False, "o-"), (True, "s-")):
        r = np.array(res[tls])
        lab = "TLS-DMDc" if tls else "DMDc"
        ax[0].plot(x, r[:, 0], mk, label=lab)
        ax[1].plot(x, 100 * r[:, 1], mk, label=lab)
        ax[2].plot(x, r[:, 2], mk, label=lab)
    ax[0].set(xlabel="measurement noise std", ylabel="max eigenvalue error", title="Identification accuracy")
    ax[1].set(xlabel="measurement noise std", ylabel="success [%]", title="Closed-loop success", ylim=(-5, 105))
    ax[2].set(xlabel="measurement noise std", ylabel="mean settling time [s]", title="Settling time (successful runs)")
    for a in ax:
        a.grid(alpha=0.3)
        a.legend()
    fig.suptitle("Experiment B: noise tolerance (40 bursts x 40 samples)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig7_noise_tolerance.png"), dpi=130)
    plt.close(fig)


def exp_sensor_svd(rows, n_sensors=50, noise=0.05):
    """Lift the 4-D state into a 50-channel noisy sensor array y = C x + noise."""
    print("C. SVD truncation on a high-dimensional sensor array")
    clean = generate_snapshots(PRM, n_episodes=40, steps_per_episode=40, noise_std=0.0, seed=0)
    rng = np.random.default_rng(7)
    C = rng.standard_normal((n_sensors, 4))
    C /= np.linalg.norm(C, axis=1, keepdims=True)
    Xs, Xps, Us = [], [], []
    for traj, u in clean.episodes:
        Y = C @ traj + noise * rng.standard_normal((n_sensors, traj.shape[1]))
        Xs.append(Y[:, :-1]); Xps.append(Y[:, 1:]); Us.append(u)
    X, Xp, Upsilon = np.hstack(Xs), np.hstack(Xps), np.hstack(Us)

    full = dmdc(X, Xp, Upsilon, DT)                                   # no truncation
    auto = dmdc(X, Xp, Upsilon, DT, rank_omega="gd", rank_xp=4)  # optimal hard threshold + r = 4
    # TLS on the reduced coordinates (project first, then denoise)
    U_hat = auto.U_hat
    tls = dmdc(U_hat.T @ X, U_hat.T @ Xp, Upsilon, DT, tls=True)
    for name, m, lam in [("no truncation", full, full.lam),
                         (f"SVD truncated (p={auto.p}, r={auto.r})", auto, auto.lam),
                         ("SVD truncated + TLS", tls, tls.lam)]:
        # compare the 4 eigenvalues closest to the true ones
        sel = lam[np.argsort(np.min(np.abs(lam[:, None] - LAM_TRUE[None, :]), axis=1))[:4]]
        e = eig_match_error(sel, LAM_TRUE)
        print(f"   {name:32s} model size {m.A_tilde.shape[0]:3d}  eig_err(best 4)={e:.4f}")
        rows.append(["sensor_svd", name, 40, X.shape[1], noise, 0, e, np.nan, np.nan])

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    s = full.sigma_omega
    ax[0].semilogy(range(1, len(s) + 1), s, "o-", ms=4)
    ax[0].axvline(auto.p + 0.5, color="r", ls="--", label=f"optimal hard threshold: keep p = {auto.p}")
    ax[0].set(xlabel="index", ylabel="singular value",
              title=rf"$\Omega = [Y;\ \Upsilon]$ from {n_sensors} noisy sensors")
    ax[0].legend()
    th = np.linspace(0, 2 * np.pi, 400)
    ax[1].plot(np.cos(th), np.sin(th), "k-", lw=0.6)
    ax[1].plot(full.lam.real, full.lam.imag, ".", color="gray", label=f"no truncation ({len(full.lam)} eigs)")
    ax[1].plot(auto.lam.real, auto.lam.imag, "rx", ms=10, label="SVD truncated (4 eigs)")
    ax[1].plot(tls.lam.real, tls.lam.imag, "g+", ms=12, label="truncated + TLS")
    ax[1].plot(LAM_TRUE.real, LAM_TRUE.imag, "ko", mfc="none", ms=11, label="true")
    ax[1].set(xlabel="Re", ylabel="Im", title="Discrete eigenvalues", aspect="equal")
    ax[1].legend(fontsize=8, loc="lower left")
    fig.suptitle("Experiment C: SVD recovers the 4-D dynamics hidden in 50 sensor channels")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig8_sensor_svd.png"), dpi=130)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    seeds, trials = (2, 6) if a.quick else (3, 12)
    os.makedirs(OUT, exist_ok=True)
    rows = []
    exp_data_efficiency(seeds, trials, rows)
    exp_noise(seeds, trials, rows)
    exp_sensor_svd(rows)
    with open(os.path.join(OUT, "experiments.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["experiment", "method", "episodes", "snapshots", "noise_std", "seed",
                    "eig_error", "success_rate", "settling_time_mean"])
        w.writerows(rows)
    print(f"Done. Results in {OUT}")


if __name__ == "__main__":
    main()
