# ECE 569 — Pauli-Based QEC Simulation

Course project repository for **CSC/ECE 569 Quantum Computing**.

## Project

**QEC Simulation-(3) Pauli-Based Computation — T-State Injection and Resource Estimation**

Team members: Yongxiang Lyu, Sheng Chen, and Zhuozi Xie.

This project intentionally focuses on two concrete problems at the stabilizer/non-Clifford boundary:

1. implement and validate T-state preparation / magic-state injection;
2. estimate the distillation resources needed to supply the T states required by a Clifford+T circuit.

The baseline resource model uses 15-to-1 T-state distillation and reports required rounds, output error, and raw-state demand as functions of T-count and target fidelity.

## Proposal

See [proposal.md](proposal.md) for the focused project proposal.

## Weeks 1 and 2

- [Week 1 reading notes](week_notes/week1_notes.md): PBC, T-state injection, encoded magic-state preparation, and 15-to-1 distillation.
- [Week 2 reading notes](week_notes/week2_notes.md): ideal and noisy `|T>` injection (implementation and verification tables).

## Week 3 to Final stage — Kingston noise and 15-to-1 distillation

We extended the injection experiments from Weeks 1 and 2 to a complete
15-to-1 magic-state distillation benchmark. We built and verified three
circuits: the original 15-wire factory, the 15-wire output of our Pauli-based
computation (PBC) compiler, and a five-wire circuit obtained by using the
ten known zero inputs. All three consume 15 raw magic states per attempt.

On IBM Kingston, we measured **74.72% raw logical-state fidelity** after one
syndrome round on a distance-three patch. We then compared the original and
compressed factories in simulation.

| Factory model | Acceptance, original → compressed | Accepted-state fidelity, original → compressed |
|---|---:|---:|
| Kingston-calibrated physical circuit with scheduled idles | 0.65% → 39.02% | 84.49% → 93.71% |
| Distance-three circuit with measured raw logical inputs | 0.64% → 6.41% | 48.51% → 50.63% |

Compression increased the rate of accepted outputs in both models. At
distance three, the output fidelity remained below the measured input
fidelity. The intermediate 15-wire PBC circuit passed ideal verification;
its hardware-noise comparison remains open.

[Final report](report3.pdf) · [Presentation](project.pptx) ·
[Demo notebook](notebooks/kingston_demo.ipynb) ·
[Implementation guide](KINGSTON.md) · [Test cases](tests/test_kingston.py)

### Reproduce the final study

Run from the repository root with Python 3.12:

```sh
python3.12 -m venv .venv-kingston
. .venv-kingston/bin/activate
python -m pip install -r code/kingston-requirements.txt
python -m unittest discover -s tests -v
python code/kingston_stages.py --circuits build/circuits
python code/kingston_review.py
python code/kingston_review.py --resources
```

The four tests cover compiler equivalence, the zero-input assumption, detected
and undetected fault patterns, and the input quality needed for distillation
to improve fidelity. To rebuild and sample the noisy factories with LightStim,
run `python code/kingston_review.py --shots 2048 --channels build/channels.json`.

## Additional code

- [pbc_compiler.py](code/pbc_compiler.py): a general PBC compiler pass — takes any Clifford+T circuit and commutes all Clifford gates to the end, leaving a sequence of magic-state-consuming Pauli rotations plus one final Clifford; a simplification pass merges/cancels rotations that algebraically collapse to a Clifford angle (e.g. four chained T's = Z, costing 0 magic states instead of 4). Verified against the original circuit's exact unitary in [test_pbc_compiler.py](code/tests/test_pbc_compiler.py).
- [distillation_15to1.py](code/distillation_15to1.py): the 15-to-1 T-state distillation protocol ([[15,1,3]] quantum Reed-Muller code, Bravyi & Kitaev, quant-ph/0403025) — stabilizer generators, a Stim-derived and Stim-verified encoding circuit, and the exact closed-form output-error/acceptance-probability formulas used by the resource estimator. Also includes `build_full_protocol_circuit()`/`pbc_compile_full_protocol_circuit()`, which build the protocol's full 15-qubit unitary (encoding + transversal T's) as a Qiskit circuit and run it through `pbc_compiler.py`: the magic-state count stays at 15 before and after simplification, confirming the protocol's resource cost has no circuit-level shortcut. See [test_distillation_15to1.py](code/tests/test_distillation_15to1.py).
