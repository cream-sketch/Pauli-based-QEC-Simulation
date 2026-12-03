import unittest

from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import DensityMatrix, Statevector, state_fidelity
from qiskit_aer import AerSimulator

from gate_noise import gate_infidelity_noise_model


def run_density_matrix(circuit: QuantumCircuit, noise_model=None) -> DensityMatrix:
    simulator = AerSimulator(method="density_matrix", noise_model=noise_model)
    compiled = transpile(circuit, simulator, optimization_level=0)
    compiled.save_density_matrix(list(range(circuit.num_qubits)), label="out")
    result = simulator.run(compiled, shots=1).result()
    return DensityMatrix(result.data(0)["out"])


class GateNoiseTests(unittest.TestCase):
    def test_zero_infidelity_matches_ideal(self):
        bell = QuantumCircuit(2)
        bell.h(0)
        bell.cx(0, 1)
        target = Statevector(bell)

        noiseless_model = gate_infidelity_noise_model(0.0, 0.0, 0.0)
        state = run_density_matrix(bell, noiseless_model)
        self.assertAlmostEqual(state_fidelity(target, state), 1.0, places=10)

    def test_fidelity_degrades_with_infidelity(self):
        bell = QuantumCircuit(2)
        bell.h(0)
        bell.cx(0, 1)
        target = Statevector(bell)

        low = run_density_matrix(bell, gate_infidelity_noise_model(1e-4))
        high = run_density_matrix(bell, gate_infidelity_noise_model(1e-2))

        f_low = state_fidelity(target, low)
        f_high = state_fidelity(target, high)
        self.assertLess(f_high, f_low)
        self.assertLess(f_high, 1.0)
        self.assertGreater(f_low, 1 - 1e-2)

    def test_rejects_invalid_probabilities(self):
        with self.assertRaises(ValueError):
            gate_infidelity_noise_model(1.5)
        with self.assertRaises(ValueError):
            gate_infidelity_noise_model(0.01, p2=-0.1)
        with self.assertRaises(ValueError):
            gate_infidelity_noise_model(0.01, p_meas=2.0)


if __name__ == "__main__":
    unittest.main()
