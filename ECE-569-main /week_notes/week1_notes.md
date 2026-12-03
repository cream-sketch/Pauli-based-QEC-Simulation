# Week 1 — Reading Notes

## Pauli-Based Computation

Pauli-based computation uses adaptive Pauli measurements on magic-state inputs. A Clifford+T circuit with `N_T` T gates can be expressed as a PBC on `N_T` such inputs. Our experiments start with the T demand already identified. Week 2 tests one use of a resource state, and Experiment B uses `N_T` to estimate the number of states to supply. [Peres and Galvão, *Quantum* 7, 1126 (2023)](https://quantum-journal.org/papers/q-2023-10-03-1126/)

## T-State Injection

The ancilla is `|T> = T|+> = (|0> + exp(i*pi/4)|1>)/sqrt(2)`. The proposal's gadget applies CNOT from data to ancilla and measures the ancilla in Z. Outcome `0` applies `T`. Outcome `1` applies `T†` up to a global phase, and feed-forward applies `S` to recover `T`. Both ideal outcomes occur with probability `1/2`. Magic-state consumption uses Clifford operations and measurement once the ancilla is available. [Proposal §2](../proposal.md#2-problem-1--from-a-magic-state-to-a-logical-t-gate) · [Bravyi and Kitaev, *Phys. Rev. A* 71, 022316 (2005)](https://doi.org/10.1103/PhysRevA.71.022316)

For Week 2, compare each corrected output to the ideal `T|psi>` reference. A mixed ancilla `(1-p)|T><T| + p Z|T><T|Z` models a phase error in the supplied resource with probability `p`. With an otherwise ideal gadget, that error becomes a data `Z` error, so `|+>` and `|->` reveal it while `|0>` and `|1>` are insensitive. A circuit-level hardware model separately describes errors in operations such as entangling gates and measurement. Use Aer density-matrix simulation for the mixed-state and circuit-noise cases. [Qiskit Aer simulator and noise-model API](https://qiskit.github.io/qiskit-aer/stubs/qiskit_aer.AerSimulator.html)

## Encoded Magic-State Preparation

- **Daguerre et al.** prepared a logical magic state via 15-qubit Reed–Muller to 7-qubit Steane code switching on a trapped-ion processor. They report the preparation success probability separately from the accepted-state infidelity. This illustrates a possible source for the ancilla consumed by the Week 2 gadget. [*Phys. Rev. X* 15, 041008 (2025)](https://arxiv.org/abs/2506.14169)
- **STAR** prepares an encoded rotation state in a four-data-qubit subsystem code, detects errors by syndrome measurement and postselection, and expands the state to a rotated surface-code patch. The state `Rz(pi/4)|+>` is `|T>` up to a global phase. STAR avoids distillation and retains a leading logical `Z` error proportional to the physical operation error in the paper's noise model. For Experiment B, this is a near-term comparison point when the target error allows direct preparation. Compare accepted-state error and account for retry cost when using postselection. [Akahoshi et al., *PRX Quantum* 5, 010337 (2024), Secs. IV and VI](https://journals.aps.org/prxquantum/pdf/10.1103/PRXQuantum.5.010337)

## 15-to-1 Distillation

For independent input phase errors of small probability `p_raw` and ideal distillation operations, one accepted output from 15 inputs has error `p_out ≈ 35 p_raw^3`. For Experiment B, start with `p_0 = p_raw`, iterate `p_(r+1) ≈ 35 p_r^3` to meet the per-state target, and estimate `N_T * 15^r` raw inputs for `r` rounds when ignoring rejected batches and retries. For example, `p_raw = 0.01` gives `p_out ≈ 3.5e-5` after one round. The estimator's `p_raw` describes an input state, while hardware calibration describes physical operations. [Litinski, *Quantum* 3, 205 (2019), Sec. II](https://quantum-journal.org/papers/q-2019-12-02-205/pdf/)
