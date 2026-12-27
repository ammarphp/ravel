# pythia8-config upper-cases its options with awk. A recorded run has no awk (/usr/bin/awk points into /etc/alternatives, which it does not
# see), so pythia8-config printed nothing there and MadGraph's shower for NLO events was linked without HepMC. Bash does the same alone.
sed -i "s/VAR=\$(echo \${VAR#--} | awk '{print toupper(\$0)}');/VAR=\${VAR#--}; VAR=\${VAR^^};/" "$T/bin/pythia8-config"
if grep -n awk "$T/bin/pythia8-config"; then echo "pythia8-config still calls awk"; exit 1; fi
[[ $("$T/bin/pythia8-config" --hepmc2) == *-lHepMC* ]]
