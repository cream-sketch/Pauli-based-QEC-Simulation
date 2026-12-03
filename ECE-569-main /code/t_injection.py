"""Simulate the two-qubit T-state injection gadget in Qiskit Aer."""

from copy import deepcopy
from dataclasses import dataclass

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.controlflow import IfElseOp
from qiskit.circuit.library import TGate, ZGate
from qiskit.quantum_info import DensityMatrix, Kraus, Statevector, state_fidelity
from qiskit_aer import AerSimulator


@dataclass
class InjectionResult:
    """Reduced data states and fidelities against the ideal direct T gate."""

    target_state: Statevector
    output_state: DensityMatrix
    fidelity: float
    branch_states: dict[int, DensityMatrix]
    branch_fidelities: dict[int, float]
    branch_counts: dict[int, int]


def make_injection_circuit(input_state, p_raw: float = 0.0) -> QuantumCircuit:
    """Prepare the data and resource qubits, then inject T with feedforward.

    ``input_state`` is a normalized one-qubit statevector or two amplitudes.
    ``p_raw`` is the probability of a Z error on the prepared |T> ancilla.
    """
    state = _as_statevector(input_state)
    if state.num_qubits != 1 or not state.is_valid():
        raise ValueError("input_state must be a normalized one-qubit state")
    if not 0 <= p_raw <= 1:
        raise ValueError("p_raw must be between 0 and 1")

    circuit = QuantumCircuit(2, 1, name="t_injection")
    data, ancilla = circuit.qubits
    branch = circuit.clbits[0]
    circuit.prepare_state(state, data)
    circuit.h(ancilla)
    circuit.t(ancilla)
    if p_raw:
        phase_flip = Kraus(
            [np.sqrt(1 - p_raw) * np.eye(2), np.sqrt(p_raw) * ZGate().to_matrix()]
        )
        circuit.append(phase_flip.to_instruction(), [ancilla])
    circuit.cx(data, ancilla)
    circuit.measure(ancilla, branch)
    with circuit.if_test((branch, 1)):
        circuit.s(data)
    return circuit


def simulate_injection(
    input_state,
    p_raw: float = 0.0,
    *,
    backend=None,
    shots: int = 4096,
    seed: int = 42,
) -> InjectionResult:
    """Simulate the injection as a density matrix, optionally using device noise.

    A Qiskit backend adds its calibration-derived errors to the full circuit.
    The ancilla's phase-flip channel remains a separately controlled parameter.
    Branch states and fidelities are returned for outcomes observed in the shots.
    """
    return _run_injection(input_state, p_raw, "density_matrix", backend, shots, seed)


def verify_ideal_injection(input_state) -> dict[int, float]:
    """Check both noiseless measurement branches against the direct T gate."""
    result = _run_injection(input_state, 0.0, "statevector", None, 128, 42)
    if result.branch_fidelities.keys() != {0, 1}:
        raise RuntimeError("ideal verification requires both measurement branches")
    return result.branch_fidelities


def _as_statevector(input_state) -> Statevector:
    if isinstance(input_state, Statevector):
        return input_state
    return Statevector(np.asarray(input_state))


def _fidelity(target, state) -> float:
    # Floating-point roundoff can put fidelities just outside [0, 1].
    return float(np.clip(state_fidelity(target, state), 0.0, 1.0))


def _run_injection(input_state, p_raw, method, backend, shots, seed):
    if shots <= 0:
        raise ValueError("shots must be positive")

    state = _as_statevector(input_state)
    circuit = make_injection_circuit(state, p_raw)
    target_state = state.evolve(TGate())
    if backend is None:
        simulator = AerSimulator(method=method)
        target = simulator.target
    else:
        simulator = AerSimulator.from_backend(backend, method=method)
        target = deepcopy(backend.target)
        # The physical target provides gate and layout constraints. Aer handles
        # the abstract ancilla noise channel and the classical S correction.
        if "if_else" not in target:
            target.add_instruction(IfElseOp, name="if_else")
        for instruction in circuit.data:
            operation = instruction.operation
            if operation.name == "kraus" and operation.name not in target:
                target.add_instruction(operation)

    compiled = transpile(circuit, target=target, optimization_level=0, seed_transpiler=seed)
    data_index = compiled.layout.final_index_layout()[0] if compiled.layout else 0
    compiled.save_density_matrix([data_index], label="output")
    compiled.save_density_matrix([data_index], label="branches", conditional=True)
    result = simulator.run(compiled, shots=shots, seed_simulator=seed).result()
    if not result.success:
        raise RuntimeError(f"Aer failed to simulate the injection: {result.status}")

    saved = result.data(0)
    output_state = DensityMatrix(saved["output"])
    branch_states = {
        int(branch, 16): DensityMatrix(matrix) for branch, matrix in saved["branches"].items()
    }
    counts = result.get_counts(0)
    return InjectionResult(
        target_state=target_state,
        output_state=output_state,
        fidelity=_fidelity(target_state, output_state),
        branch_states=branch_states,
        branch_fidelities={
            branch: _fidelity(target_state, matrix) for branch, matrix in branch_states.items()
        },
        branch_counts={branch: counts.get(str(branch), 0) for branch in (0, 1)},
    )
