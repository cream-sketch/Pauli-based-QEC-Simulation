# Kingston experiment results

Run on 2026-12-02 with Python 3.12.14, using the packages pinned in `code/kingston-requirements.txt`. Every result here comes from the unmodified code at commit `770122e`, which includes the tolerant circuit check in `code/kingston_review.py`. Output paths were set on the command line so that every file lands in `result/`.

## Status

| # | Command | Status | Output |
|---|---|---|---|
| 1 | `python code/kingston_stages.py --circuits result/circuits` | Done | `circuits/`, `logs/1_stages.log` |
| 2 | `python code/kingston_review.py` | Done | `logs/2_review.log` |
| 3 | `python code/kingston_review.py --resources` | Done | `logs/3_review_resources.log` |
| 4 | `python code/kingston_noise.py --shots 4096 > result/bell_probe_residual.json` | Done | `bell_probe_residual.json`, `logs/4_noise.log` |
| 5 | `python code/kingston_gates.py --shots 1000000 --output result/logical_gates.json` | Done | `logical_gates.json`, `logs/5_gates.log` |
| 6 | `python code/kingston_review.py --shots 4096 --channels result/factory_channels.json` | Done | `factory_channels.json`, `logs/6_review_shots.log` |
| 7 | `python code/kingston_review.py --shots 4096 --gate-results result/logical_gates.json --channels result/factory_channels_gate_results.json` | Done | `factory_channels_gate_results.json`, `logs/7_review_gate_results.log` |
| 8 | `python code/kingston_review.py --full --channels result/factory_channels_full.json` | Done (29 min) | `factory_channels_full.json`, `logs/8_review_full.log` |

## Stage verification

All 32,768 input words and all 15 projected axes were verified. The circuit was compressed from 15 working wires to 5, with rotation weights {1: 4, 3: 10, 5: 1}.

## Recorded production runs

Raw logical resource fidelity from the IBM Kingston counts: **74.72%**.

| Model | Circuit | Prepare State | Accepted / attempts | Acceptance | Fidelity |
|---|---|---|---:|---:|---:|
| physical | before | \|+⟩ | 2083 / 320000 | 0.651% | 84.49% |
| physical | before | (\|00⟩ + \|11⟩)/√2 | 2037 / 320000 | 0.637% | 88.38% |
| encoded | before | \|+⟩ | 1908 / 300000 | 0.636% | 48.51% |
| encoded | before | (\|00⟩ + \|11⟩)/√2 | 1877 / 300000 | 0.626% | 65.67% |
| physical | after | \|+⟩ | 62426 / 160000 | 39.016% | 93.71% |
| physical | after | (\|00⟩ + \|11⟩)/√2 | 62785 / 160000 | 39.241% | 92.31% |
| encoded | after | \|+⟩ | 19238 / 300000 | 6.413% | 50.63% |
| encoded | after | (\|00⟩ + \|11⟩)/√2 | 18763 / 300000 | 6.254% | 54.99% |

The full-size fresh run (command 8) reproduced every row of this table exactly, with the same accepted counts and fidelities.

## Resources for one accepted output

| Model | Acceptance | Expected attempts | Raw states consumed | Other |
|---|---:|---:|---:|---|
| physical before | 0.651% | 153.62 | 2,304.37 | 61,142.58 native CZs, 9.9936 ms serial |
| physical after | 39.016% | 2.56 | 38.45 | 353.70 native CZs, 0.1009 ms serial |
| encoded before | 0.636% | 157.23 | 2,358.49 | 3,119.70 source preparations at 75.6% yield |
| encoded after | 6.413% | 15.59 | 233.91 | 309.41 source preparations at 75.6% yield |

## Residual error of physical T injection (Bell-state input, 4,096 shots)

Average gate fidelity **99.637%**. Twirled Pauli weights (I, X, Y, Z): 0.99455, 0, 0, 0.00545. Full matrices are in `bell_probe_residual.json`.

## Distance-three logical primitives (1,000,000 shots each)

| Primitive | Infidelity | No-syndrome fraction |
|---|---:|---:|
| H | 0.000267% | 0.9970 |
| S | 0.646067% | 0.9508 |
| CNOT | 3.345920% | 0.7196 |
| idle | 0.154267% | 0.8940 |
| prepZ | 5.220300% | 0.7845 |
| prepX | 3.794100% | 0.7403 |
| measZ | 0.359900% | 0.8789 |
| measX | 0.285400% | 0.8762 |

## Fresh factory samples

Accepted counts and fidelity for each run. Commands 6 and 7 use 4,096 attempts per circuit and prepared state; command 8 uses the archived shot counts and seeds. Command 7 replaces the recorded encoded gate counts with `logical_gates.json`, so only its encoded rows differ from command 6.

| Model | Circuit | Prepare State | 6: `--shots 4096` | 7: `--gate-results` | 8: `--full` |
|---|---|---|---:|---:|---:|
| physical | before | \|+⟩ | 28 · 85.71% | 28 · 85.71% | 2083 · 84.49% |
| physical | before | (\|00⟩ + \|11⟩)/√2 | 32 · 93.75% | 32 · 93.75% | 2037 · 88.38% |
| encoded | before | \|+⟩ | 29 · 50.00% | 24 · 56.25% | 1908 · 48.51% |
| encoded | before | (\|00⟩ + \|11⟩)/√2 | 27 · 60.49% | 29 · 60.92% | 1877 · 65.67% |
| physical | after | \|+⟩ | 1615 · 93.25% | 1615 · 93.25% | 62426 · 93.71% |
| physical | after | (\|00⟩ + \|11⟩)/√2 | 1589 · 92.41% | 1589 · 92.41% | 62785 · 92.31% |
| encoded | after | \|+⟩ | 251 · 51.00% | 277 · 48.19% | 19238 · 50.63% |
| encoded | after | (\|00⟩ + \|11⟩)/√2 | 249 · 51.81% | 254 · 54.86% | 18763 · 54.99% |

With 4,096 attempts, the 15-wire ("before") factories accept only about 30 shots, so their fidelities in columns 6 and 7 carry large sampling error.
