"""New particles that leave no trace, in a Delphes card. Changes the card in place.
    python3 $TOOLS/cards/invisible.py CARD.tcl [CODE ...]     without a code: all of CODES below, as RAVEL's own cards have them
Delphes measures a stable particle that its card does not name as a hadron, with all of its energy. The cards it comes with name neutrinos and neutralinos alone:
a gravitino, a sneutrino or dark matter of 500 GeV became a jet, and half of the missing momentum was gone. Here each code gets a row of zeros in every calorimeter, is
kept from the tracker (the table of Delphes gives 52 and 55 a charge), and from the true jets and the true missing momentum, together with the neutralinos."""
import re, sys

# The neutral particles without colour of all installed models, as far as the table of Delphes knows them: any other code never reaches its detector. 51 to 60 are the
# codes that the numbering scheme keeps for dark matter. Not 61 and 62, a doubly charged Higgs boson there.
CODES = [18, 28, 29, 32, 35, 36, 39, *range(51, 61), 66, 1000012, 1000014, 1000016, 1000039, 2000012, 2000014, 2000016]
NEUTRALINOS = [1000022, 1000023, 1000025, 1000035, 1000045]


def main(path, *codes):
    codes = [abs(int(c)) for c in codes] or CODES
    text, found = open(path).read(), {}

    def change(name, pattern, f):
        nonlocal text
        text, found[name] = re.subn(pattern, f, text, flags=re.M | re.S)

    def zeros(m):
        body = re.sub(rf"\n *add EnergyFraction \{{-?({'|'.join(map(str, codes))})\}} [^\n]*", "", m[0])
        row = re.search(r"\n( *)add EnergyFraction \{12\} (\{[^}]*\})", body)  # as the card writes its neutrinos
        return body[:row.end()]+"".join(f"\n{row[1]}add EnergyFraction {{{c}}} {row[2]}" for c in codes)+body[row.end():]

    def named(m, more=()):
        have = {int(c) for c in re.findall(r"\{(-?\d+)\}", m[0])}
        return m[0][:-1]+"".join(f"  add PdgCode {{{c}}}\n" for k in (*codes, *more) for c in (k, -k) if c not in have)+"}"

    change("calorimeter", r"^module (?:Simple|DualReadout)?Calorimeter .*?^\}", zeros)
    change("true missing momentum", r"^module PdgCodeFilter NeutrinoFilter \{.*?^\}", lambda m: named(m, NEUTRALINOS))
    if "module PdgCodeFilter InvisibleFilter {" not in text:
        change("tracker", r"^(module ParticlePropagator (\S+) \{.*?\n *set InputArray )(\S+)", lambda m: "# new particles that leave no trace\nmodule PdgCodeFilter InvisibleFilter {\n"
               f"  set InputArray {m[3]}\n  set OutputArray stableParticles\n}}\n\n{m[1]}InvisibleFilter/stableParticles")
        change("order of the modules", r"^( *)(ParticlePropagator\s*)$", r"\1InvisibleFilter\n\1\2")
    change("filter", r"^module PdgCodeFilter InvisibleFilter \{.*?^\}", named)
    if missing := [k for k, n in found.items() if not n]:
        sys.exit(f"{path}: no {', no '.join(missing)} found where it stands in the ATLAS and CMS cards of Delphes. Nothing is changed.")
    open(path, "w").write(text)


main(*sys.argv[1:])
