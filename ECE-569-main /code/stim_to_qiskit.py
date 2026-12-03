"""Strict, small Stim-to-Qiskit exporter; simulation noise is rejected."""
from dataclasses import dataclass
import numpy as np
import stim
from qiskit import QuantumCircuit


@dataclass
class Export:
    circuit: QuantumCircuit
    detectors: list
    observables: dict

    def events(self, counts):
        """Evaluate retained record parities; no decoding is implied."""
        result = []
        for bits, frequency in counts.items():
            record = [int(b) for b in bits.replace(' ', '')[::-1]]
            parity = lambda indices: sum(record[i] for i in indices) % 2
            result.append({'count': frequency,
                           'detectors': [parity(x) for x in self.detectors],
                           'observables': {str(k): parity(v) for k, v in self.observables.items()}})
        return result


def export_stim(source):
    source = stim.Circuit(str(source))
    # Fail closed: noise must never silently become executable hardware gates.
    for op in source.flattened():
        if stim.gate_data(op.name).is_noisy_gate and not stim.gate_data(op.name).produces_measurements:
            raise ValueError(f'Remove simulation noise before hardware export: {op.name}')
        if stim.gate_data(op.name).produces_measurements and any(op.gate_args_copy()):
            raise ValueError('Noisy measurements require an explicitly noiseless hardware circuit')
    decomposed = source.decomposed().flattened()
    qc = QuantumCircuit(source.num_qubits, source.num_measurements)
    detectors, observables, record_count = [], {}, 0
    for op in decomposed:
        name, ts = op.name, op.targets_copy()
        if name in ('QUBIT_COORDS', 'SHIFT_COORDS'):
            continue
        if name == 'TICK':
            qc.barrier()
            continue
        if name in ('DETECTOR', 'OBSERVABLE_INCLUDE'):
            if not all(t.is_measurement_record_target for t in ts):
                raise ValueError('Only measurement-record annotations are supported')
            ids = [record_count+t.value for t in ts]
            if not all(0 <= i < record_count for i in ids):
                raise ValueError('Invalid measurement-record reference')
            if name == 'DETECTOR':
                detectors.append(ids)
            else:
                observables.setdefault(int(op.gate_args_copy()[0]), []).extend(ids)
            continue
        if name == 'CX':
            for a, b in zip(ts[::2], ts[1::2]):
                if a.is_measurement_record_target and b.is_qubit_target:
                    index = record_count+a.value
                    if not 0 <= index < record_count:
                        raise ValueError('Invalid feedback reference')
                    with qc.if_test((qc.clbits[index], 1)):
                        qc.x(b.value)
                elif a.is_qubit_target and b.is_qubit_target:
                    qc.cx(a.value, b.value)
                else:
                    raise ValueError('Unsupported CX target')
            continue
        if any(not t.is_qubit_target or t.is_inverted_result_target for t in ts):
            raise ValueError(f'Unsupported target in {op}')
        for t in ts:
            q = t.value
            if name in ('H', 'S', 'S_DAG', 'X', 'Y', 'Z', 'I'):
                getattr(qc, {'S_DAG':'sdg','I':'id'}.get(name, name.lower()))(q)
            elif name == 'R':
                qc.reset(q)
            elif name == 'M':
                qc.measure(q, record_count)
                record_count += 1
            else:
                raise ValueError(f'Unsupported decomposed operation: {name}')
    assert record_count == source.num_measurements
    return Export(qc, detectors, observables)
