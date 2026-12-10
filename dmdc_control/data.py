"""
Objective 1 - Simulate non-linear trajectories under persistent excitation.

Because the upright pendulum is unstable, one long open-loop experiment would
just fall over. Instead we record many SHORT episodes ("bursts") that start
near upright and are driven by a random, persistently exciting input. This is
how you would collect data on a real robot (e.g. catch the pole by hand, let
it go, log for half a second, repeat).

Output (the DMDc snapshot matrices; notation of the course notes and
Proctor et al. 2016):
    X       (n x m-1)  state snapshots         x_k
    Xp      (n x m-1)  time-shifted snapshots  x_{k+1}   (X')
    Upsilon (l x m-1)  control snapshots       u_k
Columns from different episodes are simply concatenated; each column is a
valid (x_k, u_k) -> x_{k+1} snapshot pair, which is all DMDc needs.
"""
from dataclasses import dataclass

import numpy as np

from .cartpole import CartPoleParams, step, N_STATES


@dataclass
class SnapshotData:
    X: np.ndarray
    Xp: np.ndarray
    Upsilon: np.ndarray
    dt: float
    episodes: list          # list of (states (n x T+1), inputs (1 x T)) for plotting


def excitation_signal(T: int, rng: np.random.Generator, amplitude: float,
                      kind: str = "multisine_noise", dt: float = 0.01) -> np.ndarray:
    """Persistently exciting input of length T.
    'white'           : Gaussian white noise
    'prbs'            : pseudo-random binary sequence (+/- amplitude, random hold times)
    'multisine_noise' : sum of random sinusoids + white noise (default)"""
    if kind == "white":
        return amplitude * rng.standard_normal(T)
    if kind == "prbs":
        u = np.empty(T)
        k = 0
        while k < T:
            hold = rng.integers(2, 10)
            u[k:k + hold] = amplitude * rng.choice([-1.0, 1.0])
            k += hold
        return u
    t = np.arange(T) * dt
    u = np.zeros(T)
    for _ in range(4):
        f = rng.uniform(0.2, 5.0)
        u += rng.uniform(0.3, 1.0) * np.sin(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi))
    u = amplitude * u / max(np.max(np.abs(u)), 1e-9)
    return u + 0.5 * amplitude * rng.standard_normal(T)


def generate_snapshots(prm: CartPoleParams = CartPoleParams(),
                       n_episodes: int = 40,
                       steps_per_episode: int = 40,
                       dt: float = 0.01,
                       input_amplitude: float = 2.0,
                       init_angle: float = 0.05,
                       noise_std: float = 0.0,
                       max_angle: float = 0.6,
                       excitation: str = "multisine_noise",
                       seed: int = 0) -> SnapshotData:
    """Run the non-linear simulator and build noisy snapshot matrices.

    noise_std : standard deviation of additive Gaussian MEASUREMENT noise on
                every recorded state (the true simulation itself is noise-free).
    max_angle : an episode is cut short if the pole falls past this angle,
                because far from upright the linear model is meaningless.
    """
    rng = np.random.default_rng(seed)
    Xs, Xps, Us, episodes = [], [], [], []
    for _ in range(n_episodes):
        x = np.array([rng.uniform(-0.2, 0.2), rng.uniform(-0.1, 0.1),
                      rng.uniform(-init_angle, init_angle), rng.uniform(-0.1, 0.1)])
        u_seq = excitation_signal(steps_per_episode, rng, input_amplitude, excitation, dt)
        traj = [x.copy()]
        used = 0
        for k in range(steps_per_episode):
            x = step(x, u_seq[k], dt, prm)
            if abs(x[2]) > max_angle:
                break
            traj.append(x.copy())
            used += 1
        if used < 2:
            continue
        traj = np.array(traj).T                       # n x (used+1)
        meas = traj + noise_std * rng.standard_normal(traj.shape)
        Xs.append(meas[:, :-1])
        Xps.append(meas[:, 1:])
        Us.append(u_seq[None, :used])
        episodes.append((traj, u_seq[None, :used]))
    X = np.hstack(Xs) if Xs else np.zeros((N_STATES, 0))
    return SnapshotData(X=X, Xp=np.hstack(Xps), Upsilon=np.hstack(Us), dt=dt, episodes=episodes)


def lift_to_sensors(X: np.ndarray, n_sensors: int, noise_std: float,
                    seed: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Simulate a redundant HIGH-DIMENSIONAL sensor array  y = C x + noise.
    Real robots log many correlated channels (encoders, IMUs, motor currents,
    camera features...). The underlying dynamics are still 4-dimensional, so
    the sensor matrix is LOW-RANK + noise -- exactly the situation where SVD
    truncation shines. Returns (Y, C)."""
    rng = np.random.default_rng(seed)
    C = rng.standard_normal((n_sensors, X.shape[0]))
    Y = C @ X + noise_std * rng.standard_normal((n_sensors, X.shape[1]))
    return Y, C
