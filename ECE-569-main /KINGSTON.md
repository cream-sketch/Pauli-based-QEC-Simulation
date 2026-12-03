# Kingston 15-to-1 distillation

Begin with `code/kingston_stages.py` for the circuit and `code/kingston_review.py` for the measurements. These two entry points call four supporting files. The nine repository files in this package comprise six Python modules, this guide, the study requirements and a data archive.

| Python file in `code/` | Role |
|---|---|
| `kingston_stages.py` | Builds the original 15-wire circuit, runs the PBC compiler at full width, restricts its output to the five active wires, and exports all three circuits. It verifies all 15 full rotation axes against the encoder on 32,768 basis inputs. |
| `kingston_review.py` | Derives the raw input fidelity from IBM measurement counts. Computes accepted-state fidelities, accept and reject transfer matrices, resource estimates and fresh LightStim results. |
| `pbc_compiler.py` | Existing course compiler. The copy here matches the uploaded course repository. |
| `kingston_noise.py` | Converts Kingston native-gate calibrations and durations into LightStim noise instructions. Its standalone Bell probe measures the residual channel of physical T injection. |
| `kingston_gates.py` | Benchmarks distance-three H, S, CNOT, idle, preparation and readout with calibrated noise, ordinary Stim and syndrome recovery. |
| `kingston_factory.py` | Assembles the routed physical and composed encoded factories for both plus-state and Bell probes. |

## Run the experiment

Use Python 3.12. Unpack at the repository root. These commands work offline after the dependencies are installed.

```sh
python -m pip install -r code/kingston-requirements.txt
python code/kingston_stages.py --circuits circuits
python code/kingston_review.py
python code/kingston_review.py --resources
```

The first script writes three OpenQASM files and a three-page circuit diagram to `circuits/`. The uncompressed PBC program leaves its quantum output available. The two endpoint benchmark files include their final fidelity analyzer. Each factory attempt consumes fifteen raw magic states and uses one reusable injection ancilla.

The default review recomputes the reported metrics from the saved production records. Run the commands below for fresh estimates. The factory rebuilds eight calibrated circuits, checks the instructions against the production inputs when using the original estimates, and samples them with LightStim/Clifft. The full-size run uses the archived shot counts and seeds. The Bell-probe JSON contains subnormalized Pauli transfer matrices in I, X, Y, Z order, indexed by output row and input column.

```sh
python code/kingston_noise.py --shots 4096
python code/kingston_gates.py --shots 1000000 --output logical_gates.json
python code/kingston_review.py --shots 4096 --channels factory_channels.json
```

Use `--gate-results logical_gates.json` with `--shots` to propagate a fresh set of primitive estimates. Use `--full` in place of `--shots 4096` for the full-size factory run. At small shot counts the original factory can have few accepted shots. The review reports an undefined conditional fidelity when none pass.

### File flow

The diagram shows which archive entries each script reads, how the scripts import one another and which files the commands write. Solid arrows read or write a file. Dotted arrows are Python imports. The `--gate-results` arrow is optional.

```mermaid
flowchart LR
    subgraph zip["code/kingston_review_data.zip"]
        diagrams["diagrams/<br/>3 reference .qasm + .pdf"]
        study["study.json"]
        counts["hardware/one_round_counts.json"]
        clifft["circuits/*.clifft<br/>8 production circuits"]
        routed["routed/*.json<br/>patch_* and *_native"]
        physical["hardware/physical.qasm"]
        calib["kingston_calibration.json"]
    end

    subgraph scripts["code/"]
        stages["kingston_stages.py<br/>step 1 + pbc_compiler.py"]
        review["kingston_review.py<br/>steps 2, 3, 6"]
        factory["kingston_factory.py<br/>only with --shots / --full"]
        noise["kingston_noise.py<br/>step 4"]
        gates["kingston_gates.py<br/>step 5"]
    end

    subgraph outputs["Outputs"]
        circuitsdir["circuits/<br/>3 .qasm + diagram .pdf"]
        report["Terminal report<br/>fidelity, resources"]
        channels["factory_channels.json"]
        bell["Terminal JSON<br/>Bell-probe residual PTM"]
        gatejson["logical_gates.json"]
    end

    diagrams --> stages
    study --> stages
    study --> review
    counts --> review
    clifft --> review
    routed --> noise
    physical --> noise
    calib --> noise

    stages -.-> review
    factory -.-> review
    noise -.-> factory
    noise -.-> gates

    stages --> circuitsdir
    review --> report
    review --> channels
    noise --> bell
    gates --> gatejson
    gatejson -. "--gate-results" .-> review
```

## What was measured

The one-round, distance-three raw logical state comes from Kingston job `dc7t5lfm9nnc73d801mg`. The data archive includes the X, Y and Z count histograms and the physical preparation circuit. Postselection kept 740, 715 and 813 of 1,000 shots, respectively. The resulting raw-state fidelity is 74.72%. The factory fidelities are simulations.

| Model | Original 15-wire accepted-state fidelity | Compressed 5-wire accepted-state fidelity |
|---|---:|---:|
| Routed physical factory with scheduled idles | 84.49% | 93.71% |
| Distance-three factory with measured raw logical inputs | 48.51% | 50.63% |

The intermediate 15-wire PBC circuit has ideal verification. The noisy comparison uses the original and compressed endpoints. The physical simulation starts from saved routed operations and the December 2 Kingston calibration snapshot. The encoded model assumes ideal final syndrome extraction and recovery for the primitive benchmarks and independent twirled raw inputs. The standalone idle number uses a 2.18 µs reference window.

`code/kingston_review_data.zip` holds the calibration, routed schedules, experimental counts, reference circuits, diagram and recorded results. Keep it beside the Python modules. The package focuses on the reported experiment using its recorded layout; exploratory pilot scripts and fresh hardware submission are outside this upload.
