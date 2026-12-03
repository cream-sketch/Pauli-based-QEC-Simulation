OPENQASM 3.0;
include "stdgates.inc";
bit[30] c;
qubit[16] q;
reset q[0];
reset q[1];
reset q[2];
reset q[3];
reset q[4];
reset q[5];
reset q[6];
reset q[7];
reset q[8];
reset q[9];
reset q[10];
reset q[11];
reset q[12];
reset q[13];
reset q[14];
h q[0];
h q[1];
h q[3];
h q[7];
h q[14];
barrier q[14];
cx q[0], q[2];
cx q[1], q[2];
cx q[14], q[2];
cx q[0], q[4];
cx q[3], q[4];
cx q[14], q[4];
cx q[1], q[5];
cx q[3], q[5];
cx q[14], q[5];
cx q[0], q[6];
cx q[1], q[6];
cx q[3], q[6];
cx q[0], q[8];
cx q[7], q[8];
cx q[14], q[8];
cx q[1], q[9];
cx q[7], q[9];
cx q[14], q[9];
cx q[0], q[10];
cx q[1], q[10];
cx q[7], q[10];
cx q[3], q[11];
cx q[7], q[11];
cx q[14], q[11];
cx q[0], q[12];
cx q[3], q[12];
cx q[7], q[12];
cx q[1], q[13];
cx q[3], q[13];
cx q[7], q[13];
cx q[0], q[14];
cx q[1], q[14];
cx q[3], q[14];
cx q[7], q[14];
reset q[15];
h q[15];
t q[15];
cx q[0], q[15];
c[0] = measure q[15];
if (c[0]) {
  s q[0];
}
reset q[15];
h q[15];
t q[15];
cx q[1], q[15];
c[1] = measure q[15];
if (c[1]) {
  s q[1];
}
reset q[15];
h q[15];
t q[15];
cx q[2], q[15];
c[2] = measure q[15];
if (c[2]) {
  s q[2];
}
reset q[15];
h q[15];
t q[15];
cx q[3], q[15];
c[3] = measure q[15];
if (c[3]) {
  s q[3];
}
reset q[15];
h q[15];
t q[15];
cx q[4], q[15];
c[4] = measure q[15];
if (c[4]) {
  s q[4];
}
reset q[15];
h q[15];
t q[15];
cx q[5], q[15];
c[5] = measure q[15];
if (c[5]) {
  s q[5];
}
reset q[15];
h q[15];
t q[15];
cx q[6], q[15];
c[6] = measure q[15];
if (c[6]) {
  s q[6];
}
reset q[15];
h q[15];
t q[15];
cx q[7], q[15];
c[7] = measure q[15];
if (c[7]) {
  s q[7];
}
reset q[15];
h q[15];
t q[15];
cx q[8], q[15];
c[8] = measure q[15];
if (c[8]) {
  s q[8];
}
reset q[15];
h q[15];
t q[15];
cx q[9], q[15];
c[9] = measure q[15];
if (c[9]) {
  s q[9];
}
reset q[15];
h q[15];
t q[15];
cx q[10], q[15];
c[10] = measure q[15];
if (c[10]) {
  s q[10];
}
reset q[15];
h q[15];
t q[15];
cx q[11], q[15];
c[11] = measure q[15];
if (c[11]) {
  s q[11];
}
reset q[15];
h q[15];
t q[15];
cx q[12], q[15];
c[12] = measure q[15];
if (c[12]) {
  s q[12];
}
reset q[15];
h q[15];
t q[15];
cx q[13], q[15];
c[13] = measure q[15];
if (c[13]) {
  s q[13];
}
reset q[15];
h q[15];
t q[15];
cx q[14], q[15];
c[14] = measure q[15];
if (c[14]) {
  s q[14];
}
cx q[7], q[14];
cx q[3], q[14];
cx q[1], q[14];
cx q[0], q[14];
cx q[7], q[13];
cx q[3], q[13];
cx q[1], q[13];
cx q[7], q[12];
cx q[3], q[12];
cx q[0], q[12];
cx q[14], q[11];
cx q[7], q[11];
cx q[3], q[11];
cx q[7], q[10];
cx q[1], q[10];
cx q[0], q[10];
cx q[14], q[9];
cx q[7], q[9];
cx q[1], q[9];
cx q[14], q[8];
cx q[7], q[8];
cx q[0], q[8];
cx q[3], q[6];
cx q[1], q[6];
cx q[0], q[6];
cx q[14], q[5];
cx q[3], q[5];
cx q[1], q[5];
cx q[14], q[4];
cx q[3], q[4];
cx q[0], q[4];
cx q[14], q[2];
cx q[1], q[2];
cx q[0], q[2];
h q[0];
c[15] = measure q[0];
h q[1];
c[16] = measure q[1];
h q[3];
c[17] = measure q[3];
h q[7];
c[18] = measure q[7];
c[19] = measure q[2];
c[20] = measure q[4];
c[21] = measure q[5];
c[22] = measure q[6];
c[23] = measure q[8];
c[24] = measure q[9];
c[25] = measure q[10];
c[26] = measure q[11];
c[27] = measure q[12];
c[28] = measure q[13];
barrier q[0], q[1], q[2], q[3], q[4], q[5], q[6], q[7], q[8], q[9], q[10], q[11], q[12], q[13], q[14], q[15];
barrier q[14];
t q[14];
h q[14];
c[29] = measure q[14];
