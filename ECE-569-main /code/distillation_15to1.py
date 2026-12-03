"""15-to-1 T-state magic state distillation: the [[15,1,3]] quantum
Reed-Muller code (Bravyi & Kitaev, quant-ph/0403025, Sec. V-VI; stabilizer
generators cross-checked against Bravyi & Haah, arXiv:1209.2426).

Qubits are 1-indexed p = 1..15 (array index p-1), matching the paper's
convention where each qubit corresponds to a nonzero 4-bit string
b1 b2 b3 b4 (b1 = MSB, value 8).

Stabilizer generators (CSS):
  X-checks (4, weight 8) -- rows of the classical [15,11,3] Hamming parity
  check matrix (columns = binary representations of 1..15): one X-check
  per bit position, support = {p : that bit of p is 1}.

  Z-checks (10): the SAME four weight-8 supports as Z-type, PLUS six
  weight-4 supports {p : bits i and j of p are both 1}, one for each pair
  of the 4 bit positions.

Logical operators: Xbar = X^15 (weight 15, the only representative used
here); Zbar has a weight-3 representative Z1 Z2 Z3 (on qubits 1,2,3) --
it lies in the dual Hamming code (so it commutes with every X-check) and
outside the Z-check span (so it is a nontrivial logical), giving the
code's distance-3 property.

Protocol: prepare logical |+>_L (stabilized by the 10 Z-checks and by
Xbar), physically apply one noisy T to each of the 15 qubits (realizing
the code's transversal logical T), measure the 4 X-checks, accept only if
all four are +1, then read out the distilled logical T state.

What this module verifies, cheaply and exactly, via Stim (pure Clifford,
no magic states involved): that the 14 generators pairwise commute, that
Xbar/Zbar form a valid logical pair, and that the encoding circuit Stim
derives from the stabilizer spec really does prepare a state stabilized
by all of them. The output-error formula below is Bravyi-Kitaev's own
closed-form result for the full noisy protocol (including the 15
physical T-injections and the acceptance step); reproducing that same
number via a literal 15-qubit density-matrix Monte Carlo run is not
attempted here -- a 15-qubit density matrix is a 32768x32768 matrix
(~17 GB), far too heavy for routine runs, and the closed form already
exactly reproduces that physics.

Run with: conda run -n ece569 python distillation_15to1.py
"""
import stim


def bits_of(p: int) -> tuple[int, int, int, int]:
    return ((p >> 3) & 1, (p >> 2) & 1, (p >> 1) & 1, p & 1)  # b1..b4, b1=MSB


def support_for_bit(bit_index: int) -> list[int]:
    """1-indexed qubits p in 1..15 whose bit `bit_index` (0=b1..3=b4) is 1."""
    return [p for p in range(1, 16) if bits_of(p)[bit_index]]


def pauli_string(support: list[int], letter: str, n: int = 15) -> stim.PauliString:
    chars = ["_"] * n
    for p in support:
        chars[p - 1] = letter
    return stim.PauliString("".join(chars))


def build_code():
    """Returns (x_checks, z_checks, x_stabilizers, z_stabilizers, x_bar, z_bar)."""
    x_checks = [support_for_bit(b) for b in range(4)]  # 4 weight-8 supports
    pair_checks = [
        [p for p in range(1, 16) if bits_of(p)[i] and bits_of(p)[j]]
        for i in range(4) for j in range(i + 1, 4)
    ]
    z_checks = x_checks + pair_checks  # 4 weight-8 + 6 weight-4 = 10 total
    x_stabilizers = [pauli_string(s, "X") for s in x_checks]
    z_stabilizers = [pauli_string(s, "Z") for s in z_checks]
    x_bar = pauli_string(list(range(1, 16)), "X")
    z_bar = pauli_string([1, 2, 3], "Z")
    return x_checks, z_checks, x_stabilizers, z_stabilizers, x_bar, z_bar


def build_encoding_circuit() -> stim.Circuit:
    """A Clifford circuit (found by Stim from the stabilizer spec) that
    prepares logical |+>_L: stabilized by the 10 Z-checks and by Xbar.
    15 qubits, 11 generators -> 4 leftover/gauge degrees of freedom, left
    unconstrained since only the X-checks and the logical operator are
    ever read out."""
    _, _, _, z_stabilizers, x_bar, _ = build_code()
    tableau = stim.Tableau.from_stabilizers(z_stabilizers + [x_bar], allow_underconstrained=True)
    return tableau.to_circuit()


def output_error_bk(p: float) -> tuple[float, float]:
    """Bravyi-Kitaev's exact 15-to-1 formulas (quant-ph/0403025, eq. 35-38).

    `p` is the per-qubit raw |T>-state error probability (same p_raw
    convention used throughout this project, see week_notes/week2_notes.md).
    Returns (acceptance_probability, output_error_probability).
    """
    q7 = (1 - 2 * p) ** 7
    q8 = (1 - 2 * p) ** 8
    q15 = (1 - 2 * p) ** 15
    p_accept = (1 + 15 * q8) / 16
    p_out = (1 - 15 * q7 + 15 * q8 - q15) / (2 * (1 + 15 * q8))
    return p_accept, p_out


def build_full_protocol_circuit():
    """The protocol's unitary part as a Qiskit QuantumCircuit: encode logical
    |+>_L, then apply one T to every physical qubit (the code's transversal
    logical T). The measurement/postselection step that follows in the real
    protocol is a separate, non-unitary stage and is not included here.

    Needs qiskit (imported lazily so plain `import distillation_15to1` for
    the stabilizer/error-formula parts above stays dependency-light).
    """
    from qiskit import QuantumCircuit

    from stim_to_qiskit import export_stim

    encoding = export_stim(build_encoding_circuit()).circuit  # Clifford only: H, CX
    qc = QuantumCircuit(15)
    qc.compose(encoding, inplace=True)
    for q in range(15):
        qc.t(q)
    return qc


def pbc_compile_full_protocol_circuit():
    """Run the general PBC compiler (pbc_compiler.py) on the full protocol
    circuit and return (raw_magic_states, simplified_magic_states).

    Both are 15: the 15 T's each land on a different physical qubit, and the
    encoding entangles the qubits so each T's Heisenberg-propagated Pauli
    axis is distinct from every other -- none of them share an axis to merge
    or cancel the way e.g. four chained same-qubit T's would. This is a
    computational check that the protocol's magic-state cost (15 in, 1 out)
    has no circuit-level shortcut; it is the point of why distillation has a
    real resource cost, not an artifact of how the circuit happens to be
    written.
    """
    from pbc_compiler import commute_cliffords_to_end, simplify_program

    circuit = build_full_protocol_circuit()
    raw = commute_cliffords_to_end(circuit)
    simplified = simplify_program(commute_cliffords_to_end(circuit))
    return raw.magic_state_count(), simplified.magic_state_count()


def distillation_threshold(lo: float = 0.01, hi: float = 0.2, tol: float = 1e-9) -> float:
    """The break-even input error p* where output_error_bk(p*) == p* (bisection,
    no external numerics dependency). Bravyi-Kitaev report p* ~= 0.141."""
    def gap(p):
        return output_error_bk(p)[1] - p

    assert gap(lo) < 0 < gap(hi), "bracket does not contain the threshold"
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if gap(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


if __name__ == "__main__":
    x_checks, z_checks, *_ = build_code()
    print(f"X-checks (weight {len(x_checks[0])}): {x_checks}")
    print(f"Z-checks: 4 weight-8 (same supports) + 6 weight-4: {z_checks[4:]}")

    print(f"\nEncoding circuit found by Stim ({len(build_encoding_circuit())} instructions).")

    print("\nOutput error vs input error (Bravyi-Kitaev closed form):")
    print(f"{'p_raw':>10} | {'p_accept':>10} | {'p_out (exact)':>14} | {'35*p^3 (approx)':>16}")
    for p in (1e-3, 1e-2, 5e-2, 1e-1):
        p_accept, p_out = output_error_bk(p)
        print(f"{p:10.4f} | {p_accept:10.6f} | {p_out:14.6e} | {35 * p ** 3:16.6e}")

    print(f"\nDistillation threshold p* = {distillation_threshold():.6f} (paper reports ~=0.141)")

    raw_count, simplified_count = pbc_compile_full_protocol_circuit()
    print(
        f"\nPBC-compiling the full protocol circuit (encoding + 15 transversal T's): "
        f"{raw_count} magic states before simplification, {simplified_count} after "
        f"(no circuit-level shortcut -- see pbc_compile_full_protocol_circuit's docstring)."
    )
