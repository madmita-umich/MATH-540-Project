"""
Draws the cart-pole as a NETWORK (results/fig9_state_network.png).

Nodes are the four states p, dp/dt, theta, dtheta/dt plus the input u.
An arrow j -> i means state j drives the rate of change of state i, i.e. the
entry calA[i, j] of the continuous-time state matrix (or calB[i] for u).
Left: true linearisation; right: the model learned by DMDc from data.

    python make_network_figure.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch

from dmdc_control import CartPoleParams, dmdc, generate_snapshots, linearize

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results", "fig9_state_network.png")
THRESH = 0.15          # hide couplings weaker than this

NAMES = [r"$p$", r"$\dot p$", r"$\theta$", r"$\dot\theta$", r"$u$"]
POS = np.array([[0.0, 1.0], [1.3, 1.0], [0.0, -0.3], [1.3, -0.3], [2.5, 0.35]])
POS_CLR, NEG_CLR = "#1F9E89", "#C84B4B"


def learned_model():
    prm, dt = CartPoleParams(), 0.01
    d = generate_snapshots(prm, n_episodes=40, steps_per_episode=40, dt=dt, noise_std=0.005, seed=0)
    return dmdc(d.X, d.Xp, d.Upsilon, dt, tls=True).continuous()


def draw(ax, A, B, title):
    W = np.hstack([A, B.reshape(-1, 1)])          # W[i, j]: node j -> node i
    for i in range(4):
        for j in range(5):
            w = W[i, j]
            if i == j or abs(w) < THRESH:
                continue
            both = j < 4 and abs(W[j, i]) >= THRESH and i != j
            arr = FancyArrowPatch(POS[j], POS[i], arrowstyle="-|>", mutation_scale=14,
                                  lw=0.8 + 1.4 * np.log10(1 + abs(w)),
                                  color=POS_CLR if w > 0 else NEG_CLR,
                                  connectionstyle=f"arc3,rad={0.25 if both else 0.0}",
                                  shrinkA=17, shrinkB=17, zorder=1)
            ax.add_patch(arr)
            mid = (POS[i] + POS[j]) / 2
            if both:
                d = POS[i] - POS[j]
                mid = mid + 0.13 * np.array([d[1], -d[0]]) / np.linalg.norm(d) * 1.6
            ax.text(*mid, f"{w:+.2f}", fontsize=8, ha="center", va="center", zorder=3,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9))
    for k, (x, y) in enumerate(POS):
        ax.add_patch(Circle((x, y), 0.2, fc="#F28C28" if k == 4 else "#14213D", ec="none", zorder=2))
        ax.text(x, y, NAMES[k], color="white", fontsize=12, ha="center", va="center", zorder=4)
    ax.set_xlim(-0.4, 2.9); ax.set_ylim(-0.7, 1.4); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(title, fontsize=11)


def main():
    A_true, B_true = linearize(CartPoleParams())
    A_id, B_id = learned_model()
    fig, axs = plt.subplots(1, 2, figsize=(8.4, 3.3))
    draw(axs[0], A_true, B_true.ravel(), "True linearization (from physics)")
    draw(axs[1], A_id, B_id.ravel(), "Learned by DMDc (from data only)")
    fig.text(0.5, 0.02, f"arrow j → i = entry of $\\mathcal{{A}}$ or $\\mathcal{{B}}$;  green > 0, red < 0;  "
             f"|weight| < {THRESH} hidden;  orange = input (driver node)", ha="center", fontsize=8.5)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(OUT, dpi=200)
    print("saved", OUT)


if __name__ == "__main__":
    main()
