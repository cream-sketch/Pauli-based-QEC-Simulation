"""Kingston calibration to LightStim rules and executable Clifft instructions."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import json
import math
import re
from statistics import median
from zipfile import ZipFile
from itertools import product
import argparse
import numpy as np
from lightstim.simulation.clifft_backend import ClifftSampler

import stim
from lightstim.noise.config import NoiseConfig
from lightstim.noise.injector import NoiseInjector
from lightstim.noise.rules import (
    DepolarizeAfterGate,
    FlipAfterReset,
    GeneralPauliAfterGate,
)

DATA_ARCHIVE = Path(__file__).with_name("kingston_review_data.zip")


def read_asset(name):
    with ZipFile(DATA_ARCHIVE) as archive:
        return archive.read(name).decode("utf-8")


def load(name, suffix="_native"):
    metadata = json.loads(read_asset("routed/" + name + suffix + ".json"))
    return metadata, [
        Operation(gate, tuple(wires), param)
        for gate, wires, param in metadata["events"]
    ]


ENV, FLAG, REF = 200, 201, 202
DATA, AUX = 70, 71


def inject_rule(gate, wires, config, rule):
    injector = NoiseInjector(config)
    injector.add_rule(rule)
    circuit = stim.Circuit()
    circuit.append(gate, wires)
    noisy = injector.inject_noise(circuit, set(wires))
    # Render the parameters from the doubles, including any very small rates.
    result = []
    for op in noisy:
        params = op.gate_args_copy()
        args = "(" + ",".join(format(x, ".17g") for x in params) + ")" if params else ""
        result.append(
            f"{op.name}{args} " + " ".join(str(t.value) for t in op.targets_copy())
        )
    return result


@dataclass(frozen=True)
class Operation:
    name: str
    wires: tuple
    parameter: object = None


def read_program(source):
    condition = None
    ops = []
    for text in source.splitlines():
        line = text.strip()
        if not line or line.startswith(("OPENQASM", "include", "bit[", "barrier")):
            continue
        if line == "}":
            condition = None
            continue
        cond = re.fullmatch(r"if \(c\[(\d+)\]\) \{", line)
        if cond:
            condition = int(cond[1])
            continue
        measurement = re.fullmatch(r"(\w+\[\d+\]) = measure \$(\d+);", line)
        if measurement:
            ops.append(Operation("measure", (int(measurement[2]),), measurement[1]))
            continue
        m = re.fullmatch(r"(reset|sx|rx|rz|cz|x)(?:\(([^)]+)\))? (\$[0-9,$ ]+);", line)
        if not m:
            raise ValueError(line)
        wires = tuple(map(int, re.findall(r"\d+", m[3])))
        angle = None
        if m[2]:
            frac = re.fullmatch(r"(-?)(?:(\d+)\*)?pi(?:/(\d+))?", m[2])
            if frac:
                angle = (-1 if frac[1] else 1) * int(frac[2] or 1) / int(frac[3] or 1)
            else:
                angle = float(m[2]) / math.pi
        if condition is not None:
            assert m[1] == "rz" and math.isclose(angle, 0.5)
            ops.append(Operation("if_s", wires, f"c[{condition}]"))
        else:
            ops.append(Operation(m[1], wires, angle))
    return ops


def gadget():
    # Last exported setting: data prep is before the first resource RZ.
    ops = read_program(read_asset("hardware/physical.qasm"))
    names = [op.parameter for op in ops]
    chunk = ops[names.index("r4[0]") + 1 : names.index("r5[1]")]
    start = next(
        i for i, op in enumerate(chunk) if op.name == "rz" and op.wires == (AUX,)
    )
    assert all(op.name == "reset" or op.wires == (DATA,) for op in chunk[:start])
    return [
        Operation("reset", (AUX,)),
        *chunk[start:],
        Operation("measure", (AUX,), "m"),
        Operation("if_s", (DATA,), "m"),
    ]


def table_pairs(text):
    return {
        (int(a), int(b)): float(value.replace(",", ""))
        for a, b, value in re.findall(r"(\d+)_(\d+):\s*([\d.Ee+,\-]+)", text)
    }


class Kingston:
    def __init__(self, noisy=True, twirl_thermal=False):
        self.snapshot = json.loads(read_asset("kingston_calibration.json"))
        self.rows = self.snapshot["rows"]
        self.median_reset = median(float(row[4]) for row in self.rows if row[4])
        self.noisy, self.twirl_thermal = noisy, twirl_thermal

    def duration(self, op):
        row = self.rows[op.wires[0]]
        if op.name == "cz":
            return table_pairs(row[16])[op.wires] * 1e-9
        if op.name in ("sx", "rx", "x"):
            return float(row[9].replace(",", "")) * 1e-9
        if op.name == "measure":
            return float(row[7].replace(",", "")) * 1e-9
        return 0.0

    def contractions(self, q, seconds):
        t1, t2 = (float(self.rows[q][i].replace(",", "")) * 1e-6 for i in (1, 2))
        return math.exp(-seconds / min(t2, 2 * t1)), math.exp(-seconds / t1)

    @lru_cache(None)
    def thermal(self, q, seconds):
        if not self.noisy or seconds <= 0:
            return []
        a, b = self.contractions(q, seconds)
        params = {}
        if self.twirl_thermal:
            params = dict(X=(1 - b) / 4, Y=(1 - b) / 4, Z=max(0.0, (1 - 2 * a + b) / 4))
            env_gates = []
        else:
            # Amplitude damping: controlled-Ry(2*theta) into a fresh |0>
            # environment, then move a lost excitation off the system.
            theta = math.acos(math.sqrt(b)) / math.pi
            env_gates = [
                f"R {ENV}",
                f"R_Y({theta:.17g}) {ENV}",
                f"CX {q} {ENV}",
                f"R_Y({-theta:.17g}) {ENV}",
                f"CX {q} {ENV}",
                f"CX {ENV} {q}",
            ]
            params = dict(Z=max(0.0, (1 - a / math.sqrt(b)) / 2))
        rule = GeneralPauliAfterGate(["I"], {k: k for k in params})
        return (
            env_gates
            + inject_rule("I", [q], NoiseConfig(custom_params=params), rule)[1:]
        )

    @lru_cache(None)
    def native(self, op):
        q = op.wires[0]
        name = op.name
        row = self.rows[q]
        if name == "rz":
            return [f"R_Z({op.parameter:.17g}) {q}"]
        if name == "reset":
            p = float(row[4]) if row[4] else self.median_reset
            return inject_rule(
                "R",
                [q],
                NoiseConfig(p_reset=p if self.noisy else 0.0),
                FlipAfterReset(),
            )
        if name == "measure":
            lines = [f"M {q}"]
            if self.noisy:
                lines.append(f"READOUT_NOISE({row[6]},{row[5]}) rec[-1]")
            return lines
        if name == "rx":
            assert abs(op.parameter) == 0.5
            gate = "SQRT_X_DAG" if op.parameter < 0 else "SQRT_X"
        else:
            gate = {"sx": "SQRT_X", "x": "X", "cz": "CZ"}[name]
        if not self.noisy:
            return [gate + " " + " ".join(map(str, op.wires))]
        seconds = self.duration(op)
        error = (
            table_pairs(row[15])[op.wires]
            if name == "cz"
            else float(row[{"rx": 10, "sx": 12, "x": 13}[name]])
        )
        dim = 2 ** len(op.wires)
        # The twirled identity weight equals entanglement fidelity. Compose
        # a residual depolarizing channel with thermal relaxation to match
        # the calibrated average infidelity without counting relaxation twice.
        f_thermal = 1.0
        for wire in op.wires:
            a, b = self.contractions(wire, seconds)
            f_thermal *= (1 + 2 * a + b) / 4
        f_target = 1 - error * (dim + 1) / dim
        dep = max(0.0, (f_thermal - f_target) / (f_thermal - 1 / dim**2)) * (
            1 - 1 / dim**2
        )
        rule = DepolarizeAfterGate([gate], "dep", "DEPOLARIZE" + str(len(op.wires)))
        lines = inject_rule(
            gate, op.wires, NoiseConfig(custom_params={"dep": dep}), rule
        )
        for wire in op.wires:
            lines.extend(self.thermal(wire, seconds))
        return lines

    def compile(self, ops, idles=False):
        clocks, records, ready = {}, {}, {}
        lines = []
        for op in ops:
            start = max(clocks.get(q, 0.0) for q in op.wires)
            if op.name == "if_s":
                start = max(start, ready[op.parameter])
            for q in op.wires:
                wait = start - clocks.get(q, 0.0)
                if idles and op.name != "reset" and wait > 1e-15:
                    lines.extend(self.thermal(q, wait))
                clocks[q] = start + self.duration(op)
            if op.name == "if_s":
                offset = records[op.parameter] - len(records)
                q = op.wires[0]
                lines.extend(
                    [
                        f"R {FLAG}",
                        f"CX rec[{offset}] {FLAG}",
                        f"T {q}",
                        f"T {FLAG}",
                        f"CX {q} {FLAG}",
                        f"T_DAG {FLAG}",
                        f"CX {q} {FLAG}",
                    ]
                )
            else:
                lines.extend(self.native(op))
            if op.name == "measure":
                assert op.parameter not in records
                records[op.parameter] = len(records)
                ready[op.parameter] = clocks[op.wires[0]]
        return lines, records


AXES = "IXYZ"
P = [
    np.eye(2),
    np.array([[0, 1], [1, 0]]),
    np.array([[0, -1j], [1j, 0]]),
    np.diag([1, -1]),
]
BASIS = [np.kron(a, b) for a, b in product(P, repeat=2)]


def choi_experiment(model, shots, seed):
    # The reference is the first tensor factor. T-dagger before the noisy gadget
    # removes the desired T from the input, leaving the residual after the ideal T.
    ops, _ = model.compile(gadget())
    text = [f"H {REF}", f"CX {REF} {DATA}", f"T_DAG {DATA}", *ops]
    for a, b in list(product(AXES, repeat=2))[1:]:
        targets = [
            f"{axis}{wire}" for axis, wire in [(a, REF), (b, DATA)] if axis != "I"
        ]
        text.append("EXP_VAL " + "*".join(targets))
    text = "\n".join(text)
    sums = np.zeros(15)
    squares = np.zeros(15)
    with ClifftSampler(text, seed=seed) as sampler:
        for start in range(0, shots, 8192):
            x = sampler.sample_batch(min(8192, shots - start)).expectations
            sums += x.sum(axis=0)
            squares += np.square(x).sum(axis=0)
    means = sums / shots
    se = np.sqrt(np.maximum(0, squares / shots - means**2) / (shots - 1))
    joint = sum(v * m for v, m in zip([1, *means], BASIS)) / 4
    # Monte Carlo gives a positive Choi matrix. Restore exact trace preservation
    # by whitening its reference marginal, and retain the original for auditing.
    marginal = np.trace(joint.reshape(2, 2, 2, 2), axis1=1, axis2=3)
    eig, u = np.linalg.eigh(marginal)
    assert eig.min() > 0 and np.linalg.eigvalsh(joint).min() >= -1e-10
    correction = np.kron((u * (1 / np.sqrt(2 * eig))) @ u.conj().T, np.eye(2))
    joint_tp = correction @ joint @ correction.conj().T
    marginal_tp = np.trace(joint_tp.reshape(2, 2, 2, 2), axis1=1, axis2=3)
    assert (
        np.allclose(marginal_tp, np.eye(2) / 2)
        and np.linalg.eigvalsh(joint_tp).min() >= -1e-10
    )

    def ptm(matrix):
        return np.array(
            [[np.trace(np.kron(a.T, b) @ matrix).real for a in P] for b in P]
        )

    matrix = ptm(joint_tp)
    twirl = (
        1
        + np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]])
        @ np.diag(matrix)[1:]
    ) / 4
    return text, dict(
        shots=shots,
        seed=seed,
        raw_residual_ptm=ptm(joint).tolist(),
        residual_ptm=matrix.tolist(),
        se_raw_nonidentity_correlators=se.tolist(),
        max_TP_adjustment=float(np.max(abs(matrix - ptm(joint)))),
        min_normalized_choi_eigenvalue=float(np.linalg.eigvalsh(joint_tp).min()),
        twirl_IXYZ=twirl.tolist(),
        average_gate_fidelity=float((np.trace(matrix) + 2) / 6),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Measure the residual channel of physical T injection with a Bell probe."
    )
    parser.add_argument("--shots", type=int, default=4096)
    args = parser.parse_args()
    if args.shots < 2:
        parser.error("at least two shots are needed for the sampling uncertainty")
    _, result = choi_experiment(Kingston(), args.shots, 569)
    print(json.dumps(result, indent=2))
