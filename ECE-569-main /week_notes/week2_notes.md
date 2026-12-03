# Week 2 — Ideal and Noisy `|T>` Injection

Planned for Week 2 in the [proposal timeline](../proposal.md#5-timeline): *implement the ideal/noisy `|T>` model and injection; verify both branches.* This covers the single-T part of [Experiment A](../proposal.md#experiment-a--injection-correctness).

## Why we study the resource-state error `p_raw`

### A logical T gate is made from a magic state

On a surface code the physical `rz(pi/4)` does not help. It acts on one physical qubit, which the code treats as an error, and the logical T needs a rotation `exp(-i*pi/8 * Z_L)` over the whole weight-`d` logical operator. That cannot be done fault-tolerantly with physical gates. The logical gate set of the code is limited to Clifford operations and measurement, so a logical T is obtained by consuming a prepared `|T>` state with the injection gadget below. This is also how Pauli-based computation executes each T: one magic state consumed by one Pauli measurement.

The cost of a logical T is therefore the cost of producing a good `|T>`. The gadget that consumes it uses only Clifford operations and measurement, which are comparatively cheap. Experiment A verifies the gadget. The state it consumes is where the error comes from.

### What `p_raw` is

`p_raw` is the error probability of the `|T>` state before any distillation or cultivation. In the code it is a Z-flip probability on the ideal ancilla: the ancilla is `(1-p_raw)|T><T| + p_raw Z|T><T|Z`. The gadget passes this error to the data qubit as a `Z` error, so the output infidelity is `4 p_raw |a|^2 |b|^2` for `|psi> = a|0> + b|1>` (Verification, table 3). Studying this error answers the question Experiment A leaves open: how much of the resource error reaches the computation. It is also the input to Experiment B, which sweeps `p_raw`.

The model is a simplification. A real prepared state need not carry only a Z-direction error.

### How a raw `|T>` is prepared and how accurate it is

- **Injection.** Prepare `|T>` on one physical qubit and grow it into a surface-code patch. LightStim's `state_injection.py` does this for Z, X and Y states. Before the code protects it, the state is exposed to the operations around it, so its error is commonly taken to be of the same order as the physical error rate. We use `p_raw = 1e-2` and `1e-3` as representative values. These are assumed values, not measured by us.
- **Direct encoded preparation.** STAR and code switching from a 15-qubit Reed-Muller code to the 7-qubit Steane code (see [Week 1 notes](week1_notes.md)) prepare an encoded state and reject runs that fail checks. They still retain an error tied to the physical error rate, and the retry cost must be counted.

### What error we want

An algorithm with `N_T` T gates and a failure budget `epsilon` needs each T state to satisfy roughly `p_target <= epsilon / N_T` (proposal, Problem 2). For `N_T = 1000` and `epsilon = 0.01` this is about `1e-5`, far below a raw state. With 15-to-1 distillation, `p_(r+1) ~ 35 p_r^3`, ideal operations and no rejected batches (Week 1 notes):

| `p_raw` | After 1 round | After 2 rounds | Rounds needed for `1e-5` | Raw states per final T state |
|---|---|---|---|---|
| `1e-3` | `3.5e-8` | | 1 | 15 |
| `1e-2` | `3.5e-5` (too large) | about `1.5e-12` | 2 | 225 |

A larger `p_raw` needs more rounds, and the raw-state count grows by a factor of 15 per round. This is what the resource estimator (Week 4) will compute.

### Why cultivation

Before cultivation, a high-quality `|T>` is made by distilling many raw states: repeated rounds each consume 15 inputs per output and need factory space, which dominates the cost of a T-heavy circuit.

Magic state cultivation (Gidney, Shutty and Jones, [arXiv:2409.17595](https://arxiv.org/abs/2409.17595), 2024) grows one T state inside a single surface-code patch instead. According to its abstract, it reaches a logical error as low as `2e-9` at `1e-3` uniform depolarizing circuit noise, and `4e-11` at `5e-4`. It uses about the same number of physical gates as a lattice-surgery CNOT of equivalent reliability, and an order of magnitude fewer qubit-rounds than prior work. The authors suggest that further distillation may not be needed in practice. We have read only the abstract. Cultivation is not implemented in this project, and its numbers are not used in our estimator.

For this project the point is that `p_raw` is an input. Distillation, cultivation and direct preparation are different ways to supply a state of the error we need, and the estimator compares what each starting `p_raw` costs under 15-to-1 distillation.

## Implementation

| File | Role |
|---|---|
| [t_injection.py](../code/t_injection.py) | Two-qubit injection circuit and Aer simulation |
| [run_injection.py](../code/run_injection.py) | Command-line experiment runner |
| [test_t_injection.py](../code/test_t_injection.py) | Unit tests |

**Circuit** (`make_injection_circuit`). Prepare the data qubit in `|psi>` and the ancilla in `|T> = T|+>`. Apply CNOT from data to ancilla and measure the ancilla in Z. For outcome `1`, apply `S` to the data qubit by classical feed-forward.

**Ideal model** (`verify_ideal_injection`). Noiseless statevector run. Both measurement branches are compared with the direct `T|psi>` reference.

**Noisy model** (`simulate_injection`, Aer density matrix). Two noise sources are controlled separately:

- `p_raw` applies a phase-flip channel to the ancilla, modeling an imperfect resource state.
- `backend=FakeManilaV2()` adds calibration-derived gate and readout noise to the compiled circuit. This is simulated noise: `FakeManilaV2` is a saved calibration snapshot of an IBM 5-qubit device, and no real hardware is run. The noise also acts on the data and ancilla preparation gates, so the ancilla is no longer an independent resource in this mode.

## Verification

All numbers below are program output from Python 3.11, qiskit 2.6.2, qiskit-aer 0.18.2 and qiskit-ibm-runtime 0.52.0, with 4096 shots and seed 42. The four unit tests pass. Inputs are `|0>`, `|1>`, `|+>`, `|->` and two random states (`random_statevector`, seeds 10 and 11).

### 1. Ideal injection: fidelity with the direct `T|psi>` in each measurement branch

| Input | m = 0 | m = 1 |
|---|---|---|
| `0` | 1.00000000 | 1.00000000 |
| `1` | 1.00000000 | 1.00000000 |
| `+` | 1.00000000 | 1.00000000 |
| `-` | 1.00000000 | 1.00000000 |
| random 1 | 1.00000000 | 1.00000000 |
| random 2 | 1.00000000 | 1.00000000 |

Both branches match the direct T gate for every input. The unit tests require 12 decimal places.

### 2. Branch statistics

Outcome counts over 4096 shots, identical for every input: `m = 0` in 2051 shots (50.1%) and `m = 1` in 2045 shots (49.9%). Both outcomes occur, with probability close to 1/2.

### 3. Ancilla phase error with ideal operations: output infidelity `1 - F`

For `|psi> = a|0> + b|1>`, a phase flip on the ancilla reaches the data as a `Z` error, so the expected infidelity is `4 p_raw |a|^2 |b|^2`.

| Input | `p_raw` | Measured `1 - F` | Expected | Branch m = 0 | Branch m = 1 |
|---|---|---|---|---|---|
| `0` | 0.01 | 0 | 0 | 0 | 0 |
| `1` | 0.01 | 2.2e-16 | 0 | 2.2e-16 | 2.2e-16 |
| `+` | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 |
| `-` | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 |
| random 1 | 0.01 | 0.00742155 | 0.00742155 | 0.00742155 | 0.00742155 |
| random 2 | 0.01 | 0.00971621 | 0.00971621 | 0.00971621 | 0.00971621 |
| `+` | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 |
| random 1 | 0.1 | 0.0742155 | 0.0742155 | 0.0742155 | 0.0742155 |
| random 2 | 0.1 | 0.0971621 | 0.0971621 | 0.0971621 | 0.0971621 |

The measured value equals the expected value in every row, and the two branches agree. `|0>` and `|1>` are unaffected, as expected for a `Z` error. At `p_raw = 0` all infidelities are at most 4e-15 (roundoff).

### 4. Resource error plus IBM Manila device noise: output infidelity `1 - F`

| Input | `p_raw = 0` | `p_raw = 0.01` |
|---|---|---|
| `0` | 0.00366171 | 0.00366171 |
| `1` | 0.006208 | 0.006208 |
| `+` | 0.0204131 | 0.0300048 |
| `-` | 0.0204131 | 0.0300048 |
| random 1 | 0.0158416 | 0.0229601 |
| random 2 | 0.0201762 | 0.0294957 |

Both measurement branches still occur under this noise (2068 and 2028 shots). The device noise gives a nonzero infidelity even at `p_raw = 0`, and for `|0>` and `|1>`, which the ancilla phase error does not affect.

## Limits and carried-over items

- The ancilla error model is a Z flip only.
- In the Manila mode the `T` gate compiles to `rz`, which has no entry in the noise model (it is a virtual rotation on the device). The Manila numbers therefore contain noise from CNOT, `sx` and measurement, but no T-gate error. The quality of `|T>` is carried only by `p_raw`. The Manila errors are physical-level (output infidelity of order 1e-2 in our runs) and are a reference for operation noise, not a model of a logical T on an encoded qubit.
- Experiment A also calls for a small multi-T circuit to test composition. That, and the surrounding Clifford/measurement simulation, belong to **Week 3**.

## Conclusion

Our goal is a **logical T gate**. An encoded qubit cannot apply T directly, so the gate is realized by consuming a `|T>` state with Clifford operations and measurement. We verified this gadget and measured how the resource-state error reaches the output.

**Findings**

1. **The gadget implements T.** Both measurement branches equal `T|psi>` for every tested input (fidelity 1), and each outcome occurs about half the time.
2. **The resource error passes through unchanged.** The output infidelity is `4 p_raw |a|^2 |b|^2`: equal to `p_raw` for `|+>` and `|->`, zero for `|0>` and `|1>`, and linear in `p_raw`. The accuracy of a logical T is set by the accuracy of its `|T>`.
3. **The measurement outcome does not flag the error.** Both branches have the same infidelity, so the error cannot be filtered at the gadget. It must be reduced when the state is prepared, by distillation or checked preparation.
4. **Resource and operation errors nearly add.** With Manila noise, the infidelity is within 4e-4 of the sum of the two separate contributions.

**Use in Future**

- Test how the error accumulates over several T gates. For independent Z flips the prediction is about `N p_raw` for small `p_raw`.
- The estimator takes `p_raw` as input and the per-T error requirement `p_target` as the output goal, with no further gadget simulation.
- The cost of the Clifford and measurement part comes from LightStim.

These results come from a single T, a Z-only error model and simulated physical-level operation noise (see the limits above).
