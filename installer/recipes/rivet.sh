# Rivet, YODA, Pythia, HepMC3 and Contur come from conda-forge. Contur compiles its own routines and writes its lists at the first start: that is this line.
use rivet
test -f "$CONTUR_USER_DIR/analysis-list"
# The search for semi-visible jets, ATLAS 2305.18037. ATLAS sorts its events by the difference of two jets' distances from the missing momentum (HEPData
# ins2663256, table 1: "max phi - min phi"), the routine by the angle between the jets; and it drops an event for any lepton in a jet, where ATLAS counts
# isolated ones: 19 to 57% of the published signals. Rivet, and Contur with it, looks into the folder of Contur's own routines before its own.
f=$T/share/Rivet/ATLAS_2023_I2663256.cc
sed -i 's/ lfs(FinalState(\(Cuts::.*GeV\)));$/ lfs(PromptFinalState(\1, TauDecaysAs::PROMPT, MuDecaysAs::PROMPT));/; s/ difphi = deltaPhi(svj, antisvj);$/ difphi = maxphi - minphi;/
  s|^#include "Rivet/Projections/FinalState.hh"$|&\n#include "Rivet/Projections/PromptFinalState.hh"|' $f; test "$(grep -c 'PromptFinalState\| difphi = maxphi - minphi;$' $f)" = 3
rivet-build "$CONTUR_USER_DIR/RivetCorrected.so" $f
# The measurements that Rivet holds, as lines of the one table of published analyses. Every other framework writes a file of the same name and form.
python - "$T/analyses.tsv" <<'END'
import re, sys, rivet
with open(sys.argv[1], "w") as out:
    print("framework", "analysis", "experiment", "paper", "TeV", "fb-1", "title", sep="\t", file=out)
    for name in sorted(rivet.AnalysisLoader.analysisNames()):
        a = rivet.AnalysisLoader.getAnalysis(name)
        paper = re.findall(r"arXiv: ?([\w.-]+/?\d*)", " ".join(a.references())) or ["INSPIRE " + a.inspireID()]
        tev = ",".join(f"{e/1000:g}" for e in a.allowedEnergies())
        lumi = a.luminosityfb()
        status = "" if a.status().startswith("VALIDATED") else f" [{a.status()}]"
        print("rivet", name, a.experiment(), paper[0], tev, lumi, " ".join(a.summary().split()) + status, sep="\t", file=out)
END
test "$(wc -l < "$T/analyses.tsv")" -gt 1000
# Searches that no framework here can run, so that a worker who looks for one learns that, and where its data are.
grep -P '^none\t' "$SRC/recipes/searches.tsv" >> "$T/analyses.tsv"
install -m 755 "$SRC/"{find-analysis,rivet-tables} "$TOOLS/bin/"
