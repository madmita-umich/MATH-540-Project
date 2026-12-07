"""
Non-linear cart-pole (inverted pendulum on a cart) simulator.

This module is the "robot". Everything else in the project treats it as a
black box that produces sensor logs -- the DMDc pipeline never looks at the
equations below. The equations are only used to:
  1. generate the training data (as a real robot would), and
  2. build the *benchmark* physics-based LQR we compare against.

State vector  x = [p, p_dot, theta, theta_dot]
    p          cart position              [m]
    p_dot      cart velocity              [m/s]
    theta      pole angle from UPRIGHT    [rad]  (theta = 0 is the unstable equilibrium)
    theta_dot  pole angular velocity      [rad/s]
Input         u = horizontal force on the cart [N]

Equations of motion (point mass m on a massless rod of length L,
derived from the Euler-Lagrange equations):

    p_ddot     = (u - d*p_dot + m*L*theta_dot^2*sin(theta) - m*g*sin(theta)*cos(theta))
                 / (M + m*sin(theta)^2)
    theta_ddot = (g*sin(theta) - cos(theta)*p_ddot) / L
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CartPoleParams:
    M: float = 1.0     # cart mass            [kg]
    m: float = 0.3     # pole (bob) mass      [kg]
    L: float = 0.5     # pole length          [m]
    g: float = 9.81    # gravity              [m/s^2]
    d: float = 0.1     # cart viscous damping [N s/m]

    def scaled(self, factor: float) -> "CartPoleParams":
        """Return a 'miscalibrated' copy: masses and length off by `factor`.
        Used to show how sensitive classical model-based control is to
        parameter errors (the problem statement of the proposal)."""
        return CartPoleParams(M=self.M * factor, m=self.m * factor,
                              L=self.L * factor, g=self.g, d=self.d)


STATE_NAMES = ["cart position p [m]", "cart velocity [m/s]",
               "pole angle theta [rad]", "pole ang. velocity [rad/s]"]
N_STATES = 4
N_INPUTS = 1


def dynamics(x: np.ndarray, u: float, prm: CartPoleParams) -> np.ndarray:
    """Continuous-time non-linear vector field  x_dot = f(x, u)."""
    p, p_dot, th, th_dot = x
    s, c = np.sin(th), np.cos(th)
    p_ddot = (u - prm.d * p_dot + prm.m * prm.L * th_dot**2 * s
              - prm.m * prm.g * s * c) / (prm.M + prm.m * s**2)
    th_ddot = (prm.g * s - c * p_ddot) / prm.L
    return np.array([p_dot, p_ddot, th_dot, th_ddot])


def step(x: np.ndarray, u: float, dt: float, prm: CartPoleParams,
         substeps: int = 4) -> np.ndarray:
    """Advance one sample period `dt` with the input held constant
    (zero-order hold, exactly like a digital controller), using RK4."""
    h = dt / substeps
    for _ in range(substeps):
        k1 = dynamics(x, u, prm)
        k2 = dynamics(x + 0.5 * h * k1, u, prm)
        k3 = dynamics(x + 0.5 * h * k2, u, prm)
        k4 = dynamics(x + h * k3, u, prm)
        x = x + (h / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
    return x


def linearize(prm: CartPoleParams, x0=None, u0: float = 0.0, eps: float = 1e-6):
    """Jacobian linearisation (A, B) of the continuous dynamics about (x0, u0).
    This is the classical 'model-based' route the proposal wants to avoid; we
    keep it only as a benchmark ('oracle' model)."""
    x0 = np.zeros(N_STATES) if x0 is None else np.asarray(x0, float)
    A = np.zeros((N_STATES, N_STATES))
    for i in range(N_STATES):
        dx = np.zeros(N_STATES)
        dx[i] = eps
        A[:, i] = (dynamics(x0 + dx, u0, prm) - dynamics(x0 - dx, u0, prm)) / (2 * eps)
    B = ((dynamics(x0, u0 + eps, prm) - dynamics(x0, u0 - eps, prm)) / (2 * eps)).reshape(-1, 1)
    return A, B
