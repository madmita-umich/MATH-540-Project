"""
Objectives 2 & 3 - SVD truncation and DMDc model identification.

Notation follows the MATH/BIOINF 540 course notes and Proctor, Brunton & Kutz
(2016), "Dynamic mode decomposition with control":

    snapshots   x_k (state, n x 1)  and  u_k (control, l x 1),  k = 1, ..., m
    X   = [x_1, ..., x_{m-1}]          (n x m-1)   state snapshot matrix
    X'  = [x_2, ..., x_m]              (n x m-1)   time-shifted snapshot matrix
    Upsilon = [u_1, ..., u_{m-1}]      (l x m-1)   control snapshot matrix

DMDc looks for the state transition matrix A and control matrix B with

    x_{k+1} = A x_k + B u_k      i.e.      X' ~ A X + B Upsilon = G Omega,
    G = [A  B],   Omega = [X; Upsilon].

Algorithm (course notes / Proctor et al. section 3.4):
  1. SVD of the input space, truncated to rank p:
         Omega ~ U_tilde Sigma_tilde V_tilde^*,   U_tilde = [U_tilde1; U_tilde2]
  2. Approximate G = [A B]:
         A_bar = X' V_tilde Sigma_tilde^-1 U_tilde1^*
         B_bar = X' V_tilde Sigma_tilde^-1 U_tilde2^*
  3. SVD of the output space, truncated to rank r:   X' ~ U_hat Sigma_hat V_hat^*
         A_tilde = U_hat^* A_bar U_hat,   B_tilde = U_hat^* B_bar
  4. Eigendecomposition  A_tilde W = W Lambda  (DMD eigenvalues lambda)
  5. DMD modes  Phi = X' V_tilde Sigma_tilde^-1 U_tilde1^* U_hat W

(^* is the conjugate transpose; for real data it is the transpose ^T.)
For a full-state measurement (n = 4) we keep r = n, so A_tilde is similar to A_bar.
"""
from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import logm


# --------------------------------------------------------------------------- #
# SVD rank selection
# --------------------------------------------------------------------------- #
def optimal_hard_threshold_rank(s: np.ndarray, shape: tuple) -> int:
    """Optimal hard threshold for singular values with unknown noise level
    (Gavish & Donoho, 2014):  tau = omega(beta) * median(s)."""
    rows, cols = shape
    beta = min(rows, cols) / max(rows, cols)
    omega = 0.56 * beta**3 - 0.95 * beta**2 + 1.82 * beta + 1.43
    return max(1, int(np.sum(s > omega * np.median(s))))


def energy_rank(s: np.ndarray, energy: float) -> int:
    """Smallest rank capturing `energy` (e.g. 0.999) of the total sum of sigma^2."""
    cum = np.cumsum(s**2) / np.sum(s**2)
    return int(np.searchsorted(cum, energy) + 1)


def choose_rank(s: np.ndarray, shape: tuple, rule) -> int:
    """rule: None (keep all non-zero), int, 'gd' (optimal hard threshold,
    Gavish-Donoho), or float in (0,1) (energy fraction)."""
    if rule is None:
        return int(np.sum(s > s[0] * 1e-12))
    if isinstance(rule, str):
        if rule == "gd":
            return optimal_hard_threshold_rank(s, shape)
        raise ValueError(f"unknown rank rule {rule!r}")
    if isinstance(rule, float) and 0 < rule < 1:
        return energy_rank(s, rule)
    return int(min(rule, len(s)))


# --------------------------------------------------------------------------- #
# DMDc
# --------------------------------------------------------------------------- #
@dataclass
class DMDcModel:
    A_bar: np.ndarray        # (n x n) state transition matrix (full)
    B_bar: np.ndarray        # (n x l) control matrix (full)
    A_tilde: np.ndarray      # (r x r) reduced state transition matrix
    B_tilde: np.ndarray      # (r x l) reduced control matrix
    U_hat: np.ndarray        # (n x r) output-space basis:  x = U_hat x_tilde
    lam: np.ndarray          # DMD eigenvalues lambda (diagonal of Lambda)
    Phi: np.ndarray          # DMD modes (n x r)
    sigma_omega: np.ndarray  # singular values of Omega = [X; Upsilon]
    sigma_xp: np.ndarray     # singular values of X'
    p: int                   # truncation value for Omega
    r: int                   # truncation value for X'
    dt: float                # sampling interval Delta t
    info: dict = field(default_factory=dict)

    def predict(self, x0: np.ndarray, Upsilon: np.ndarray) -> np.ndarray:
        """Roll x_{k+1} = A_bar x_k + B_bar u_k forward from x0 under controls Upsilon (l x T)."""
        T = Upsilon.shape[1]
        out = np.zeros((self.A_bar.shape[0], T + 1))
        out[:, 0] = x0
        for k in range(T):
            out[:, k + 1] = self.A_bar @ out[:, k] + self.B_bar @ Upsilon[:, k]
        return out

    def continuous(self, reduced: bool = False):
        """Continuous-time matrices (calA, calB) with A_bar = exp(calA Delta t)
        (Kutz et al. 2016, eq. 1.7). B is included through the zero-order-hold
        block matrix:   exp([[calA, calB], [0, 0]] Delta t) = [[A_bar, B_bar], [0, I]]."""
        A, B = (self.A_tilde, self.B_tilde) if reduced else (self.A_bar, self.B_bar)
        n, l = B.shape
        blk = np.block([[A, B], [np.zeros((l, n)), np.eye(l)]])
        L = np.real(logm(blk)) / self.dt
        return L[:n, :n], L[:n, n:]


def tls_denoise(X: np.ndarray, Xp: np.ndarray, Upsilon: np.ndarray, rank: int):
    """Total-least-squares de-biasing (Hemati et al. 2017, extended to control).
    Not part of the standard DMDc algorithm -- our addition.

    Ordinary least squares assumes only X' is noisy. When X is noisy too, the
    fitted A is biased toward zero (eigenvalues shrink -> the unstable pole
    looks less unstable -> the LQR gain is too weak). Noise-free data satisfy
    X' = A X + B Upsilon, so the stacked matrix Z = [X; Upsilon; X'] has rank
    n + l. Projecting all three blocks onto Z's top `rank` right-singular
    vectors removes the noise components that break this linear relation."""
    n, l = X.shape[0], Upsilon.shape[0]
    Z = np.vstack([X, Upsilon, Xp])
    _, _, Vh = np.linalg.svd(Z, full_matrices=False)
    P = Vh[:rank].T @ Vh[:rank]
    Zp = Z @ P
    return Zp[:n], Zp[n + l:], Zp[n:n + l]


def dmdc(X: np.ndarray, Xp: np.ndarray, Upsilon: np.ndarray, dt: float,
         rank_omega=None, rank_xp=None, tls: bool = False) -> DMDcModel:
    """Dynamic Mode Decomposition with Control (A and B both unknown).

    X, Xp      : state snapshots X and time-shifted snapshots X'      (n x m-1)
    Upsilon    : control snapshots                                    (l x m-1)
    rank_omega : truncation rule for the SVD of Omega  -> p
    rank_xp    : truncation rule for the SVD of X'     -> r
    tls        : total-least-squares de-noising first (our addition)
    """
    n, l = X.shape[0], Upsilon.shape[0]
    if tls:
        X, Xp, Upsilon = tls_denoise(X, Xp, Upsilon, rank=n + l)

    # Step 1: SVD of the input space Omega = [X; Upsilon], truncated to rank p
    Omega = np.vstack([X, Upsilon])
    U_full, s_full, Vh_full = np.linalg.svd(Omega, full_matrices=False)
    p = choose_rank(s_full, Omega.shape, rank_omega)
    U_tilde, Sigma_tilde, V_tilde = U_full[:, :p], np.diag(s_full[:p]), Vh_full[:p].T
    U_tilde1, U_tilde2 = U_tilde[:n], U_tilde[n:]       # state rows / control rows

    # Step 2: approximate G = [A B]
    XpVSinv = Xp @ V_tilde @ np.linalg.inv(Sigma_tilde)
    A_bar = XpVSinv @ U_tilde1.conj().T
    B_bar = XpVSinv @ U_tilde2.conj().T

    # Step 3: SVD of the output space X', truncated to rank r
    U_hat_full, s_hat, _ = np.linalg.svd(Xp, full_matrices=False)
    r = min(choose_rank(s_hat, Xp.shape, rank_xp), p)
    U_hat = U_hat_full[:, :r]
    A_tilde = U_hat.conj().T @ A_bar @ U_hat
    B_tilde = U_hat.conj().T @ B_bar

    # Step 4: A_tilde W = W Lambda
    lam, W = np.linalg.eig(A_tilde)

    # Step 5: DMD modes Phi = X' V_tilde Sigma_tilde^-1 U_tilde1^* U_hat W
    Phi = XpVSinv @ U_tilde1.conj().T @ U_hat @ W

    return DMDcModel(A_bar=A_bar, B_bar=B_bar, A_tilde=A_tilde, B_tilde=B_tilde, U_hat=U_hat,
                     lam=lam, Phi=Phi, sigma_omega=s_full, sigma_xp=s_hat, p=p, r=r, dt=dt)


def dmd(X: np.ndarray, Xp: np.ndarray, rank=None) -> np.ndarray:
    """Plain (exact) DMD that IGNORES the controls:  A ~ X' X^dagger,  with the
    pseudoinverse from the SVD  X = U Sigma V^*.
    Used to demonstrate the proposal's claim that standard DMD fails when
    external control inputs are present: the controls' effect gets wrongly
    absorbed into A, corrupting its eigenvalues."""
    U, s, Vh = np.linalg.svd(X, full_matrices=False)
    r = choose_rank(s, X.shape, rank)
    return Xp @ Vh[:r].conj().T @ np.diag(1 / s[:r]) @ U[:, :r].conj().T


def one_step_error(A, B, X, Xp, Upsilon) -> float:
    """Relative one-step-ahead prediction error ||X' - (AX + B Upsilon)||_F / ||X'||_F."""
    return float(np.linalg.norm(Xp - (A @ X + B @ Upsilon)) / np.linalg.norm(Xp))
