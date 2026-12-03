import unittest

import numpy as np
from qiskit_ibm_runtime.fake_provider import FakeManilaV2

from t_injection import simulate_injection, verify_ideal_injection


class TInjectionTests(unittest.TestCase):
    def test_ideal_injection_matches_direct_t_in_both_branches(self):
        rng = np.random.default_rng(569)
        states = {
            "zero": (1, 0),
            "one": (0, 1),
            "plus": np.array([1, 1]) / np.sqrt(2),
            "minus": np.array([1, -1]) / np.sqrt(2),
        }
        for index in range(4):
            vector = rng.normal(size=2) + 1j * rng.normal(size=2)
            states[f"random-{index}"] = vector / np.linalg.norm(vector)

        for name, state in states.items():
            with self.subTest(state=name):
                fidelities = verify_ideal_injection(state)
                self.assertEqual(set(fidelities), {0, 1})
                for outcome, fidelity in fidelities.items():
                    with self.subTest(outcome=outcome):
                        self.assertAlmostEqual(fidelity, 1.0, places=12)

    def test_phase_flip_in_ancilla_transfers_to_data_in_both_branches(self):
        plus = np.array([1, 1]) / np.sqrt(2)
        target = np.array([1, np.exp(1j * np.pi / 4)]) / np.sqrt(2)
        phase_flipped_target = target * [1, -1]
        shots = 512

        for p_raw in (0.0, 0.125):
            with self.subTest(p_raw=p_raw):
                result = simulate_injection(plus, p_raw=p_raw, shots=shots, seed=569)
                expected = (1 - p_raw) * np.outer(target, target.conj())
                expected += p_raw * np.outer(phase_flipped_target, phase_flipped_target.conj())

                self.assertEqual(set(result.branch_states), {0, 1})
                self.assertEqual(sum(result.branch_counts.values()), shots)
                np.testing.assert_allclose(result.output_state.data, expected, atol=1e-12)
                self.assertAlmostEqual(result.fidelity, 1 - p_raw, places=12)

                for outcome, state in result.branch_states.items():
                    with self.subTest(outcome=outcome):
                        np.testing.assert_allclose(state.data, expected, atol=1e-12)
                        self.assertAlmostEqual(result.branch_fidelities[outcome], 1 - p_raw, places=12)
                        self.assertAlmostEqual(result.branch_counts[outcome] / shots, 0.5, delta=0.1)

    def test_phase_flip_does_not_change_computational_basis_state(self):
        result = simulate_injection((1, 0), p_raw=0.125, shots=512, seed=569)

        np.testing.assert_allclose(result.output_state.data, [[1, 0], [0, 0]], atol=1e-12)
        self.assertAlmostEqual(result.fidelity, 1.0, places=12)

    def test_ibm_snapshot_adds_device_noise_with_ideal_resource_state(self):
        plus = np.array([1, 1]) / np.sqrt(2)
        shots = 512
        result = simulate_injection(plus, backend=FakeManilaV2(), shots=shots, seed=569)

        self.assertEqual(set(result.branch_counts), {0, 1})
        self.assertEqual(sum(result.branch_counts.values()), shots)
        self.assertGreater(result.branch_counts[0], 0)
        self.assertGreater(result.branch_counts[1], 0)
        self.assertGreater(result.fidelity, 0.5)
        self.assertLess(result.fidelity, 1 - 1e-6)


if __name__ == "__main__":
    unittest.main()
