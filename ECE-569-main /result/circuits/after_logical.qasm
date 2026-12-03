OPENQASM 3.0;
include "stdgates.inc";
bit[16] c;
qubit[6] q;
reset q[0];
reset q[1];
reset q[2];
reset q[3];
reset q[4];
h q[0];
h q[1];
h q[2];
h q[3];
h q[4];
barrier q[4];
t q[0];
t q[1];
t q[2];
t q[3];
cx q[0], q[4];
cx q[1], q[4];
reset q[5];
h q[5];
t q[5];
cx q[4], q[5];
c[0] = measure q[5];
if (c[0]) {
  s q[4];
}
cx q[1], q[4];
cx q[0], q[4];
cx q[0], q[4];
cx q[2], q[4];
reset q[5];
h q[5];
t q[5];
cx q[4], q[5];
c[1] = measure q[5];
if (c[1]) {
  s q[4];
}
cx q[2], q[4];
cx q[0], q[4];
cx q[1], q[4];
cx q[2], q[4];
reset q[5];
h q[5];
t q[5];
cx q[4], q[5];
c[2] = measure q[5];
if (c[2]) {
  s q[4];
}
cx q[2], q[4];
cx q[1], q[4];
cx q[0], q[2];
cx q[1], q[2];
reset q[5];
h q[5];
t q[5];
cx q[2], q[5];
c[3] = measure q[5];
if (c[3]) {
  s q[2];
}
cx q[1], q[2];
cx q[0], q[2];
cx q[0], q[4];
cx q[3], q[4];
reset q[5];
h q[5];
t q[5];
cx q[4], q[5];
c[4] = measure q[5];
if (c[4]) {
  s q[4];
}
cx q[3], q[4];
cx q[0], q[4];
cx q[1], q[4];
cx q[3], q[4];
reset q[5];
h q[5];
t q[5];
cx q[4], q[5];
c[5] = measure q[5];
if (c[5]) {
  s q[4];
}
cx q[3], q[4];
cx q[1], q[4];
cx q[0], q[3];
cx q[1], q[3];
reset q[5];
h q[5];
t q[5];
cx q[3], q[5];
c[6] = measure q[5];
if (c[6]) {
  s q[3];
}
cx q[1], q[3];
cx q[0], q[3];
cx q[2], q[4];
cx q[3], q[4];
reset q[5];
h q[5];
t q[5];
cx q[4], q[5];
c[7] = measure q[5];
if (c[7]) {
  s q[4];
}
cx q[3], q[4];
cx q[2], q[4];
cx q[0], q[3];
cx q[2], q[3];
reset q[5];
h q[5];
t q[5];
cx q[3], q[5];
c[8] = measure q[5];
if (c[8]) {
  s q[3];
}
cx q[2], q[3];
cx q[0], q[3];
cx q[1], q[3];
cx q[2], q[3];
reset q[5];
h q[5];
t q[5];
cx q[3], q[5];
c[9] = measure q[5];
if (c[9]) {
  s q[3];
}
cx q[2], q[3];
cx q[1], q[3];
cx q[0], q[4];
cx q[1], q[4];
cx q[2], q[4];
cx q[3], q[4];
reset q[5];
h q[5];
t q[5];
cx q[4], q[5];
c[10] = measure q[5];
if (c[10]) {
  s q[4];
}
cx q[3], q[4];
cx q[2], q[4];
cx q[1], q[4];
cx q[0], q[4];
h q[0];
c[11] = measure q[0];
h q[1];
c[12] = measure q[1];
h q[2];
c[13] = measure q[2];
h q[3];
c[14] = measure q[3];
barrier q[0], q[1], q[2], q[3], q[4], q[5];
barrier q[4];
t q[4];
h q[4];
c[15] = measure q[4];
