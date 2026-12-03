"""Trace each raw T through the uncompressed PBC program and the five-wire factory."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from qiskit import QuantumCircuit, qasm3
from qiskit.circuit import Barrier
from qiskit.quantum_info import Clifford
from pbc_compiler import commute_cliffords_to_end, simplify_program


def load_study():
    with ZipFile(Path(__file__).with_name("kingston_review_data.zip")) as archive:
        return json.loads(archive.read("study.json"))


def compile_stages(study):
    """Return the 15 full Pauli supports, then their restrictions in five-wire numbering."""
    encoder = QuantumCircuit(15)
    for control, target in study["encoder_cx"]:
        encoder.cx(control, target)
    factory = encoder.copy()
    factory.t(range(15))
    factory.compose(encoder.inverse(), inplace=True)
    program = simplify_program(commute_cliffords_to_end(factory))
    assert program.final_clifford == Clifford(QuantumCircuit(15))
    assert program.magic_state_count() == len(program.rotations) == 15

    full = []
    for pauli, angle in program.rotations:
        assert not pauli.x.any() and pauli.phase == 0 and np.isclose(angle, np.pi / 4)
        full.append(np.flatnonzero(pauli.z).tolist())

    # On the ten fixed |0> inputs, Z has eigenvalue +1 in every rotation.
    active = study["active_wires"]
    projected = [[i for i, wire in enumerate(active) if wire in axis] for axis in full]
    assert projected == study["projected_supports"]
    return full, projected


def verify_full_register(study, full):
    """Check each T-layer bit against its compiled parity on every 15-bit input."""
    words = np.arange(1 << 15, dtype=np.uint32)
    encoded = words.copy()
    for control, target in study["encoder_cx"]:
        encoded ^= ((encoded >> control) & 1) << target
    for column, axis in enumerate(full):
        parity = np.zeros_like(words)
        for wire in axis:
            parity ^= (words >> wire) & 1
        np.testing.assert_array_equal(parity, (encoded >> column) & 1)


def uncompressed_qasm(study, full):
    """Lower full-register Pauli rotations to injection gadgets and leave the output live."""
    active = study["active_wires"]
    checks = active[:-1]
    fixed = [wire for wire in range(15) if wire not in active]
    lines = [
        "OPENQASM 3.0;",
        'include "stdgates.inc";',
        "// Stage 2 of the Kingston 15-to-1 factory. Working wires q[0..14], reusable raw-state ancilla q[15].",
        "// Original numbering. A=q[0], B=q[1], C=q[3], D=q[7], L=q[14].",
        "// q[14] is the quantum output; accept when checks_x and checks_z are both zero.",
        "qubit[16] q;",
        "bit[15] injection;",
        "bit[4] checks_x;",
        "bit[10] checks_z;",
        "// The ten other working wires initialize in |0>.",
    ]
    for wire in active:
        lines.append(f"h q[{wire}];")
    for column, axis in enumerate(full):
        target = next(wire for wire in reversed(active) if wire in axis)
        parity_network = [
            f"cx q[{wire}], q[{target}];" for wire in axis if wire != target
        ]
        label = " ".join(f"Z[{wire}]" for wire in axis)
        lines += [
            "",
            f"// T location q[{column}]. Joint rotation exp(-i*pi*P/8), P = {label}.",
            *parity_network,
            "reset q[15];",
            "h q[15];",
            "t q[15];",
            f"cx q[{target}], q[15];",
            f"injection[{column}] = measure q[15];",
            f"if (injection[{column}]) {{ s q[{target}]; }}",
            *reversed(parity_network),
        ]
    lines += [
        "",
        "// Final compiler Clifford is the identity. Herald the factory and leave L available.",
    ]
    for i, wire in enumerate(checks):
        lines += [f"h q[{wire}];", f"checks_x[{i}] = measure q[{wire}];"]
    for i, wire in enumerate(fixed):
        lines.append(f"checks_z[{i}] = measure q[{wire}];")
    return "\n".join(lines) + "\n"


def inject(qc, q, a, bit):
    qc.reset(a)
    qc.h(a)
    qc.t(a)
    qc.cx(q, a)
    qc.measure(a, bit)
    with qc.if_test((qc.clbits[bit], 1)):
        qc.s(q)


def endpoint(study, after, projected):
    """Build the original or compressed benchmark, including its output analyzer."""
    checks_original = study["active_wires"][:-1]
    encoder = study["encoder_cx"]
    n = 5 if after else 15
    loops = 11 if after else 15
    out = n - 1
    qc = QuantumCircuit(n + 1, loops + n)
    qc.reset(range(n))
    checks = list(range(4)) if after else list(checks_original)
    qc.h(checks)
    qc.h(out)
    qc.append(Barrier(1, label="probe_in"), [out])
    if after:
        rotations = projected
        for support in rotations:
            if len(support) == 1:
                qc.t(support[0])
        for bit, support in enumerate(s for s in rotations if len(s) > 1):
            pivot = support[-1]
            for q in support[:-1]:
                qc.cx(q, pivot)
            inject(qc, pivot, n, bit)
            for q in reversed(support[:-1]):
                qc.cx(q, pivot)
    else:
        for a, b in encoder:
            qc.cx(a, b)
        for q in range(15):
            inject(qc, q, n, q)
        for a, b in reversed(encoder):
            qc.cx(a, b)
    for bit, q in enumerate(checks, loops):
        qc.h(q)
        qc.measure(q, bit)
    for bit, q in enumerate(
        (q for q in range(n) if q not in [*checks, out]), loops + 4
    ):
        qc.measure(q, bit)
    qc.append(Barrier(n + 1, label="herald"), list(range(n + 1)))
    qc.append(Barrier(1, label="probe_out"), [out])
    qc.t(out)
    qc.h(out)
    qc.measure(out, loops + n - 1)
    return qc


def export_all(destination, study, full, projected):
    destination.mkdir(parents=True, exist_ok=True)
    programs = {
        "before_logical.qasm": qasm3.dumps(endpoint(study, False, projected)),
        "uncompressed_pbc_15to1.qasm": uncompressed_qasm(study, full),
        "after_logical.qasm": qasm3.dumps(endpoint(study, True, projected)),
    }
    with ZipFile(Path(__file__).with_name("kingston_review_data.zip")) as archive:
        for name, program in programs.items():
            assert (
                program.rstrip() == archive.read("diagrams/" + name).decode().rstrip()
            )
            (destination / name).write_text(program, encoding="utf-8")
        figure = "kingston_distillation_circuits.pdf"
        (destination / figure).write_bytes(archive.read("diagrams/" + figure))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--qasm",
        type=Path,
        metavar="FILE",
        help="write the uncompressed injection circuit",
    )
    parser.add_argument(
        "--circuits",
        type=Path,
        metavar="DIR",
        help="export all three circuits and their diagram",
    )
    args = parser.parse_args()
    study = load_study()
    full, projected = compile_stages(study)
    verify_full_register(study, full)
    print("T location   Uncompressed Z factors            Compressed Z factors")
    for column, (before, after) in enumerate(zip(full, projected, strict=True)):
        original_labels = " ".join(f"q{wire}" for wire in before)
        active_labels = " ".join("ABCDL"[wire] for wire in after)
        print(f"q{column:<11} {original_labels:<32} {active_labels}")
    print("Verified all 32,768 input words and all 15 projected axes.")
    if args.circuits:
        export_all(args.circuits, study, full, projected)
    if args.qasm:
        args.qasm.write_text(uncompressed_qasm(study, full), encoding="utf-8")


if __name__ == "__main__":
    main()
