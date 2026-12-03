"""Ordinary Stim sampling of LightStim-generated Clifford gate noise on encoded states."""

from collections import Counter
from itertools import combinations, product
import argparse
import json
from pathlib import Path
from scipy.stats import binomtest
import numpy as np
import stim
from kingston_noise import load, Kingston

SPECS = [
    ("X", (0, 1, 3, 4)),
    ("X", (2, 5)),
    ("X", (3, 6)),
    ("X", (4, 5, 7, 8)),
    ("Z", (0, 1)),
    ("Z", (1, 2, 4, 5)),
    ("Z", (3, 4, 6, 7)),
    ("Z", (7, 8)),
]
LX = (3, 4, 5)
LZ = (1, 4, 7)


def pauli(n, parts):
    p = stim.PauliString(n)
    for axis, indices in parts:
        for i in indices:
            p[i] = axis
    return p


def stabilizers(n, sites):
    return [pauli(n, [(axis, [sites[i] for i in inds])]) for axis, inds in SPECS]


def state_circuit(k, bell=False, basis="X", sign=0):
    n = 9 * k + k * int(bell)
    gens = []
    for b in range(k):
        sites = list(range(9 * b, 9 * b + 9))
        gens += stabilizers(n, sites)
        if bell:
            for axis, logical in [("X", LX), ("Z", LZ)]:
                gens.append(
                    pauli(n, [(axis, [sites[i] for i in logical] + [9 * k + b])])
                )
        else:
            p = pauli(n, [(basis, [sites[i] for i in (LX if basis == "X" else LZ)])])
            gens.append(-p if sign else p)
    return stim.Tableau.from_stabilizers(gens).to_circuit()


def ci(n, k):
    return binomtest(k, n).proportion_ci()


def mapped_state(circuit, mapping):
    result = stim.Circuit()
    for op in circuit:
        result.append(
            op.name, [mapping[t.value] for t in op.targets_copy()], op.gate_args_copy()
        )
    return result


def stab_text(lines):
    text = []
    readout = []
    for line in lines:
        gate, targets = line.split(" ", 1)
        if gate.startswith("R_Z("):
            k = float(gate[4:-1]) * 2
            assert abs(k - round(k)) < 1e-7
            rot = ["I", "S", "Z", "S_DAG"][round(k) % 4]
            text.append(rot + " " + targets)
        elif gate.startswith("READOUT_NOISE("):
            readout.append(
                list(map(float, gate[len("READOUT_NOISE(") : -1].split(",")))
            )
        else:
            text.append(line)
    return stim.Circuit("\n".join(text)), readout


def measurements(sites, bell, block, basis):
    out = []
    for p, s in SPECS:
        out.append("*".join(p + str(sites[q]) for q in s))
    for a, logical in [("X", LX), ("Z", LZ)]:
        if not bell and a != basis:
            continue
        term = [a + str(sites[q]) for q in logical]
        if bell:
            term.append(a + str(170 + block))
        out.append("*".join(term))
    return stim.Circuit("MPP " + " ".join(out))


def output_bell_tests(g, final, k):
    # Recover each OUTPUT patch. Probe the Bell correlations obtained by
    # conjugating the input X/Z generators through the target logical gate.
    blocks = [final[i * 9 : i * 9 + 9] for i in range(k)]
    if g == "H":
        rotated = [None] * 9
        for i, q in enumerate(blocks[0]):
            rotated[3 * (i % 3) + 2 - i // 3] = q
        blocks = [rotated]
    products = []
    for block in blocks:
        for axis, support in SPECS:
            products.append("*".join(axis + str(block[i]) for i in support))
    if g == "CNOT":
        words = ["XX", "ZI", "IX", "ZZ"]
    elif g == "H":
        words = ["Z", "X"]
    elif g == "S":
        words = ["Y", "Z"]
    else:
        words = ["X", "Z"]
    for j, word in enumerate(words):
        factors = [("X" if j % 2 == 0 else "Z") + str(170 + j // 2)]
        for block, axis in zip(blocks, word):
            for i, q in enumerate(block):
                x = axis in "XY" and i in LX
                z = axis in "ZY" and i in LZ
                if x or z:
                    factors.append(("Y" if x and z else "X" if x else "Z") + str(q))
        products.append("*".join(factors))
    return stim.Circuit("MPP " + " ".join(products)), words


def corrections():
    # Deterministic minimum physical Pauli weight for each of the 256 syndromes.
    table = {}
    for w in range(10):
        for qs in combinations(range(9), w):
            for ps in product("XYZ", repeat=w):
                e = dict(zip(qs, ps))
                syn = sum(
                    (sum(i in e and e[i] != axis for i in s) % 2) << j
                    for j, (axis, s) in enumerate(SPECS)
                )
                lx = sum(e.get(i, "I") in "YZ" for i in LX) % 2
                lz = sum(e.get(i, "I") in "XY" for i in LZ) % 2
                table.setdefault(syn, (lx, lz))
        if len(table) == 256:
            break
    return np.array([table[i] for i in range(256)], dtype=bool)


def clock(ops, model):
    ends = {}
    for op in ops:
        t = max(ends.get(q, 0.0) for q in op.wires) + model.duration(op)
        for q in op.wires:
            ends[q] = t
    return ends


def sample_gate(g, shots=1000000, seed=569, ideal=False):
    idle = g == "idle"
    meta, ops = load("patch_" + ("H" if idle else g), suffix="")
    if idle:
        ops = []
    model = Kingston(noisy=not ideal, twirl_thermal=True)
    k = 2 if g == "CNOT" else 1
    is_meas = g.startswith("meas")
    is_prep = g.startswith("prep")
    is_gate = not is_prep and not is_meas
    basis = g[-1] if not is_gate else None
    init, final = meta["initial"], meta["final"]
    if idle:
        final = init
    lines, records = model.compile(ops, idles=True)
    ends = clock(ops, model)
    duration = 2.18e-6 if idle else max(ends.values())
    if not is_meas:
        for q in final:
            dt = duration - ends.get(q, 0.0)
            if dt > 1e-15:
                lines += model.thermal(q, dt)
    body, asym = stab_text(lines)
    table = corrections()
    counts = Counter()
    assigned_wrong = [0, 0]
    accepted = post_error = 0
    rng = np.random.default_rng(seed)
    for sign in (range(2) if is_meas else [0]):
        circuit = stim.Circuit()
        if not is_prep:
            circuit += mapped_state(
                state_circuit(k, bell=is_gate, basis=basis or "X", sign=sign),
                init + [170 + i for i in range(k)],
            )
        circuit += body
        if is_gate:
            bell_tests, words = output_bell_tests(g, final, k)
            circuit += bell_tests
        elif not is_meas:
            for i in range(k):
                s = final[9 * i : 9 * i + 9]
                circuit += measurements(s, False, i, basis)
        mshots = (shots // 2 + (shots % 2 if sign else 0)) if is_meas else shots
        sampler = circuit.compile_sampler(seed=seed + sign)
        for off in range(0, mshots, 50000):
            a = sampler.sample(min(50000, mshots - off))
            if is_meas:
                for col, (p01, p10) in enumerate(asym):
                    a[:, col] ^= rng.random(len(a)) < np.where(a[:, col], p10, p01)
                obs = a[:, [records[f"c[{i}]"] for i in range(9)]]
                syndrome = np.zeros((len(a), 8), bool)
                for j, (axis, s) in enumerate(SPECS):
                    if axis == basis:
                        syndrome[:, j] = np.logical_xor.reduce(obs[:, s], axis=1)
                col = 0 if basis == "X" else 1
                parity = (
                    np.logical_xor.reduce(obs[:, LX if col == 0 else LZ], axis=1) ^ sign
                )
                index = syndrome @ (2 ** np.arange(8))
                wrong = parity ^ table[index, col]
                counts["wrong"] += int(wrong.sum())
                assigned_wrong[sign] += int(wrong.sum())
                accepted += int((index == 0).sum())
                post_error += int((parity & (index == 0)).sum())
            elif is_prep:
                index = a[:, :8] @ (2 ** np.arange(8))
                wrong = a[:, 8] ^ table[index, int(basis == "Z")]
                counts["wrong"] += int(wrong.sum())
                accepted += int((index == 0).sum())
                post_error += int((a[:, 8] & (index == 0)).sum())
            else:
                code = np.zeros(len(a), int)
                keep = np.ones(len(a), bool)
                recovered = []
                for b in range(k):
                    index = a[:, 8 * b : 8 * b + 8] @ (2 ** np.arange(8))
                    recovered.append(table[index])
                    keep &= index == 0
                flags = a[:, 8 * k :].copy()
                for j, word in enumerate(words):
                    for b, axis in enumerate(word):
                        if axis in "XY":
                            flags[:, j] ^= recovered[b][:, 0]
                        if axis in "ZY":
                            flags[:, j] ^= recovered[b][:, 1]
                for b in range(k):
                    code = 4 * code + 2 * flags[:, 2 * b] + flags[:, 2 * b + 1]
                for j, v in enumerate(np.bincount(code, minlength=4**k)):
                    label = "".join(
                        "IXZY"[(j >> shift) & 3]
                        for shift in reversed(range(0, 2 * k, 2))
                    )
                    counts[label] += int(v)
                accepted += int(keep.sum())
                post_error += int(((code != 0) & keep).sum())
    errors = shots - counts["I" * k] if is_gate else counts["wrong"]
    scale = 2**k / (2**k + 1) if is_gate else 1.0
    return dict(
        shots=shots,
        errors=errors,
        infidelity=scale * errors / shots,
        ci95=[scale * p for p in ci(shots, errors)],
        gate_or_spam="gate" if is_gate else "SPAM",
        counts=dict(counts),
        no_syndrome_fraction=accepted / shots,
        conditional_no_syndrome_infidelity=(
            scale * post_error / accepted if accepted else None
        ),
        assignment_errors_by_input=(
            [assigned_wrong[0] / (shots // 2), assigned_wrong[1] / (shots - shots // 2)]
            if is_meas
            else None
        ),
        window_us=duration * 1e6,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", type=int, default=1_000_000)
    parser.add_argument(
        "--output", type=Path, help="write the estimated primitive channels as JSON"
    )
    args = parser.parse_args()
    if args.shots < 2:
        parser.error("at least two shots are needed for both readout inputs")
    result = {}
    for index, gate in enumerate(
        ("H", "S", "CNOT", "idle", "prepZ", "prepX", "measZ", "measX")
    ):
        check = sample_gate(gate, 1000, 112, True)
        assert check["errors"] == 0 and check["no_syndrome_fraction"] == 1
        result[gate] = sample_gate(gate, args.shots, 412 + index)
        print(f"{gate:6} {result[gate]['infidelity']:.6%}")
    if args.output:
        args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
