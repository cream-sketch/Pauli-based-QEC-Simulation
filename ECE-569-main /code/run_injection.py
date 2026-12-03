"""Run the single-T injection experiment from the course proposal."""

import argparse

from qiskit.quantum_info import Statevector, random_statevector

from t_injection import simulate_injection, verify_ideal_injection


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--p-raw", type=float, nargs="+", default=[0.0, 0.01],
        help="Ancilla Z-error probabilities to simulate (default: 0 0.01).",
    )
    parser.add_argument(
        "--ibm-noise", action="store_true",
        help="Also simulate with the saved IBM Manila calibration snapshot.",
    )
    args = parser.parse_args()
    if any(not 0 <= probability <= 1 for probability in args.p_raw):
        parser.error("--p-raw values must lie between 0 and 1")

    backend = None
    if args.ibm_noise:
        from qiskit_ibm_runtime.fake_provider import FakeManilaV2

        backend = FakeManilaV2()

    inputs = {label: Statevector.from_label(label) for label in ("0", "1", "+", "-")}
    inputs["random 1"] = random_statevector(2, seed=10)
    inputs["random 2"] = random_statevector(2, seed=11)

    print("Ideal injection branch fidelity")
    print(f"{'Input':<10} {'m=0':>12} {'m=1':>12}")
    for label, state in inputs.items():
        fidelities = verify_ideal_injection(state)
        print(f"{label:<10} {fidelities[0]:12.8f} {fidelities[1]:12.8f}")

    print("\nAer density-matrix output infidelity (1 - F)")
    header = f"{'Input':<10} {'p_raw':>12} {'Ancilla only':>14}"
    if backend is not None:
        header += f" {'+ IBM Manila':>14}"
    print(header)
    for probability in args.p_raw:
        for label, state in inputs.items():
            result = simulate_injection(state, p_raw=probability)
            row = f"{label:<10} {probability:12.4g} {1 - result.fidelity:14.6g}"
            if backend is not None:
                result = simulate_injection(state, p_raw=probability, backend=backend)
                row += f" {1 - result.fidelity:14.6g}"
            print(row)


if __name__ == "__main__":
    main()
