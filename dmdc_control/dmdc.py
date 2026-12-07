"""
Objectives 2 & 3 - SVD truncation and DMDc model identification.

Dynamic Mode Decomposition with Control (Proctor, Brunton & Kutz, 2016) looks
for the best-fit linear, discrete-time model

        x_{k+1} = A x_k + B u_k

from snapshot matrices X, X', U.  Writing G = [A  B] and Omega = [X; U]:

        X' = G Omega      =>      G = X' Omega^+          (least squares)

The pseudo-inverse is computed with a TRUNCATED SVD of Omega, which throws away
tiny singular values that are mostly measurement noise. A second SVD of X'
gives a basis U_hat for a reduced-order model of rank r:

        A_tilde = U_hat^T A U_hat ,   B_tilde = U_hat^T B

For a sensor array with many redundant channels the reduced model is much
smaller than the raw data; for a full-state measurement (n = 4) r = n.
"""
from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import logm


# --------------------------------------------------------------------------- #
# SVD rank selection
# --------------------------------------------------------------------------- #
def gavish_donoho_rank(s: np.ndarray, shape: tuple) -> int:
    """Optimal hard threshold for singular values with unknown noise level
    (Gavish & Donoho, 2014):  tau = omega(beta) * median(s)."""
    rows, cols = shape
    beta = min(rows, cols) / max(rows, cols)
    omega = 0.56 * beta**3 - 0.95 * beta**2 + 1.82 * beta + 1.43
    return max(1, int(np.sum(s > omega * np.median(s))))


def energy_rank(s: np.ndarray, energy: float) -> int:
    """Smallest rank capturing `energy` (e.g. 0.999) of the total sum of s^2."""
    cum = np.cumsum(s**2) / np.sum(s**2)
    return int(np.searchsorted(cum, energy) + 1)


def choose_rank(s: np.ndarray, shape: tuple, rule) -> int:
    """rule: None (keep all non-zero), int, 'gd' (Gavish-Donoho),
    or float in (0,1) (energy fraction)."""
    if rule is None:
        return int(np.sum(s > s[0] * 1e-12))
    if isinstance(rule, str):
        if rule == "gd":
            return gavish_donoho_rank(s, shape)
        raise ValueError(f"unknown rank rule {rule!r}")
    if isinstance(rule, float) and 0 < rule < 1:
        return energy_rank(s, rule)
    return int(min(rule, len(s)))


# --------------------------------------------------------------------------- #
# DMDc
# --------------------------------------------------------------------------- #
@dataclass
class DMDcModel:
    A: np.ndarray            # full (n x n) discrete-time state matrix
    B: np.ndarray            # full (n x q) discrete-time input matrix
    A_r: np.ndarray          # reduced (r x r) state matrix
    B_r: np.ndarray          # reduced (r x q) input matrix
    U_hat: np.ndarray        # (n x r) basis: x ~ U_hat z ,  z = U_hat^T x
    eigvals: np.ndarray      # discrete-time eigenvalues of A_r
    modes: np.ndarray        # DMD modes (n x r)
    sigma_omega: np.ndarray  # singular values of Omega = [X; U]
    sigma_xp: np.ndarray     # singular values of X'
    p: int                   # truncation rank used for Omega
    r: int                   # truncation rank used for X'
    dt: float
    info: dict = field(default_factory=dict)

    def predict(self, x0: np.ndarray, U: np.ndarray) -> np.ndarray:
        """Roll the identified linear model forward from x0 under inputs U (q x T)."""
        T = U.shape[1]
        out = np.zeros((self.A.shape[0], T + 1))
        out[:, 0] = x0
        for k in range(T):
            out[:, k + 1] = self.A @ out[:, k] + self.B @ U[:, k]
        return out

    def continuous(self, reduced: bool = False):
        """Convert the discrete model to continuous time (A_c, B_c) using the
        matrix logarithm of the zero-order-hold block matrix:
            expm([[A_c, B_c], [0, 0]] dt) = [[A, B], [0, I]]"""
        A, B = (self.A_r, self.B_r) if reduced else (self.A, self.B)
        n, q = B.shape
        blk = np.block([[A, B], [np.zeros((q, n)), np.eye(q)]])
        L = np.real(logm(blk)) / self.dt
        return L[:n, :n], L[:n, n:]


def tls_denoise(X: np.ndarray, Xp: np.ndarray, U: np.ndarray, rank: int):
    """Total-least-squares debiasing (Hemati et al. 2017, extended to control).

    Ordinary least squares assumes only X' is noisy. When X is noisy too, the
    fitted A is biased toward zero (eigenvalues shrink -> the unstable pole
    looks less unstable -> the LQR gain is too weak). Noise-free data satisfy
    X' = A X + B U, so the stacked matrix Z = [X; U; X'] has rank n + q.
    Projecting all three blocks onto Z's top `rank` right-singular vectors
    removes the noise components that break this linear relation."""
    n, q = X.shape[0], U.shape[0]
    Z = np.vstack([X, U, Xp])
    _, _, Vh = np.linalg.svd(Z, full_matrices=False)
    P = Vh[:rank].T @ Vh[:rank]
    Zp = Z @ P
    return Zp[:n], Zp[n + q:], Zp[n:n + q]


def dmdc(X: np.ndarray, Xp: np.ndarray, U: np.ndarray, dt: float,
         rank_omega=None, rank_xp=None, tls: bool = False) -> DMDcModel:
    """Dynamic Mode Decomposition with Control (unknown B).

    rank_omega : truncation rule for the SVD of Omega = [X; U]   (p)
    rank_xp    : truncation rule for the SVD of X'               (r)
    tls        : apply total-least-squares SVD denoising first (robust to
                 noise in X, at the cost of slightly more variance)
    """
    n = X.shape[0]
    if tls:
        X, Xp, U = tls_denoise(X, Xp, U, rank=n + U.shape[0])
    Omega = np.vstack([X, U])

    # --- SVD #1: Omega = U_t S_t V_t^T  (truncated to rank p) ---------------
    Ut, St, Vth = np.linalg.svd(Omega, full_matrices=False)
    p = choose_rank(St, Omega.shape, rank_omega)
    Ut, St, Vt = Ut[:, :p], St[:p], Vth[:p].T
    U1, U2 = Ut[:n], Ut[n:]                     # split into state / input parts

    # G = X' V S^-1 U^T  =>  A = X' V S^-1 U1^T,   B = X' V S^-1 U2^T
    XpVS = Xp @ Vt / St
    A = XpVS @ U1.T
    B = XpVS @ U2.T

    # --- SVD #2: X' = U_hat S_hat V_hat^T (rank r) -> reduced-order basis ----
    Uh, Sh, _ = np.linalg.svd(Xp, full_matrices=False)
    r = min(choose_rank(Sh, Xp.shape, rank_xp), p)
    Uh = Uh[:, :r]

    A_r = Uh.T @ A @ Uh
    B_r = Uh.T @ B
    eigvals, W = np.linalg.eig(A_r)
    modes = XpVS @ U1.T @ Uh @ W                # exact DMDc modes

    return DMDcModel(A=A, B=B, A_r=A_r, B_r=B_r, U_hat=Uh, eigvals=eigvals,
                     modes=modes, sigma_omega=np.linalg.svd(Omega, compute_uv=False),
                     sigma_xp=np.linalg.svd(Xp, compute_uv=False), p=p, r=r, dt=dt)


def dmd(X: np.ndarray, Xp: np.ndarray, rank=None) -> np.ndarray:
    """Plain (exact) DMD that IGNORES the input:  A ~ X' X^+.
    Used to demonstrate the proposal's claim that standard DMD fails when
    external control inputs are present: the input's effect gets wrongly
    absorbed into A, corrupting its eigenvalues."""
    Ux, Sx, Vxh = np.linalg.svd(X, full_matrices=False)
    k = choose_rank(Sx, X.shape, rank)
    return Xp @ Vxh[:k].T @ np.diag(1 / Sx[:k]) @ Ux[:, :k].T


def one_step_error(A, B, X, Xp, U) -> float:
    """Relative one-step-ahead prediction error ||X' - (AX + BU)|| / ||X'||."""
    return float(np.linalg.norm(Xp - (A @ X + B @ U)) / np.linalg.norm(Xp))
