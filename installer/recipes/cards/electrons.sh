# electrons ATLAS|CMS < CARD > NEW CARD: a detector card in which a hard electron has the energy of its shower in the calorimeter.
# Delphes' cards give an electron the momentum of its track, known to 40% at 300 GeV, and make a photon of what a low track leaves in the calorimeter: one electron in seven
# lacks more than 30%. An experiment measures a hard electron with the calorimeter, together with what it radiated (arXiv:2012.06888). So here: the better of track
# and calorimeter, and the photons within 0.05 added. The calorimeter: CMS as in the card; ATLAS 10.1%/sqrt(E) and a constant of 1 to 1.5% (arXiv:1908.00005).
electrons() {
  local calo='sqrt((0.01 + 0.005*(abs(eta) > 1.5))^2 + 0.101^2/energy)'
  [[ $1 == ATLAS ]] || calo='((abs(eta) <= 1.5)*(1 + 0.64*eta^2) + (abs(eta) > 1.5)*(2.16 + 5.6*(abs(eta) - 2)^2)) * sqrt(0.008^2 + 0.11^2/energy + 0.40^2/energy^2)'
  sed -E -e "/ ElectronMomentumSmearing \{/,/^\}/{s@sqrt\([^)]*\)@min(&, $calo)@;s@formula for electrons@&: the better of track and calorimeter (arXiv:2012.06888, arXiv:1908.00005)@}" \
    -e '/ PdgCodeFilter ElectronFilter \{/,/^\}/c module LeptonDressing ElectronFilter {\n  # the photons at the place of an electron are its own\n  set CandidateInputArray ElectronMomentumSmearing/electrons\n  set DressingInputArray ECal/eflowPhotons\n  set DeltaRMax 0.05\n  set OutputArray electrons\n}'
}
