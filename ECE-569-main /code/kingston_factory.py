"""Assemble the physical or distance-three factory, including its herald and data-port probe."""

from itertools import product
import re
from kingston_noise import Kingston, FLAG, REF, load

AXES = "IXYZ"


def compact(lines):
    mapping = {}

    def rename(m):
        q = int(m[0])
        if q not in mapping:
            mapping[q] = len(mapping)
        return str(mapping[q])

    result = []
    for line in lines:
        gate, targets = line.split(" ", 1)
        out = [
            t if t.startswith("rec[") else re.sub(r"\d+", rename, t)
            for t in targets.split()
        ]
        result.append(gate + " " + " ".join(out))
    return "\n".join(result)


def physical_factory(name, bell):
    """Schedule archived native gates and add thermal idle noise and classical feedforward."""
    idles = True
    meta, ops = load(name)
    model = Kingston(noisy=True, twirl_thermal=True)
    inp = next(op.wires[0] for op in ops if op.name == "probe_in")
    out = next(op.wires[0] for op in ops if op.name == "probe_out")
    lines = []
    records = {}
    ready = {}
    clock = {}
    started = finished = False
    num_checks = 14 if name == "before" else 4
    anc_bits = 15 if name == "before" else 11
    for op in ops:
        if op.name == "herald":
            ready_time = max(
                ready[f"c[{k}]"] for k in range(anc_bits, anc_bits + num_checks)
            )
            start = max(ready_time, clock.get(out, 0.0))
            if idles and start > clock.get(out, 0.0) + 1e-15:
                lines.extend(model.thermal(out, start - clock.get(out, 0.0)))
            clock[out] = start
            continue
        if op.name == "probe_in":
            if bell:
                lines.extend([f"H {REF}", f"CX {REF} {inp}"])
            started = True
            continue
        if op.name == "probe_out":
            finished = True
            if bell:
                for a, b in list(product(AXES, repeat=2))[1:]:
                    targets = [
                        f"{axis}{q}" for axis, q in [(a, REF), (b, out)] if axis != "I"
                    ]
                    lines.append("EXP_VAL " + "*".join(targets))
            else:
                lines += [f"EXP_VAL {b}{out}" for b in "XYZ"]
            continue
        if finished:
            assert op.wires == (out,) and op.name in ("rz", "sx", "x", "measure"), op
            if bell:
                continue
        start = max(clock.get(q, 0.0) for q in op.wires)
        if op.name == "if_s":
            start = max(start, ready[op.parameter])
        skip = bell and not started and inp in op.wires
        if skip:
            assert op.wires == (inp,) and op.name in ("reset", "rz", "sx", "x")
        for q in op.wires:
            dt = start - clock.get(q, 0.0)
            if not skip and idles and dt > 1e-15 and op.name != "reset":
                lines.extend(model.thermal(q, dt))
            clock[q] = start + model.duration(op)
        if skip:
            continue
        if op.name == "if_s":
            q = op.wires[0]
            delta = records[op.parameter] - len(records)
            lines.extend(
                [
                    f"R {FLAG}",
                    f"CX rec[{delta}] {FLAG}",
                    f"T {q}",
                    f"T {FLAG}",
                    f"CX {q} {FLAG}",
                    f"T_DAG {FLAG}",
                    f"CX {q} {FLAG}",
                ]
            )
        else:
            lines.extend(model.native(op))
        if op.name == "measure":
            ready[op.parameter] = clock[op.wires[0]]
            records[op.parameter] = len(records)
    checks = [records[f"c[{k}]"] for k in range(anc_bits, anc_bits + num_checks)]
    return compact(lines), checks


def encoded_factory(study, name, bell):
    """Compose the decoded gate channels, independent twirled magic states, and reported readout."""
    gates = study["encoded_gate_counts"]
    resource = study["raw_logical_resource"]
    masks = study["projected_supports"]
    check_wires = study["active_wires"][:-1]
    after = name == "after"
    n = 5 if after else 15
    out = n - 1
    aux = n
    flag, ex, ez, ref = n + 1, n + 2, n + 3, n + 4
    lines = []

    def chance(g, label):
        return gates[g]["counts"][label] / gates[g]["shots"]

    def prep(q, basis):
        inv = "Z" if basis == "X" else "X"
        rate = gates["prep" + basis]["infidelity"]
        lines.extend(
            [f'R{basis if basis=="X" else ""} {q}', f"{inv}_ERROR({rate}) {q}"]
        )

    def magic(q):
        p = 1 - resource["fidelity"]
        lines.extend([f"RX {q}", f"T {q}", f"Z_ERROR({p}) {q}"])

    def cx(a, b):
        probs = [
            chance("CNOT", i + j) for i, j in product(AXES, repeat=2) if i + j != "II"
        ]
        lines.extend(
            [
                "PAULI_CHANNEL_2(" + ",".join(map(str, probs)) + f") {a} {b}",
                f"CX {a} {b}",
            ]
        )

    def measure(q, basis):
        p01, p10 = gates["meas" + basis]["assignment_errors_by_input"]
        lines.extend(
            [
                f'M{basis if basis=="X" else ""} {q}',
                f"READOUT_NOISE({p01},{p10}) rec[-1]",
            ]
        )

    def injection(q):
        magic(aux)
        cx(q, aux)
        measure(aux, "Z")
        lines.extend([f"R {flag}", f"CX rec[-1] {flag}", f"R {ex} {ez}"])
        # Sample an X/Z Pauli label on two classical flag wires. Conditional
        # S error is applied only on the branch that implements logical S.
        probs = {"XI": chance("S", "X"), "IX": chance("S", "Z"), "XX": chance("S", "Y")}
        par = [
            probs.get(a + b, 0.0) for a, b in product(AXES, repeat=2) if a + b != "II"
        ]
        lines.extend(
            [
                "PAULI_CHANNEL_2(" + ",".join(map(str, par)) + f") {ex} {ez}",
                f"CCX {flag} {ex} {q}",
                f"H {q}",
                f"CCX {flag} {ez} {q}",
                f"H {q}",
                f"T {flag}",
                f"T {q}",
                f"CX {q} {flag}",
                f"T_DAG {flag}",
                f"CX {q} {flag}",
            ]
        )

    if bell:
        lines.extend([f"H {ref}", f"CX {ref} {out}"])
    else:
        prep(out, "X")
    if after:
        for s in masks:
            if len(s) == 1:
                magic(s[0])
        for s in (s for s in masks if len(s) > 1):
            for q in s[:-1]:
                cx(q, s[-1])
            injection(s[-1])
            for q in reversed(s[:-1]):
                cx(q, s[-1])
        checks = list(range(4))
    else:
        for q in range(n - 1):
            prep(q, "X" if q in check_wires else "Z")
        enc = study["encoder_cx"]
        for a, b in enc:
            cx(a, b)
        for q in range(n):
            injection(q)
        for a, b in reversed(enc):
            cx(a, b)
        checks = list(check_wires)
    for q in checks:
        measure(q, "X")
    for q in range(n - 1):
        if q not in checks:
            measure(q, "Z")
    probes = list(product(AXES, repeat=2))[1:] if bell else [("I", b) for b in "XYZ"]
    for a, b in probes:
        lines.append(
            "EXP_VAL "
            + "*".join(f"{axis}{w}" for axis, w in [(a, ref), (b, out)] if axis != "I")
        )
    text = compact(lines)
    first_check = 11 if after else 15
    return text, list(range(first_check, first_check + n - 1))
