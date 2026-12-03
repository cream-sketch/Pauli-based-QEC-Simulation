"""A generic, device-independent "gate infidelity" noise model.

The project already has two noise sources, both used throughout
week_notes/week2_notes.md and code/t_injection.py:

  - `p_raw`: a Z-type phase-flip channel on the raw |T> resource state
    itself (the magic-state error, independent of which hardware runs
    the circuit).
  - An IBM calibration snapshot (FakeManilaV2 in run_injection.py,
    FakeSherbrooke in experiment.py): real device-specific gate/readout
    error rates, fixed by that device's calibration and its qubit count
    (FakeManilaV2 has only 5 qubits -- too few for anything bigger, e.g.
    the 15 physical qubits used by the 15-to-1 distillation circuit).

This module adds a THIRD option for when you want "some generic gate
error rate" without committing to a specific real device's calibration
or qubit count: a single depolarizing-error parameter applied uniformly
to every 1-qubit gate, every 2-qubit gate, and (optionally) every
measurement, via a plain `qiskit_aer.noise.NoiseModel` that works with
`AerSimulator(noise_model=...)` on a circuit of ANY qubit count, exactly
like a FakeBackend's noise model would, but with no device attached and
one tunable "infidelity" number instead of a frozen calibration.

Using `AerSimulator(method="density_matrix", ...)` with this noise model
on a large circuit (e.g. the 15 qubits in distillation_15to1.py) hits the
~17 GB-scale cost already noted there: density_matrix exactly tracks
every noise branch at once, so its memory is O(4^n).

Use `method="statevector"` instead when you don't need the exact mixed
state, only error statistics over many runs: for a Kraus/depolarizing
noise model, Aer then samples ONE concrete error realization per shot
(draw a random number per noisy gate; if it falls in that gate's error
probability, apply the error) and evolves a single pure state, which is
O(2^n) per shot -- this is the standard "quantum trajectory" / Monte
Carlo wavefunction method. Repeating over many shots and averaging gives
the same statistics as density_matrix, at a small fraction of the memory
and time (measured: the full 15-qubit distillation circuit -- encoding +
15 T's -- runs 2000 shots in ~3s with method="statevector", versus being
impractical with method="density_matrix").
"""
from __future__ import annotations

from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error


def gate_infidelity_noise_model(
    p1: float,
    p2: float | None = None,
    p_meas: float | None = None,
    *,
    one_qubit_gates=("h", "s", "sdg", "x", "y", "z", "sx", "id"),
    two_qubit_gates=("cx", "cz", "swap"),
) -> NoiseModel:
    """A uniform depolarizing noise model: `p1` is the 1-qubit gate error
    rate, `p2` the 2-qubit gate error rate (defaults to 10*p1, since
    2-qubit gates are typically the dominant error source on real
    hardware), and `p_meas` an optional symmetric readout-flip
    probability (defaults to `p1` if not given).

    All three are treated here as plain probabilities, not a specific
    device's calibrated average gate fidelities -- this model is for
    generic "how sensitive is this circuit to gate infidelity" sweeps,
    not for predicting a named device's behavior (use a FakeBackend
    snapshot for that, as in run_injection.py/experiment.py).
    """
    if not 0 <= p1 <= 1:
        raise ValueError("p1 must be between 0 and 1")
    if p2 is None:
        p2 = min(1.0, 10 * p1)
    if p_meas is None:
        p_meas = p1
    if not 0 <= p2 <= 1:
        raise ValueError("p2 must be between 0 and 1")
    if not 0 <= p_meas <= 1:
        raise ValueError("p_meas must be between 0 and 1")

    model = NoiseModel()
    if p1:
        model.add_all_qubit_quantum_error(depolarizing_error(p1, 1), one_qubit_gates)
    if p2:
        model.add_all_qubit_quantum_error(depolarizing_error(p2, 2), two_qubit_gates)
    if p_meas:
        model.add_all_qubit_readout_error(
            ReadoutError([[1 - p_meas, p_meas], [p_meas, 1 - p_meas]])
        )
    return model
