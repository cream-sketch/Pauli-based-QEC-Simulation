import unittest

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Operator

from pbc_compiler import commute_cliffords_to_end, program_to_circuit, simplify_program


def unitaries_equal_up_to_phase(u1: np.ndarray, u2: np.ndarray, tol=1e-8) -> bool:
    idx = np.unravel_index(np.argmax(np.abs(u1)), u1.shape)
    phase = u2[idx] / u1[idx]
    return np.allclose(u1 * phase, u2, atol=tol)


class PBCCompilerTests(unittest.TestCase):
    def assert_compiles_correctly(self, circuit, expected_magic_states=None, expected_simplified=None):
        raw = commute_cliffords_to_end(circuit)
        self.assertTrue(
            unitaries_equal_up_to_phase(Operator(circuit).data, Operator(program_to_circuit(raw)).data),
            "commuted program does not match the original circuit's unitary",
        )
        simplified = simplify_program(commute_cliffords_to_end(circuit))
        self.assertTrue(
            unitaries_equal_up_to_phase(Operator(circuit).data, Operator(program_to_circuit(simplified)).data),
            "simplified program does not match the original circuit's unitary",
        )
        if expected_magic_states is not None:
            self.assertEqual(raw.magic_state_count(), expected_magic_states)
        if expected_simplified is not None:
            self.assertEqual(simplified.magic_state_count(), expected_simplified)
        return raw, simplified

    def test_four_chained_t_gates_collapse_to_zero_magic_states(self):
        # T^4 = diag(1, e^{i*pi}) = Z exactly, a Clifford: PBC should recognize
        # the whole tail as free (0 magic states) once simplified.
        qc = QuantumCircuit(1)
        qc.x(0)
        for _ in range(4):
            qc.t(0)
        self.assert_compiles_correctly(qc, expected_magic_states=4, expected_simplified=0)

    def test_single_t_after_hadamard(self):
        qc = QuantumCircuit(1)
        qc.h(0)
        qc.t(0)
        self.assert_compiles_correctly(qc, expected_magic_states=1, expected_simplified=1)

    def test_two_qubit_entangled_circuit_with_two_t_gates(self):
        qc = QuantumCircuit(2)
        qc.h(0)
        qc.cx(0, 1)
        qc.t(1)
        qc.cx(0, 1)
        qc.t(0)
        self.assert_compiles_correctly(qc, expected_magic_states=2, expected_simplified=2)

    def test_interleaved_clifford_and_t_gates_simplify_further(self):
        # Two of the three T's end up as rotations about the same propagated
        # Pauli axis and merge into a Clifford angle, dropping 3 -> 1.
        qc = QuantumCircuit(2)
        qc.h(0)
        qc.t(0)
        qc.cx(0, 1)
        qc.tdg(1)
        qc.s(0)
        qc.t(1)
        qc.cx(0, 1)
        self.assert_compiles_correctly(qc, expected_magic_states=3, expected_simplified=1)

    def test_three_qubit_ghz_like_circuit_with_three_t_gates(self):
        qc = QuantumCircuit(3)
        qc.h(0)
        qc.cx(0, 1)
        qc.cx(1, 2)
        qc.t(2)
        qc.cx(1, 2)
        qc.cx(0, 1)
        qc.t(0)
        qc.h(2)
        qc.t(2)
        self.assert_compiles_correctly(qc, expected_magic_states=3, expected_simplified=3)

    def test_unsupported_gate_raises(self):
        qc = QuantumCircuit(1)
        qc.rx(0.3, 0)  # not in CLIFFORD_GATES or NONCLIFFORD_GATES
        with self.assertRaises(ValueError):
            commute_cliffords_to_end(qc)


if __name__ == "__main__":
    unittest.main()
