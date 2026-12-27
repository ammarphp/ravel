/* Real scalar singlet dark matter with Higgs portal: mass M, coupling laSH (the term laSH * S^2 * H^dagger H). Prints the relic density and the cross section on the proton. */
#include "../include/micromegas.h"
#include "../include/micromegas_aux.h"
#include "lib/pmodel.h"
int main(int argc, char **argv)
{ int err; double M, la, Xf, Omega, pA0[2], pA5[2], nA0[2], nA5[2], Nm = 0.939;
  if (argc < 3) return 1;
  sscanf(argv[1], "%lf", &M); sscanf(argv[2], "%lf", &la);
  assignValW("Mdm1", M); assignValW("laSH", la);
  if (sortOddParticles(NULL)) return 2;
  Omega = darkOmega(&Xf, 0, 1E-5, &err);
  if (err) printf("darkOmega gives error %d\n", err);  /* the manual says at darkOmega what each number means for the result */
  printf("Omega_h2= %.5f\n", Omega);
  nucleonAmplitudes(CDM[1], pA0, pA5, nA0, nA5);
  printf("sigmaSI_p_pb= %.5E\n", 4 / M_PI * 3.8937966E8 * pow(Nm * M / (Nm + M), 2.) * pA0[0] * pA0[0]);
  return err ? 3 : 0; }
