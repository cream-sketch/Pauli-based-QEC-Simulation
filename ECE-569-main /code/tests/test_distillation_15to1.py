import unittest

import numpy as np
import stim
from qiskit.quantum_info import Statevector, random_statevector

from distillation_15to1 import (
    build_code,
    build_encoding_circuit,
    build_full_protocol_circuit,
    distillation_threshold,
    output_error_bk,
    pbc_compile_full_protocol_circuit,
)
from pbc_compiler import commute_cliffords_to_end, program_to_circuit, simplify_program


def _statevectors_equal_up_to_phase(sv1: Statevector, sv2: Statevector, tol=1e-8) -> bool:
    idx = int(np.argmax(np.abs(sv1.data)))
    phase = sv2.data[idx] / sv1.data[idx]
    return np.allclose(sv1.data * phase, sv2.data, atol=tol)


class Distillation15To1Tests(unittest.TestCase):
    def test_x_and_z_checks_pairwise_commute(self):
        x_checks, z_checks, *_ = build_code()
        for xs in x_checks:
            for zs in z_checks:
                with self.subTest(x=xs, z=zs):
                    self.assertEqual(len(set(xs) & set(zs)) % 2, 0, "CSS checks must overlap evenly")

    def test_logical_operators_commute_with_stabilizers_and_anticommute(self):
        _, _, x_stabilizers, z_stabilizers, x_bar, z_bar = build_code()
        for s in z_stabilizers:
            with self.subTest(stabilizer=s):
                self.assertTrue(x_bar.commutes(s))
        for s in x_stabilizers:
            with self.subTest(stabilizer=s):
                self.assertTrue(z_bar.commutes(s))
        self.assertFalse(x_bar.commutes(z_bar))

    def test_encoding_circuit_prepares_the_specified_stabilizer_state(self):
        _, _, _, z_stabilizers, x_bar, _ = build_code()
        sim = stim.TableauSimulator()
        sim.do_circuit(build_encoding_circuit())
        for stabilizer in z_stabilizers + [x_bar]:
            with self.subTest(stabilizer=stabilizer):
                self.assertEqual(sim.peek_observable_expectation(stabilizer), 1)

    def test_output_error_matches_35_p_cubed_at_small_p(self):
        for p in (1e-4, 1e-3):
            with self.subTest(p=p):
                _, p_out = output_error_bk(p)
                self.assertAlmostEqual(p_out / (35 * p ** 3), 1.0, places=2)

    def test_output_error_improves_acceptance_shrinks_as_p_grows(self):
        p_accept_small, p_out_small = output_error_bk(1e-3)
        p_accept_large, p_out_large = output_error_bk(1e-1)
        self.assertLess(p_out_small, p_out_large)
        self.assertGreater(p_accept_small, p_accept_large)

    def test_distillation_threshold_matches_published_value(self):
        self.assertAlmostEqual(distillation_threshold(), 0.1415, places=3)

    def test_pbc_compiling_full_protocol_circuit_cannot_reduce_magic_states(self):
        raw_count, simplified_count = pbc_compile_full_protocol_circuit()
        self.assertEqual(raw_count, 15)
        self.assertEqual(simplified_count, 15)

    def test_pbc_compiled_full_protocol_circuit_matches_original(self):
        # 15 qubits is too large for a dense 2**15 x 2**15 unitary comparison
        # (as done for small circuits in test_pbc_compiler.py), so correctness
        # here is checked via statevector agreement on random input states.
        circuit = build_full_protocol_circuit()
        raw_circuit = program_to_circuit(commute_cliffords_to_end(circuit))
        simplified_circuit = program_to_circuit(simplify_program(commute_cliffords_to_end(circuit)))
        for seed in range(3):
            with self.subTest(seed=seed):
                psi_in = random_statevector(2 ** 15, seed=seed)
                sv_original = psi_in.evolve(circuit)
                self.assertTrue(_statevectors_equal_up_to_phase(sv_original, psi_in.evolve(raw_circuit)))
                self.assertTrue(
                    _statevectors_equal_up_to_phase(sv_original, psi_in.evolve(simplified_circuit))
                )


if __name__ == "__main__":
    unittest.main()
