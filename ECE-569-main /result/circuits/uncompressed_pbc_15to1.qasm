OPENQASM 3.0;
include "stdgates.inc";
// Stage 2 of the Kingston 15-to-1 factory. Working wires q[0..14], reusable raw-state ancilla q[15].
// Original numbering. A=q[0], B=q[1], C=q[3], D=q[7], L=q[14].
// q[14] is the quantum output; accept when checks_x and checks_z are both zero.
qubit[16] q;
bit[15] injection;
bit[4] checks_x;
bit[10] checks_z;
// The ten other working wires initialize in |0>.
h q[0];
h q[1];
h q[3];
h q[7];
h q[14];

// T location q[0]. Joint rotation exp(-i*pi*P/8), P = Z[0].
reset q[15];
h q[15];
t q[15];
cx q[0], q[15];
injection[0] = measure q[15];
if (injection[0]) { s q[0]; }

// T location q[1]. Joint rotation exp(-i*pi*P/8), P = Z[1].
reset q[15];
h q[15];
t q[15];
cx q[1], q[15];
injection[1] = measure q[15];
if (injection[1]) { s q[1]; }

// T location q[2]. Joint rotation exp(-i*pi*P/8), P = Z[0] Z[1] Z[2] Z[14].
cx q[0], q[14];
cx q[1], q[14];
cx q[2], q[14];
reset q[15];
h q[15];
t q[15];
cx q[14], q[15];
injection[2] = measure q[15];
if (injection[2]) { s q[14]; }
cx q[2], q[14];
cx q[1], q[14];
cx q[0], q[14];

// T location q[3]. Joint rotation exp(-i*pi*P/8), P = Z[3].
reset q[15];
h q[15];
t q[15];
cx q[3], q[15];
injection[3] = measure q[15];
if (injection[3]) { s q[3]; }

// T location q[4]. Joint rotation exp(-i*pi*P/8), P = Z[0] Z[3] Z[4] Z[14].
cx q[0], q[14];
cx q[3], q[14];
cx q[4], q[14];
reset q[15];
h q[15];
t q[15];
cx q[14], q[15];
injection[4] = measure q[15];
if (injection[4]) { s q[14]; }
cx q[4], q[14];
cx q[3], q[14];
cx q[0], q[14];

// T location q[5]. Joint rotation exp(-i*pi*P/8), P = Z[1] Z[3] Z[5] Z[14].
cx q[1], q[14];
cx q[3], q[14];
cx q[5], q[14];
reset q[15];
h q[15];
t q[15];
cx q[14], q[15];
injection[5] = measure q[15];
if (injection[5]) { s q[14]; }
cx q[5], q[14];
cx q[3], q[14];
cx q[1], q[14];

// T location q[6]. Joint rotation exp(-i*pi*P/8), P = Z[0] Z[1] Z[3] Z[6].
cx q[0], q[3];
cx q[1], q[3];
cx q[6], q[3];
reset q[15];
h q[15];
t q[15];
cx q[3], q[15];
injection[6] = measure q[15];
if (injection[6]) { s q[3]; }
cx q[6], q[3];
cx q[1], q[3];
cx q[0], q[3];

// T location q[7]. Joint rotation exp(-i*pi*P/8), P = Z[7].
reset q[15];
h q[15];
t q[15];
cx q[7], q[15];
injection[7] = measure q[15];
if (injection[7]) { s q[7]; }

// T location q[8]. Joint rotation exp(-i*pi*P/8), P = Z[0] Z[7] Z[8] Z[14].
cx q[0], q[14];
cx q[7], q[14];
cx q[8], q[14];
reset q[15];
h q[15];
t q[15];
cx q[14], q[15];
injection[8] = measure q[15];
if (injection[8]) { s q[14]; }
cx q[8], q[14];
cx q[7], q[14];
cx q[0], q[14];

// T location q[9]. Joint rotation exp(-i*pi*P/8), P = Z[1] Z[7] Z[9] Z[14].
cx q[1], q[14];
cx q[7], q[14];
cx q[9], q[14];
reset q[15];
h q[15];
t q[15];
cx q[14], q[15];
injection[9] = measure q[15];
if (injection[9]) { s q[14]; }
cx q[9], q[14];
cx q[7], q[14];
cx q[1], q[14];

// T location q[10]. Joint rotation exp(-i*pi*P/8), P = Z[0] Z[1] Z[7] Z[10].
cx q[0], q[7];
cx q[1], q[7];
cx q[10], q[7];
reset q[15];
h q[15];
t q[15];
cx q[7], q[15];
injection[10] = measure q[15];
if (injection[10]) { s q[7]; }
cx q[10], q[7];
cx q[1], q[7];
cx q[0], q[7];

// T location q[11]. Joint rotation exp(-i*pi*P/8), P = Z[3] Z[7] Z[11] Z[14].
cx q[3], q[14];
cx q[7], q[14];
cx q[11], q[14];
reset q[15];
h q[15];
t q[15];
cx q[14], q[15];
injection[11] = measure q[15];
if (injection[11]) { s q[14]; }
cx q[11], q[14];
cx q[7], q[14];
cx q[3], q[14];

// T location q[12]. Joint rotation exp(-i*pi*P/8), P = Z[0] Z[3] Z[7] Z[12].
cx q[0], q[7];
cx q[3], q[7];
cx q[12], q[7];
reset q[15];
h q[15];
t q[15];
cx q[7], q[15];
injection[12] = measure q[15];
if (injection[12]) { s q[7]; }
cx q[12], q[7];
cx q[3], q[7];
cx q[0], q[7];

// T location q[13]. Joint rotation exp(-i*pi*P/8), P = Z[1] Z[3] Z[7] Z[13].
cx q[1], q[7];
cx q[3], q[7];
cx q[13], q[7];
reset q[15];
h q[15];
t q[15];
cx q[7], q[15];
injection[13] = measure q[15];
if (injection[13]) { s q[7]; }
cx q[13], q[7];
cx q[3], q[7];
cx q[1], q[7];

// T location q[14]. Joint rotation exp(-i*pi*P/8), P = Z[0] Z[1] Z[3] Z[7] Z[14].
cx q[0], q[14];
cx q[1], q[14];
cx q[3], q[14];
cx q[7], q[14];
reset q[15];
h q[15];
t q[15];
cx q[14], q[15];
injection[14] = measure q[15];
if (injection[14]) { s q[14]; }
cx q[7], q[14];
cx q[3], q[14];
cx q[1], q[14];
cx q[0], q[14];

// Final compiler Clifford is the identity. Herald the factory and leave L available.
h q[0];
checks_x[0] = measure q[0];
h q[1];
checks_x[1] = measure q[1];
h q[3];
checks_x[2] = measure q[3];
h q[7];
checks_x[3] = measure q[7];
checks_z[0] = measure q[2];
checks_z[1] = measure q[4];
checks_z[2] = measure q[5];
checks_z[3] = measure q[6];
checks_z[4] = measure q[8];
checks_z[5] = measure q[9];
checks_z[6] = measure q[10];
checks_z[7] = measure q[11];
checks_z[8] = measure q[12];
checks_z[9] = measure q[13];
