"""Unit tests.  Run from the project folder with:   python -m unittest -v"""
import unittest

import numpy as np
from scipy.linalg import expm

from dmdc_control import (CartPoleParams, controllability_report, default_weights, dmdc,
                          eig_match_error, generate_snapshots, linearize, lqr_continuous,
                          simulate_closed_loop, state_feedback)
from dmdc_control.dmdc import choose_rank


class TestDMDc(unittest.TestCase):
    def test_recovers_exact_linear_system(self):
        """On data from a truly linear system DMDc must recover A and B exactly."""
        rng = np.random.default_rng(0)
        A = np.array([[0.9, 0.1], [0.0, 1.05]])
        B = np.array([[0.0], [0.2]])
        Upsilon = rng.standard_normal((1, 200))
        X = np.zeros((2, 201))
        X[:, 0] = [1, -1]
        for k in range(200):
            X[:, k + 1] = A @ X[:, k] + B @ Upsilon[:, k]
        m = dmdc(X[:, :-1], X[:, 1:], Upsilon, dt=0.1)
        np.testing.assert_allclose(m.A_bar, A, atol=1e-10)
        np.testing.assert_allclose(m.B_bar, B, atol=1e-10)

    def test_continuous_conversion_roundtrip(self):
        prm = CartPoleParams()
        Ac, Bc = linearize(prm)
        dt = 0.01
        n = 4
        M = expm(np.block([[Ac, Bc], [np.zeros((1, 5))]]) * dt)
        X = np.random.default_rng(1).standard_normal((4, 50))
        Upsilon = np.random.default_rng(2).standard_normal((1, 50))
        Xp = M[:n, :n] @ X + M[:n, n:] @ Upsilon
        A2, B2 = dmdc(X, Xp, Upsilon, dt).continuous()
        np.testing.assert_allclose(A2, Ac, atol=1e-6)
        np.testing.assert_allclose(B2, Bc, atol=1e-6)

    def test_cartpole_identification_close_to_truth(self):
        prm, dt = CartPoleParams(), 0.01
        d = generate_snapshots(prm, n_episodes=20, noise_std=0.0, seed=0)
        m = dmdc(d.X, d.Xp, d.Upsilon, dt)
        Ac, _ = linearize(prm)
        self.assertLess(eig_match_error(m.lam, np.linalg.eigvals(expm(Ac * dt))), 0.01)

    def test_rank_rules(self):
        s = np.array([10.0, 5.0, 1.0, 1e-3, 1e-4])
        self.assertEqual(choose_rank(s, (5, 100), 3), 3)
        self.assertEqual(choose_rank(s, (5, 100), 0.99), 2)


class TestControl(unittest.TestCase):
    def test_true_model_is_controllable_and_unstable(self):
        Ac, Bc = linearize(CartPoleParams())
        rep = controllability_report(expm(Ac * 0.01), Bc * 0.01, 0.01)
        self.assertEqual(rep["rank"], 4)
        self.assertEqual(rep["n_unstable"], 1)

    def test_dmdc_lqr_stabilises(self):
        prm, dt = CartPoleParams(), 0.01
        d = generate_snapshots(prm, n_episodes=20, noise_std=0.002, seed=3)
        A, B = dmdc(d.X, d.Xp, d.Upsilon, dt, tls=True).continuous()
        K, _ = lqr_continuous(A, B, *default_weights())
        r = simulate_closed_loop(state_feedback("x", K), [0.2, 0, 0.2, 0], prm, dt=dt, T=6)
        self.assertTrue(r.success)


if __name__ == "__main__":
    unittest.main()
