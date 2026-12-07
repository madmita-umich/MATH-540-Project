"""Equation-free robotic control: DMDc system identification + LQR stabilisation
of a cart-pole. See README.md for a full walkthrough."""
from .cartpole import CartPoleParams, dynamics, step, linearize, STATE_NAMES
from .data import generate_snapshots, lift_to_sensors, SnapshotData
from .dmdc import dmdc, dmd, DMDcModel, one_step_error, choose_rank
from .analysis import controllability_report, controllability_matrix, eig_match_error
from .control import (lqr_continuous, lqr_discrete, default_weights, state_feedback,
                      pd_angle_controller, simulate_closed_loop, benchmark, Controller)
