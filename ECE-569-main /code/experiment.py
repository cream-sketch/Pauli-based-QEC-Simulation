"""Preparation and physical T-injection tomography. No credentials in this file."""
import argparse
import json
from pathlib import Path
import numpy as np
import stim
from qiskit import QuantumCircuit, ClassicalRegister, transpile
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime.fake_provider import FakeSherbrooke
from stim_to_qiskit import export_stim

PREP = {'0':'', '1':'X 0', '+':'H 0', '-':'X 0\nH 0',
        '+i':'H 0\nS 0', '-i':'H 0\nS_DAG 0'}
VECTORS = {'0':[0,0,1], '1':[0,0,-1], '+':[1,0,0], '-':[-1,0,0],
           '+i':[0,1,0], '-i':[0,-1,0]}


def build(injection=False, input_state='+', basis='X'):
    if injection:
        # Stim carries only the Clifford skeleton. T is explicit at the boundary;
        # no stabilizer detector claims are made about the magic state.
        skeleton = export_stim(stim.Circuit(PREP[input_state]+'\nH 1'))
        qc = skeleton.circuit
        qc.t(1)
        qc.barrier()
        tail = export_stim(stim.Circuit('CX 0 1\nM 1'))
        qc.add_register(ClassicalRegister(1, 'injection'))
        qc.compose(tail.circuit, qubits=[0,1], clbits=[0], inplace=True)
        with qc.if_test((qc.clbits[0], 1)):
            qc.s(0)
    else:
        qc = export_stim(stim.Circuit('H 0')).circuit
        qc.t(0)
    qc.barrier()
    if basis == 'X':
        qc.h(0)
    elif basis == 'Y':
        qc.sdg(0); qc.h(0)
    elif basis != 'Z':
        raise ValueError(basis)
    qc.add_register(ClassicalRegister(1, 'out'))
    qc.measure(0, qc.clbits[-1])
    qc.metadata = {'kind':'injection' if injection else 'preparation',
                   'input':input_state,'basis':basis}
    return qc


def circuits():
    return ([build(basis=a) for a in 'XY'] +
            [build(True,s,a) for s in PREP for a in 'XYZ'])


def expectation(counts):
    total = sum(counts.values())
    # The output register is added last, so its bit is leftmost in the count string.
    value = sum((1 if bits.replace(' ','')[0]=='0' else -1)*n
                for bits,n in counts.items())/total
    return value, (1-value*value)/total


def analyze(qcs, counts):
    ev = [expectation(c) for c in counts]
    fp = .5+(ev[0][0]+ev[1][0])/(2*np.sqrt(2))
    sp = np.sqrt((ev[0][1]+ev[1][1])/8)
    theta = np.pi/4
    rot = np.array([[np.cos(theta),-np.sin(theta),0],
                    [np.sin(theta),np.cos(theta),0],[0,0,1]])
    fs, variances = [], []
    for j,s in enumerate(PREP):
        target = rot@VECTORS[s]
        values = np.array([ev[2+3*j+k][0] for k in range(3)])
        vars_ = np.array([ev[2+3*j+k][1] for k in range(3)])
        fs.append(float((1+target@values)/2))
        variances.append(float((target**2)@vars_/4))
    return {'preparation_fidelity_estimate':float(fp),
            'preparation_standard_error':float(sp),
            'injection_six_state_average_fidelity_estimate':float(np.mean(fs)),
            'injection_standard_error':float(np.sqrt(sum(variances))/6),
            'injection_input_fidelities':dict(zip(PREP,fs)),
            'caveat':'Unencoded physical experiment; unmitigated SPAM-inclusive estimates. '
                     'Six-state average equals average gate fidelity only for ideal input preparation/readout.',
            'records':[{'metadata':q.metadata,'counts':c} for q,c in zip(qcs,counts)]}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--mode',choices=['ideal','snapshot','hardware'],default='snapshot')
    ap.add_argument('--shots',type=int,default=8192)
    ap.add_argument('--backend')
    ap.add_argument('--layout',type=int,nargs=2,default=[0,1])
    ap.add_argument('--submit',action='store_true')
    ap.add_argument('--output',default='results.json')
    args=ap.parse_args(); qcs=circuits()
    info={'mode':args.mode,'shots_per_circuit':args.shots,'num_circuits':len(qcs)}
    if args.mode=='ideal':
        sim=AerSimulator(method='density_matrix')
        compiled=transpile(qcs,sim)
        res=sim.run(compiled,shots=args.shots,seed_simulator=42).result()
        counts=[res.get_counts(i) for i in range(len(qcs))]
    else:
        if args.mode=='snapshot':
            b=FakeSherbrooke()
            info['calibration_date']=str(b.properties().last_update_date)
        else:
            if not args.backend:
                ap.error('--backend is required; no automatic paid backend selection')
            from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2
            b=QiskitRuntimeService().backend(args.backend)
        compiled=[transpile(q,backend=b,initial_layout=args.layout[:q.num_qubits],
                             optimization_level=1,seed_transpiler=42) for q in qcs]
        info.update(backend=b.name,layout=args.layout,
                    transpiled_depths=[q.depth() for q in compiled])
        if args.mode=='snapshot':
            sim=AerSimulator.from_backend(b,method='density_matrix')
            res=sim.run(compiled,shots=args.shots,seed_simulator=42).result()
            counts=[res.get_counts(i) for i in range(len(qcs))]
        else:
            if not args.submit:
                print(json.dumps({'prepared_only':True,**info},indent=2));return
            sampler=SamplerV2(mode=b,options={'max_execution_time':120})
            job=sampler.run(compiled,shots=args.shots)
            info['job_id']=job.job_id()
            Path(args.output).write_text(json.dumps({'pending':True,**info},indent=2))
            res=job.result()
            counts=[r.join_data().get_counts() for r in res]
    output={**info,**analyze(qcs,counts)}
    Path(args.output).write_text(json.dumps(output,indent=2))
    print(json.dumps({k:v for k,v in output.items() if k!='records'},indent=2))


if __name__=='__main__': main()
