"""Review the Kingston 15-to-1 experiment. Use --shots 4096 for a fresh LightStim run."""

import argparse
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from kingston_stages import compile_stages

DATA = Path(__file__).with_name("kingston_review_data.zip")


def verify_rebuilt_program(program, archived, *, name, physical):
    """Check each instruction, allowing roundoff in physical Pauli probabilities."""
    rebuilt_lines = program.rstrip().splitlines()
    archived_lines = archived.rstrip().splitlines()
    if len(rebuilt_lines) != len(archived_lines):
        raise ValueError(
            f"{name}: rebuilt circuit has {len(rebuilt_lines)} lines, "
            f"archive has {len(archived_lines)}"
        )

    for number, (rebuilt, saved) in enumerate(zip(rebuilt_lines, archived_lines), 1):
        if rebuilt == saved:
            continue
        if (
            physical
            and rebuilt.startswith("PAULI_CHANNEL_1(")
            and saved.startswith("PAULI_CHANNEL_1(")
        ):
            # Parse only this noise instruction. The full program uses LightStim extensions.
            from stim import CircuitInstruction

            try:
                actual = CircuitInstruction(rebuilt)
                expected = CircuitInstruction(saved)
            except ValueError as exc:
                raise ValueError(f"{name}, line {number}: {exc}") from exc
            if actual.targets_copy() == expected.targets_copy() and np.allclose(
                actual.gate_args_copy(), expected.gate_args_copy(), rtol=0, atol=1e-14
            ):
                continue
        raise ValueError(f"{name}, line {number}: expected {saved!r}, rebuilt {rebuilt!r}")


def compile_factory(study):
    """Summarize the widths and rotation weights for the reviewed factory."""
    _, projected = compile_stages(study)
    return 15, len(study["active_wires"]), Counter(map(len, projected))


def plus_fidelity(bloch):
    """Overlap with T-dagger|+>, whose Bloch vector is (1,-1,0)/sqrt(2)."""
    return 0.5 + (bloch[0] - bloch[1]) / np.sqrt(8)


def channel_fidelity(accept_map):
    """Average gate fidelity to T-dagger, weighted by acceptance of each input."""
    c = 1 / np.sqrt(2)
    target = np.array([[1, 0, 0, 0], [0, c, c, 0], [0, -c, c, 0], [0, 0, 0, 1]])
    probability = accept_map[0, 0]
    return (np.trace(target.T @ accept_map) + 2 * probability) / (6 * probability)


def replay(program, run, shots):
    """Sample the shipped noisy circuit and retain the reported syndrome flag on each shot."""
    from lightstim.simulation.clifft_backend import ClifftSampler

    is_bell = run["probe"] == "bell"
    sums = np.zeros((2, 15 if is_bell else 3))
    accepted = 0
    with ClifftSampler(program, seed=run["seed"]) as sampler:
        for start in range(0, shots, 4096):
            batch = sampler.sample_batch(min(4096, shots - start))
            keep = ~batch.measurements[:, run["checks"]].any(axis=1)
            accepted += int(keep.sum())
            sums[0] += batch.expectations[keep].sum(axis=0)
            sums[1] += batch.expectations[~keep].sum(axis=0)

    if not is_bell:
        return accepted, plus_fidelity(sums[0] / accepted) if accepted else None, None

    # Each branch's Bell moments determine its subnormalized 4x4 Pauli transfer matrix.
    # Transposing the reference Pauli contributes a minus sign for Y.
    maps = []
    for count, moments in zip((accepted, shots - accepted), sums):
        correlations = np.r_[count, moments].reshape(4, 4) / shots
        maps.append(correlations.T * [1, 1, -1, 1])
    np.testing.assert_allclose((maps[0] + maps[1])[0], [1, 0, 0, 0], atol=1e-8)
    return (
        accepted,
        channel_fidelity(maps[0]) if accepted else None,
        [matrix.tolist() for matrix in maps],
    )


def print_resources(study, outputs):
    """Estimate one serial factory's costs from completed plus-input production shots."""
    raw = study["raw_logical_resource"]
    source_yield = sum(raw["accepted_by_basis"].values()) / (
        len(raw["accepted_by_basis"]) * raw["shots_per_basis"]
    )
    for run in study["runs"]:
        if run["probe"] != "plus":
            continue
        level, design = run["level"], run["design"]
        cost = study["attempt_costs"][design]
        acceptance = run["accepted"] / run["shots"]
        attempts = outputs / acceptance
        raw_states = attempts * cost["raw_states"]
        print(
            f"\n{level} {design}: {outputs} accepted outputs at {run['fidelity']:.2%} fidelity"
        )
        print(
            f"  Per attempt: {cost['positions']} wires including injection, "
            f"{cost['raw_states']} raw states, {cost['logical_cnot']} circuit CNOTs"
        )
        print(
            f"  Acceptance {acceptance:.3%}; expected attempts {attempts:,.2f}; "
            f"expected raw states consumed {raw_states:,.2f}"
        )
        if level == "physical":
            time_ms = attempts * cost["herald_us"] / 1000
            print(
                f"  Per attempt: {cost['native_cz']} native CZs, {cost['herald_us']:.3f} us to herald"
            )
            print(
                f"  Expected native CZs {attempts * cost['native_cz']:,.2f}; "
                f"serial factory time {time_ms:,.4f} ms; "
                f"reserved volume {cost['positions'] * time_ms:,.4f} qubit-ms"
            )
        else:
            print(
                f"  Expected source preparations at {source_yield:.1%} yield: "
                f"{raw_states / source_yield:,.2f}"
            )


def measured_resource(data, study):
    """Recover one-round logical T fidelity from the IBM register-count histograms."""
    histograms = json.loads(data.read("hardware/one_round_counts.json"))
    support = {"X": (3, 4, 5), "Y": (1, 3, 4, 5, 7), "Z": (1, 4, 7)}
    acceptance = {}
    bloch = {}
    for basis, register in zip("XYZ", ("r0", "r1", "r2"), strict=True):
        parity_mask = sum(1 << (8 + wire) for wire in support[basis])
        counts = histograms[register]
        passing = {
            int(bits, 2): n
            for bits, n in counts.items()
            if not int(bits, 2) & ((1 << 4) | (1 << 7))
        }
        acceptance[basis] = sum(passing.values())
        signed_sum = sum(
            n * (-1) ** ((word & parity_mask).bit_count() % 2)
            for word, n in passing.items()
        )
        bloch[basis] = signed_sum / acceptance[basis]
    fidelity = 0.5 + (bloch["X"] + bloch["Y"]) / np.sqrt(8)
    assert acceptance == study["raw_logical_resource"]["accepted_by_basis"]
    np.testing.assert_allclose(
        fidelity, study["raw_logical_resource"]["fidelity"], atol=1e-12
    )
    return fidelity


def review(shots=None, full=False, outputs=None, gate_results=None, channels=None):
    branches = {}
    with ZipFile(DATA) as data:
        study = json.loads(data.read("study.json"))
        raw_fidelity = measured_resource(data, study)
        if gate_results:
            study["encoded_gate_counts"] = json.loads(gate_results.read_text())
        if outputs is not None:
            print_resources(study, outputs)
            return
        width, compressed, weights = compile_factory(study)
        print(
            f"Working wires: {width} -> {compressed}. Rotation weights: {dict(weights)}"
        )
        print(f"Kingston raw logical resource: {raw_fidelity:.2%}")
        print("Modeled logical gate infidelity")
        for gate in ("H", "S", "CNOT", "idle"):
            result = study["encoded_gate_counts"][gate]
            dimension = 4 if gate == "CNOT" else 2
            rate = dimension / (dimension + 1) * result["errors"] / result["shots"]
            print(f"  {gate:<5} {rate:.5%}")

        print(
            "\nFresh LightStim samples from rebuilt circuits"
            if shots or full
            else "\nRecorded production runs"
        )
        print(
            "Model      Circuit  Probe    Accepted / attempts   Acceptance   Fidelity"
        )
        for run in study["runs"]:
            count, attempts = run["accepted"], run["shots"]
            maps = None
            if shots or full:
                attempts = shots or attempts
                from kingston_factory import physical_factory, encoded_factory

                bell = run["probe"] == "bell"
                if run["level"] == "physical":
                    program, checks = physical_factory(run["design"], bell)
                else:
                    program, checks = encoded_factory(study, run["design"], bell)
                assert checks == run["checks"]
                if not gate_results or run["level"] == "physical":
                    verify_rebuilt_program(
                        program,
                        data.read(run["program"]).decode(),
                        name=run["program"],
                        physical=run["level"] == "physical",
                    )
                count, fidelity, maps = replay(program, run, attempts)
            elif run["probe"] == "plus":
                fidelity = plus_fidelity(run["bloch"])
                np.testing.assert_allclose(fidelity, run["fidelity"], atol=1e-10)
            else:
                maps = [run["accept_ptm"], run["reject_ptm"]]
                fidelity = channel_fidelity(np.array(maps[0]))
                np.testing.assert_allclose(
                    fidelity, run["weighted_accepted_average_fidelity"]
                )
            if maps is not None and channels:
                key = run["level"] + "_" + run["design"]
                branches[key] = {
                    "shots": attempts,
                    "accepted": count,
                    "accept_ptm": maps[0],
                    "reject_ptm": maps[1],
                }
            value = "n/a" if fidelity is None else f"{fidelity:.2%}"
            print(
                f"{run['level']:<10} {run['design']:<8} {run['probe']:<5} "
                f"{count:>8} / {attempts:<8} {count/attempts:>10.3%} {value:>10}"
            )

    if channels:
        channels.write_text(json.dumps(branches, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--shots", type=int, help="fresh shots per circuit and probe")
    mode.add_argument(
        "--full", action="store_true", help="use original shot counts and seeds"
    )
    mode.add_argument(
        "--resources",
        nargs="?",
        type=int,
        const=1,
        metavar="N",
        help="estimate costs for N accepted outputs (default one)",
    )
    parser.add_argument(
        "--gate-results",
        type=Path,
        metavar="JSON",
        help="use fresh kingston_gates.py estimates in an encoded simulation",
    )
    parser.add_argument(
        "--channels",
        type=Path,
        metavar="JSON",
        help="write the recorded or freshly estimated accept and reject transfer matrices",
    )
    args = parser.parse_args()
    if args.channels and args.resources is not None:
        parser.error("--channels is for the factory probes; run --resources separately")
    if args.gate_results and not (args.shots or args.full):
        parser.error("--gate-results requires --shots or --full")
    if args.shots is not None and args.shots < 1:
        parser.error("--shots must be positive")
    if args.resources is not None and args.resources < 1:
        parser.error("--resources requires a positive number of outputs")
    review(args.shots, args.full, args.resources, args.gate_results, args.channels)
