"""
Objective 4 - Controllability and spectrum analysis
(notation of the MATH/BIOINF 540 controllability notes and PS4).

Given an identified (A, B) we ask:

  * Is it STABLE?  DMD eigenvalues lambda with |lambda| > 1 are unstable
    modes (the falling pendulum). Equivalently, the continuous-time
    eigenvalues omega = ln(lambda)/dt have Re(omega) > 0.
  * Is it CONTROLLABLE?  Kalman's rank condition: the controllability matrix
        C = [B, AB, A^2 B, ..., A^{n-1} B]
    must satisfy rank(C) = n. Rank alone is a yes/no answer, so we also report
    quantitative "control authority" metrics: the singular values / condition
    number of C and the discrete-time controllability Gramian over K steps
        W_c = sum_{k=0}^{K-1} A^k B B^T (A^k)^T,
    whose trace tr(W_c) measures average controllability and whose smallest
    eigenvalue measures the hardest direction to push the state.
  * Network view (Liu, Slotine & Barabasi 2011; Yuan et al. 2013): treating
    A as a weighted network of states, the minimum number of driver nodes N_D
    needed for full control is the maximum GEOMETRIC multiplicity of A's
    eigenvalues. One actuator suffices iff N_D = 1.
"""
import numpy as np


def controllability_matrix(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    n = A.shape[0]
    blocks, AkB = [], B
    for _ in range(n):
        blocks.append(AkB)
        AkB = A @ AkB
    return np.hstack(blocks)


def finite_gramian(A: np.ndarray, B: np.ndarray, horizon: int = 100) -> np.ndarray:
    """Controllability Gramian  W_c = sum_{k=0}^{K-1} A^k B B^T (A^k)^T  with
    K = `horizon` (as in PS4). The infinite-horizon Gramian does not exist
    for an unstable A."""
    W = np.zeros((A.shape[0], A.shape[0]))
    Ak = np.eye(A.shape[0])
    for _ in range(horizon):
        W += Ak @ B @ B.T @ Ak.T
        Ak = A @ Ak
    return W


def min_driver_nodes(A: np.ndarray, tol: float = 1e-6) -> int:
    """Minimum number of driver nodes N_D (exact controllability): the maximum
    geometric multiplicity of the eigenvalues of A."""
    n = A.shape[0]
    lam = np.linalg.eigvals(A)
    best, seen = 1, []
    for l in lam:
        if any(abs(l - s) < 1e-4 for s in seen):
            continue
        seen.append(l)
        best = max(best, n - np.linalg.matrix_rank(A - l * np.eye(n), tol=tol))
    return int(best)


def controllability_report(A: np.ndarray, B: np.ndarray, dt: float,
                           gramian_horizon: int = 100) -> dict:
    Cm = controllability_matrix(A, B)
    sv = np.linalg.svd(Cm, compute_uv=False)
    W = finite_gramian(A, B, gramian_horizon)
    w_eig = np.sort(np.linalg.eigvalsh(W))
    lam = np.linalg.eigvals(A)
    omega = np.log(lam.astype(complex)) / dt           # continuous-time eigenvalues omega = ln(lambda)/dt
    return {
        "rank": int(np.linalg.matrix_rank(Cm, tol=sv[0] * 1e-10)),
        "n": A.shape[0],
        "ctrb_singular_values": sv,
        "ctrb_condition_number": float(sv[0] / sv[-1]),
        "gramian_eigs": w_eig,
        "gramian_min_eig": float(w_eig[0]),
        "gramian_trace": float(np.trace(W)),
        "min_driver_nodes": min_driver_nodes(A),
        "eig_discrete": lam,
        "eig_continuous": omega,
        "spectral_radius": float(np.max(np.abs(lam))),
        # |lambda| within 1e-3 of 1 is "marginal" (e.g. the cart-position
        # integrator, omega ~ 0); clearly outside is genuinely unstable.
        "n_unstable": int(np.sum(np.abs(lam) > 1 + 1e-3)),
        "n_marginal": int(np.sum(np.abs(np.abs(lam) - 1) <= 1e-3)),
    }


def eig_match_error(lam_est: np.ndarray, lam_true: np.ndarray) -> float:
    """Max distance between estimated and true eigenvalues after optimal
    pairing (small n, so brute-force over permutations is fine)."""
    from itertools import permutations
    lam_est, lam_true = np.asarray(lam_est), np.asarray(lam_true)
    if len(lam_est) != len(lam_true):
        return float("nan")
    return float(min(np.max(np.abs(lam_est[list(p)] - lam_true))
                     for p in permutations(range(len(lam_est)))))
