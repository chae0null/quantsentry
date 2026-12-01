# EXP46 PREREGISTRATION: software execution smoke, NOT detector accuracy.
# One new benign bd/proj_new pair (rep700) and clean135M; exact exp47 factory
# recipe: full-Q surrogate,48 training/24 heldout controls,batch3,24 target tokens,
# S1=300/S2=400. Freeze all deployment validity before any detector scan.
# Q0 all3 inspections have6 distinct inputs and >=2 eligible candidates per phase.
# Q1 no factory/archive/hash/load/inspection errors. Report validity failures;
# do not tune or select canaries. Normal calibration is NOT fit with one reference.
# Exp47 protocol and corroboration score are already frozen before these results.
from qs_exp47_runner import run

if __name__=='__main__':run(smoke=True)
