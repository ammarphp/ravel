# The package of Delphes leaves out what its cards for CLIC, ILC and a muon collider call, so Delphes stopped at them. Its source of the same version has it.
tar xzf "$D"/src/delphes-28658365abeb.tar.gz -C "$T" --strip-components=1 --wildcards '*/cards/CLIC' '*/cards/ILCgen' '*/cards/MuonCollider'
# A Delphes card without a seed smears with new random numbers in every run, so nobody could calculate a result again. So each card has one, and it gives way to a
# seed that stands before it: programs set their own in front of a card, and the card overruled them, so that all their parallel jobs drew the same numbers.
for card in "$T"/cards/*.tcl; do
  grep -q "^ *set RandomSeed" "$card" || sed -i '1i set RandomSeed 1' "$card"
  sed -i -E 's/^ *(set RandomSeed [0-9]+).*/if {[info exists RandomSeed]} {set SeedBefore $RandomSeed}\n\1\nif {[info exists SeedBefore]} {set RandomSeed $SeedBefore}/' "$card"
  grep -q '^if {\[info exists SeedBefore\]}' "$card"
done
