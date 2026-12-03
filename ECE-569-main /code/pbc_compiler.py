"""A general Pauli-based-computation (PBC) compiler pass.

Input: any Clifford+T QuantumCircuit (single-qubit T/Tdg plus Clifford
gates from CLIFFORD_GATES). Output: an equivalent program

    R_{P_1}(theta_1) ; ... ; R_{P_m}(theta_m) ; U_final

where each R_{P_i}(theta_i) = exp(-i theta_i P_i / 2) rotates about a
(possibly multi-qubit) Pauli word with theta_i = +-pi/4 for every gate
that came from a T/Tdg, and U_final is a single Clifford absorbing every
Clifford gate in the original circuit. This is "commute all Cliffords to
the end of the circuit", i.e. PBC: the rotations are the only places a
magic state is consumed.

Algorithm (Heisenberg propagation). Walk the circuit in time order,
keeping a running Clifford U ("everything Clifford seen so far", in
original relative order):
  - Clifford gate g: U := U.compose(g) (g applied after U's gates).
  - T/Tdg on qubit q: record a rotation about P = U^dagger Z_q U (Z_q
    propagated backward through everything already placed); U itself is
    untouched, since a T/Tdg is not Clifford and cannot be folded in.
Identity used: C . R_P(theta) = R_{C^dagger P C}(theta) . C -- pulling a
Clifford from before a rotation to after it conjugates the Pauli by
C^dagger, matching qiskit's Pauli.evolve(frame='h') (P' = C^dagger P C).

simplify_program() then merges adjacent rotations about the same Pauli
axis and folds any merged rotation whose angle is a multiple of pi/2 (a
Clifford angle) back into the final Clifford, re-propagating every later
rotation past it. This is what actually removes magic states, e.g. four
chained T's about the same propagated Pauli merge into one rotation of
angle pi = that Pauli gate itself (Clifford), costing 0 magic states
instead of 4.

Every claim above is checked, not assumed: run test_pbc_compiler.py,
which reconstructs each compiled program's unitary (via a literal
basis-change + CNOT-ladder + Rz realization of each rotation, not an
injection gadget) and compares it to the original circuit's unitary.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Clifford, Pauli

CLIFFORD_GATES = {"h", "s", "sdg", "x", "y", "z", "cx", "cz", "swap", "sx", "sxdg", "id"}
NONCLIFFORD_GATES = {"t", "tdg"}


@dataclass
class PBCProgram:
    """A sequence of Pauli rotations (magic-state consumptions) followed
    by one Clifford that absorbs everything Clifford in the original
    circuit."""

    num_qubits: int
    rotations: list[tuple[Pauli, float]] = field(default_factory=list)
    final_clifford: Clifford = None

    def magic_state_count(self) -> int:
        return sum(1 for _, angle in self.rotations if abs((abs(angle) % np.pi) - np.pi / 4) < 1e-7)

    def describe(self) -> str:
        lines = [f"PBC program on {self.num_qubits} qubit(s):"]
        for i, (pauli, angle) in enumerate(self.rotations, 1):
            kind = "T-type, needs 1 magic state" if abs((abs(angle) % np.pi) - np.pi / 4) < 1e-7 else "non-T rotation"
            lines.append(f"  R_{i}: exp(-i*{angle:+.4f}*{pauli.to_label()}/2)  [{kind}]")
        lines.append(f"  then one combined Clifford U_final:\n{self.final_clifford}")
        lines.append(f"  -> total magic states required: {self.magic_state_count()}")
        return "\n".join(lines)


def commute_cliffords_to_end(circuit: QuantumCircuit) -> PBCProgram:
    """Compile `circuit` into a PBCProgram by Heisenberg-propagating every
    T/Tdg's Pauli backward through the Cliffords seen so far."""
    n = circuit.num_qubits
    prog = PBCProgram(num_qubits=n)
    running = Clifford(QuantumCircuit(n))  # identity

    for instruction in circuit.data:
        name = instruction.operation.name
        qargs = [circuit.find_bit(q).index for q in instruction.qubits]

        if name in NONCLIFFORD_GATES:
            if len(qargs) != 1:
                raise ValueError(f"only single-qubit T/Tdg are supported, got {name} on {qargs}")
            q = qargs[0]
            z_label = ["I"] * n
            z_label[n - 1 - q] = "Z"  # Qiskit Pauli labels are big-endian over little-endian qubits
            z_pauli = Pauli("".join(z_label))
            propagated = z_pauli.evolve(running, frame="h")  # U^dagger Z_q U
            angle = np.pi / 4 if name == "t" else -np.pi / 4
            prog.rotations.append((propagated, angle))
        elif name in CLIFFORD_GATES:
            gate_circuit = QuantumCircuit(n)
            getattr(gate_circuit, name)(*qargs)
            running = running.compose(Clifford(gate_circuit))
        else:
            raise ValueError(f"unsupported gate: {name}")

    prog.final_clifford = running
    return prog


def pauli_rotation_circuit(pauli: Pauli, angle: float, num_qubits: int) -> QuantumCircuit:
    """exp(-i*angle*P/2) via basis change + CNOT ladder + Rz. P's overall
    sign only flips the rotation's direction, folded into `angle`."""
    qc = QuantumCircuit(num_qubits)
    label = pauli.to_label()
    sign = -1.0 if label.startswith("-") else 1.0
    letters = (label[1:] if label.startswith("-") else label)[::-1]  # index 0 <-> qubit 0
    active = [i for i, p in enumerate(letters) if p != "I"]
    if not active:
        return qc  # identity Pauli: a global phase, irrelevant to fidelity/unitary-up-to-phase checks
    for i in active:
        if letters[i] == "X":
            qc.h(i)
        elif letters[i] == "Y":
            qc.sdg(i)
            qc.h(i)
    anchor = active[-1]
    for i in active[:-1]:
        qc.cx(i, anchor)
    qc.rz(sign * angle, anchor)
    for i in reversed(active[:-1]):
        qc.cx(i, anchor)
    for i in active:
        if letters[i] == "X":
            qc.h(i)
        elif letters[i] == "Y":
            qc.h(i)
            qc.s(i)
    return qc


def program_to_circuit(prog: PBCProgram) -> QuantumCircuit:
    """Render a PBCProgram back to an equivalent QuantumCircuit (for
    verification; a physical PPM/injection-based realization is a
    separate, lower-level concern from this compiler pass)."""
    qc = QuantumCircuit(prog.num_qubits)
    for pauli, angle in prog.rotations:
        qc.compose(pauli_rotation_circuit(pauli, angle, prog.num_qubits), inplace=True)
    qc.compose(prog.final_clifford.to_circuit(), inplace=True)
    return qc


def simplify_program(prog: PBCProgram) -> PBCProgram:
    """Merge adjacent rotations about the same Pauli axis; fold any merged
    rotation whose combined angle is a Clifford angle (multiple of pi/2)
    into the final Clifford, re-propagating every later rotation past it.
    This is what removes magic states that algebraically cancel."""
    rotations = list(prog.rotations)
    final = prog.final_clifford
    n = prog.num_qubits

    changed = True
    while changed:
        changed = False
        i = 0
        while i < len(rotations) - 1:
            p1, a1 = rotations[i]
            p2, a2 = rotations[i + 1]
            l1, l2 = p1.to_label(), p2.to_label()
            base1 = l1[1:] if l1.startswith("-") else l1
            base2 = l2[1:] if l2.startswith("-") else l2
            if base1 != base2:
                i += 1
                continue
            sign1 = -1.0 if l1.startswith("-") else 1.0
            sign2 = -1.0 if l2.startswith("-") else 1.0
            combined = sign1 * a1 + sign2 * a2  # rotation about Pauli(base1), sign=+1
            k = combined / (np.pi / 2)
            if abs(k - round(k)) > 1e-7:
                # Not yet a Clifford angle; still merge so later merges can combine further.
                rotations[i:i + 2] = [(Pauli(base1), combined)]
                changed = True
                break
            gate_circuit = pauli_rotation_circuit(Pauli(base1), combined, n)
            gate_clifford = Clifford(gate_circuit)
            del rotations[i:i + 2]
            for j in range(i, len(rotations)):
                pj, aj = rotations[j]
                rotations[j] = (pj.evolve(gate_clifford, frame="h"), aj)
            final = gate_clifford.compose(final)
            changed = True
            break
        pruned = []
        for p, a in rotations:
            if abs(a % (4 * np.pi)) < 1e-9 or abs(a % (4 * np.pi) - 4 * np.pi) < 1e-9:
                changed = True
                continue
            pruned.append((p, a))
        rotations = pruned

    prog.rotations = rotations
    prog.final_clifford = final
    return prog
