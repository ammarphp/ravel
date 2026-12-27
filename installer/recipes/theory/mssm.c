/* One supersymmetric point from an SLHA file: relic density of the lightest neutralino and its spin-independent cross section on the proton. */
#include "../include/micromegas.h"
#include "../include/micromegas_aux.h"
#include "lib/pmodel.h"
int main(int argc, char **argv)
{ int err; double Xf, Omega, pA0[2], pA5[2], nA0[2], nA5[2], Nm = 0.939;
  if (argc < 2 || lesHinput(argv[1])) { printf("cannot read the SLHA file\n"); return 1; }
  VWdecay = 1; VZdecay = 1;
  if (sortOddParticles(NULL)) { printf("no dark matter particle\n"); return 2; }
  printf("Mcdm= %.4f\n", Mcdm);
  Omega = darkOmega(&Xf, 0, 1E-5, &err);
  if (err) printf("darkOmega gives error %d\n", err);  /* the manual says at darkOmega what each number means for the result */
  printf("Omega_h2= %.5f\n", Omega);
  nucleonAmplitudes(CDM[1], pA0, pA5, nA0, nA5);
  printf("sigmaSI_p_pb= %.5E\n", 4 / M_PI * 3.8937966E8 * pow(Nm * Mcdm / (Nm + Mcdm), 2.) * pA0[0] * pA0[0]);
  return err ? 3 : 0; }
