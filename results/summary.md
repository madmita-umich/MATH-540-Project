# DMDc + LQR pipeline results

Settings: episodes=40, steps/episode=40, dt=0.01, noise_std=0.005, TLS=True, rank rule=None, seed=0

## Identification

* SVD rank kept: p = 5 (of 5), r = 4
* Singular values of Omega: [60.937 21.673  4.536  3.674  0.993]
* Eigenvalue error vs true linearisation: DMDc = 0.0018, plain DMD (ignores u) = 0.0103
* One-step relative prediction error on clean validation data: 1.47e-03

Identified continuous-time model (from matrix log):

```
A_id =
[[-0.019  0.996  0.073 -0.002]
 [ 0.021  0.005 -3.069  0.1  ]
 [-0.05  -0.     0.05   0.997]
 [ 0.068  0.052 25.227 -0.186]]
B_id = [ 0.007  1.007 -0.002 -2.01 ]

A_true (Jacobian, for comparison) =
[[ 0.     1.     0.     0.   ]
 [ 0.    -0.1   -2.943  0.   ]
 [ 0.     0.     0.     1.   ]
 [ 0.     0.2   25.506  0.   ]]
B_true = [ 0.  1.  0. -2.]
```

## Controllability & spectrum

| metric | DMDc model | true linearisation |
|---|---|---|
| rank of controllability matrix | 4 | 4 |
| condition number of ctrb matrix | 1.189e+06 | 1.146e+06 |
| min eigenvalue of 1 s Gramian | 5.922e-06 | 6.328e-06 |
| trace of 1 s Gramian | 20.53 | 24.1 |
| min driver nodes (network view) | 1 | 1 |
| spectral radius |lambda|max | 1.051 | 1.052 |
| unstable modes (|lambda| > 1.001) | 2 | 1 |
| marginal modes (|lambda| ~ 1) | 0 | 2 |

Continuous-time eigenvalues (DMDc): -5.083+0.000j, -0.190+0.000j, +0.176+0.000j, +4.948+0.000j

Continuous-time eigenvalues (true): -5.062+0.000j, -0.077+0.000j, +0.000+0.000j, +5.039+0.000j

## LQR gains

```
DMDc-LQR (data-driven)              K = [ -9.42 -11.65 -74.53 -14.75]
Oracle-LQR (exact physics)          K = [-10.   -11.8  -74.95 -14.93]
Miscalibrated-LQR (params x0.7)     K = [-10.   -10.98 -62.03 -10.12]
Miscalibrated-LQR (params x1.5)     K = [-10.   -13.21 -98.51 -24.68]
```

## Closed-loop benchmark on the TRUE non-linear robot

40 random initial conditions (|theta0| <= 0.3 rad ~ 17 deg, |p0| <= 0.5 m), sensor noise 0.005, force limit 30 N. Settled = |theta| < 0.02 rad and |p| < 5 cm.

| controller | success rate | mean settling time [s] | median [s] | mean effort int(u^2)dt |
|---|---|---|---|---|
| DMDc-LQR (data-driven) | 100% | 1.60 | 1.88 | 8.2 |
| Oracle-LQR (exact physics) | 100% | 1.57 | 1.79 | 8.3 |
| Miscalibrated-LQR (params x0.7) | 100% | 1.31 | 1.49 | 12.9 |
| Miscalibrated-LQR (params x1.5) | 100% | 2.14 | 2.39 | 8.3 |
| PD (angle only) | 0% | nan | nan | 2.6 |

## Figures

* `fig0_data_bursts.png`
* `fig1_training_data.png`
* `fig2_singular_values.png`
* `fig3_eigenvalues.png`
* `fig4_prediction.png`
* `fig5_closed_loop.png`
* `fig6_data_efficiency.png`
* `fig7_noise_tolerance.png`
* `fig8_sensor_svd.png`
