"""
Objective 5 - LQR synthesis and closed-loop validation.

The Linear Quadratic Regulator picks the feedback  u = -K x  that minimises

        J = integral( x^T Q x + u^T R u ) dt

Q says how much we care about each state error, R how expensive actuation is.
K comes from solving the continuous algebraic Riccati equation (CARE)

        A^T P + P A - P B R^-1 B^T P + Q = 0 ,     K = R^-1 B^T P

The ONLY difference between our controllers is where (A, B) comes from:
    * DMDc-LQR       : (A, B) identified from data            <- the proposal
    * Oracle-LQR     : exact Jacobian of the true equations   <- best case benchmark
    * Miscal.-LQR    : Jacobian of equations with wrong masses/length (+/-30 %)
    * PD (angle only): hand-tuned PD on the pole angle, no model at all
"""
from dataclasses import dataclass
from typing import Callable

import numpy as np
from scipy.linalg import solve_continuous_are, solve_discrete_are

from .cartpole import CartPoleParams, step


def lqr_continuous(A, B, Q, R):
    P = solve_continuous_are(A, B, Q, R)
    K = np.linalg.solve(R, B.T @ P)
    return K, P


def lqr_discrete(A, B, Q, R):
    P = solve_discrete_are(A, B, Q, R)
    K = np.linalg.solve(R + B.T @ P @ B, B.T @ P @ A)
    return K, P


def default_weights():
    """Q penalises cart position and (heavily) pole angle; R penalises force."""
    Q = np.diag([10.0, 1.0, 100.0, 1.0])
    R = np.array([[0.1]])
    return Q, R


@dataclass
class Controller:
    name: str
    law: Callable[[np.ndarray], float]
    K: np.ndarray | None = None


def state_feedback(name: str, K: np.ndarray) -> Controller:
    K = np.atleast_2d(K)
    return Controller(name, lambda x: float(-(K @ x)[0]), K)


def pd_angle_controller(kp: float = 40.0, kd: float = 6.0) -> Controller:
    """Classic model-free baseline: push the cart toward where the pole is
    falling. Keeps the pole up but ignores the cart, which then drifts."""
    return Controller("PD (angle only)", lambda x: float(kp * x[2] + kd * x[3]))


@dataclass
class SimResult:
    t: np.ndarray
    x: np.ndarray       # true states (4 x T+1)
    u: np.ndarray       # applied inputs (T,)
    success: bool
    settling_time: float
    effort: float       # integral of u^2 dt
    max_force: float


def simulate_closed_loop(ctrl: Controller, x0, prm: CartPoleParams = CartPoleParams(),
                         dt: float = 0.01, T: float = 8.0, u_max: float = 30.0,
                         meas_noise: float = 0.0, seed: int = 0,
                         angle_tol: float = 0.02, pos_tol: float = 0.05) -> SimResult:
    """Run the controller on the TRUE non-linear robot.

    settling_time : first time after which |theta| < angle_tol (~1.1 deg) and
                    |p| < pos_tol for the rest of the run.
    success       : pole never falls past 90 deg and the system settles.
    """
    rng = np.random.default_rng(seed)
    N = int(round(T / dt))
    xs = np.zeros((4, N + 1))
    us = np.zeros(N)
    x = np.asarray(x0, float).copy()
    xs[:, 0] = x
    fell = False
    for k in range(N):
        y = x + meas_noise * rng.standard_normal(4)
        u = float(np.clip(ctrl.law(y), -u_max, u_max))
        x = step(x, u, dt, prm)
        us[k] = u
        xs[:, k + 1] = x
        if abs(x[2]) > np.pi / 2 or not np.all(np.isfinite(x)):
            fell = True
            xs[:, k + 2:] = np.nan
            break
    t = np.arange(N + 1) * dt
    settled = (np.abs(xs[2]) < angle_tol) & (np.abs(xs[0]) < pos_tol)
    if fell or not settled[-1]:
        ts = np.nan
    else:
        bad = np.where(~settled)[0]
        ts = 0.0 if len(bad) == 0 else t[min(bad[-1] + 1, N)]
    return SimResult(t=t, x=xs, u=us, success=not np.isnan(ts), settling_time=ts,
                     effort=float(np.sum(us**2) * dt), max_force=float(np.max(np.abs(us))))


def benchmark(controllers: list[Controller], n_trials: int = 50, seed: int = 123,
              max_angle: float = 0.3, max_pos: float = 0.5, **sim_kw) -> dict:
    """Monte-Carlo closed-loop test from random initial conditions."""
    rng = np.random.default_rng(seed)
    ics = [np.array([rng.uniform(-max_pos, max_pos), 0.0,
                     rng.uniform(-max_angle, max_angle), 0.0]) for _ in range(n_trials)]
    out = {}
    for c in controllers:
        res = [simulate_closed_loop(c, x0, seed=i, **sim_kw) for i, x0 in enumerate(ics)]
        ts = np.array([r.settling_time for r in res])
        ok = ~np.isnan(ts)
        out[c.name] = {
            "success_rate": float(ok.mean()),
            "settling_mean": float(np.mean(ts[ok])) if ok.any() else np.nan,
            "settling_median": float(np.median(ts[ok])) if ok.any() else np.nan,
            "effort_mean": float(np.mean([r.effort for r in res])),
            "results": res,
        }
    return out
