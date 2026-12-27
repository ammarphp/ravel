# Repairs that the cards of Delphes and those of mapyde need alike. Each says with its last line whether it took.
# The scale of the jets: the mean momentum that a jet has in the card over that of the true jet, turned round. From QCD jets of 13 TeV with the flavours as they come, no other
# true jet above 7 GeV within 1.0, as the experiments calibrate (arXiv:1607.03663, arXiv:2007.02645), by region of |eta|, radius 0.4 and that of the card as shipped (ATLAS 0.6, CMS 0.5).
# Delphes's own formula made CMS's jets 5% too hard at 30 GeV and 3% at 100, ATLAS's 5% and 2% too soft in the centre and 4% too hard outside.
scale_CMS='(abs(eta) <= 1.5)*(0.9940 + 0.0331*pow(pt/30.0, -1.620)) + (abs(eta) > 1.5)*(abs(eta) <= 2.5)*(1.0013 + 0.0509*pow(pt/30.0, -0.928)) + (abs(eta) > 2.5)*(1.0101 + 0.0740*pow(pt/30.0, -0.766))'
scale_ATLAS='(abs(eta) <= 1.5)*(0.9950 + 0.1850*pow(pt/30.0, -0.814)) + (abs(eta) > 1.5)*(abs(eta) <= 2.5)*(0.9994 + 0.0641*pow(pt/30.0, -0.846)) + (abs(eta) > 2.5)*(1.0117 + 0.0446*pow(pt/30.0, -0.593))'
scale_CMS_shipped='(abs(eta) <= 1.5)*(0.9935 + 0.0469*pow(pt/30.0, -1.477)) + (abs(eta) > 1.5)*(abs(eta) <= 2.5)*(1.0000 + 0.0572*pow(pt/30.0, -0.927)) + (abs(eta) > 2.5)*(1.0048 + 0.0834*pow(pt/30.0, -0.712))'
scale_ATLAS_shipped='(abs(eta) <= 1.5)*(1.0119 + 0.2790*pow(pt/30.0, -0.641)*exp(-pt/185.6)) + (abs(eta) > 1.5)*(abs(eta) <= 2.5)*(0.9986 + 0.0728*pow(pt/30.0, -0.855)) + (abs(eta) > 2.5)*(1.0098 + 0.0119*pow(pt/30.0, -1.280))'
scale() {  # WHICH CARD
  local f=scale_$1
  sed -i -E "/^module EnergyScale JetEnergyScale \{/,/^\}/s@^( *set ScaleFormula) .*@\1 {${!f}}@" "$2"
  [[ $(grep -cF "set ScaleFormula {${!f}}" "$2") == 1 ]]
}
# Delphes drops the jets below 20 GeV before it sets their scale, so in the centre ATLAS's began at 25 GeV. Here the threshold of 20 GeV counts behind the scale.
threshold() {  # CARD
  sed -i -E -e '/^module FastJetFinder FastJetFinder \{/,/^\}/s@^( *set JetPTMin) 20\.0@\1 10.0@' -e 's@^( *)JetEnergyScale *$@&\n\1JetThreshold@' -e 's@ JetEnergyScale/jets@ JetThreshold/jets@' "$1"
  printf '\nmodule Efficiency JetThreshold {\n  set InputArray JetEnergyScale/jets\n  set OutputArray jets\n  set EfficiencyFormula {(pt > 20.0) * 1.0}\n}\n' >> "$1"
  [[ $(grep -cE '^ *JetThreshold$|^ *set JetPTMin 10\.0$|^ *(set|add) (Jet)?InputArray JetThreshold/jets' "$1") == 6 ]]
}
# ATLAS alone. It calibrates its jets to true jets without muons (arXiv:2007.02645), so both go without: with them, b jets came out 5 to 10% too hard. And it sums the missing momentum from
# calibrated objects and tracks (arXiv:1802.08168), not from towers, which made it 4 to 6% too low. Here: tracks, photons, and the hadrons spread until the width in W decays above
# 100 GeV is the published one within 5% (figures 6 and 9). Top pairs stay 10 to 17% too narrow, Z decays without a jet are 10 GeV wide for 8.5 (figure 8). Without the spread W decays would be half as wide.
as_atlas() {  # CARD
  sed -i -E -e '/^module Merger Calorimeter \{/,/^\}/{/MuonMomentumSmearing/d}' -e '/^module FastJetFinder GenJetFinder \{/,/^\}/s@NeutrinoFilter/@MuonlessFilter/@' \
    -e '/^module Merger MissingET \{/,/^\}/s@^( *add InputArray) Calorimeter/towers@\1 HadronSpread/hadrons\n\1 ECal/eflowPhotons\n\1 LeptonFlow/leptons@' \
    -e 's@^( *)MissingET *$@\1HadronFlow\n\1HadronSpread\n\1LeptonFlow\n&@' -e 's@^( *)GenJetFinder *$@\1MuonlessFilter\n&@' "$1"
  cat >> "$1" <<'END'

# the true jets go without muons, as the jets do
module PdgCodeFilter MuonlessFilter {
  set InputArray NeutrinoFilter/filteredParticles
  set OutputArray filteredParticles
  add PdgCode {13}
  add PdgCode {-13}
}

# what the missing momentum is summed from: hadrons, spread to the width that ATLAS publishes, photons, electrons and muons
module Merger HadronFlow {
  add InputArray ChargedHadronFilter/chargedHadrons
  add InputArray HCal/eflowNeutralHadrons
  set OutputArray hadrons
}
module MomentumSmearing HadronSpread {
  set InputArray HadronFlow/hadrons
  set OutputArray hadrons
  set ResolutionFormula {1.8*pow(pt, -0.6)}
}
module PdgCodeFilter LeptonFlow {
  set InputArray EFlowMerger/eflow
  set OutputArray leptons
  set Invert true
  add PdgCode {11}
  add PdgCode {-11}
  add PdgCode {13}
  add PdgCode {-13}
}
END
  [[ $(grep -cE '^ *(MuonlessFilter|HadronFlow|HadronSpread|LeptonFlow)$|^ *(set|add) InputArray (MuonlessFilter/filteredParticles|HadronSpread/hadrons|LeptonFlow/leptons)$' "$1") == 7 ]]
}
# Delphes drops every particle that is born behind the tracker. K0S and Lambda often decay there, so jets came out 3% low, and hard jet events had false missing momentum above 100 GeV
# eight times as often. What is born there now goes into the calorimeter, and leaves no track.
late() {  # CARD
  sed -i -E '/^module ParticlePropagator /,/^\}/ s/^( *)set HalfLength .*/&\n\1set RadiusMax 100000\n\1set HalfLengthMax 100000/' "$1"; [[ $(grep -c '^ *set RadiusMax 100000$' "$1") == 1 ]]
}
