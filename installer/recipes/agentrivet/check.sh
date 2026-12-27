#!/bin/bash
# The readiness check of AgentRivet: its whole round with a stand-in for the model, for a measurement and for a search. No network.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
session() { echo "{\"command\": [\"python3\", \"$here/model.py\"], \"env\": [\"PATH\", \"HOME\"], \"folder\": \"$PWD/asked\", \"end\": $(($(date +%s)+$1))}"; }  # its turn ends after so many seconds
export PYTHONPATH=$here/lib RAVEL_MODEL=$(session 86400)
mkdir draft search; cp "$here/memory.json" draft/; cp "$here/search.json" search/memory.json
# Which of two drafts is handed over: here over published at the end, with its error, and what is open. A correction makes the rows right and the end wrong; another one makes both better; two are equal at the end
PYTHONPATH=$here/lib:$here/../lib:$here/.. in-env main python3 -c '
import search
draft = lambda open, *ends: dict(held=dict(a=dict(ends=ends)), open=open)
assert search.best([draft(5, (.97, .03), (1., .02), (1.12, .05), (1.17, .08)), draft(1, (1., .03), (1.07, .03), (1.27, .05), (1.23, .07))]) == 0, "a fit"
assert search.best([draft(13, (1.23, .03), (1.56, .06), (1.2, .04), (1.21, .02)), draft(5, (1.09, .03), (1.34, .06), (1.06, .04), (1.05, .02))]) == 1, "a loss"
assert search.best([draft(4, (1.03, .05)), draft(2, (.95, .05)), dict(held={}, open=1)]) == 1, "equal at the end"
assert search.best([draft(0, (.97, .01)), draft(1)]) == 0 and search.best([draft(2, (0., .01)), dict(held={}, open=1)]) == 0, "nothing to compare"
assert search.ends(draft(0, (.5, .04))["held"]) == "a 0.50 +- 0.04", "the error is already that of the ratio"
# The share of all events over the end of the cut table: 0.30 and 0.35 at two masses is a filter, and the row by which it is passed cannot be compared; 0.30 at both is a branching fraction, and the row is wrong. Without a named row our events passed the filter too, so the share of all events does not hold for them
sample = lambda name, end, whole: search.Sample(name=name, made="", counts="", filtered=2, whole={3: whole}, rows=[dict(printed=str(x), asks="", left=x) for x in (10000, 5000, end)])
seen = {"_EVTCOUNT": (1e4, 1e4), "cut_a300_01": (1e4, 1e4), "cut_a300_02": (2500., 2500.), "cut_a300_03": (500., 500.)}
for whole, marks, apart, row in ((.07007, "x x", 0, 2), (.06006, "! !x", 2, 2), (.07007, "! xx", 1, None)):
    one = sample("a300", 1000, .03003).model_copy(update=dict(passed=dict(SR=.03003) if whole < .07 or not row else {}, filtered=row))
    found = search.held(one, seen, *search.divided([one, sample("a500", 2000, whole)])["a300"])
    assert "".join(found["marks"]) == marks and len(found["apart"]) == apart and bool(found["ends"]) == (apart == 2), found["table"]'
agentrivet 2001.00001 draft > a.log 2>&1 || { tail a.log; exit 1; }
grep -q "4 drafts. Compiled" a.log || { tail a.log; exit 1; }  # one, one after the reviewer of the physics, one after the compiler, one after Rivet could not start it
RIVET_ANALYSIS_PATH=$PWD/draft: rivet -q -a TEST_2020_I1 -o t.yoda "$here/event.hepmc" > r.log 2>&1 || { tail r.log; exit 1; }
in-env rivet python -c '
import yoda
bins = [b.sumW() for b in yoda.read("t.yoda")["/RAW/TEST_2020_I1/pt"].bins()]
assert bins == [0, 2, 0], bins'
# The search. The stand-in also makes the sample of its authors: many times the same event. The first draft loses all of them at the last cut, and the comparison with the published
# rows brings it back. A condition of the paper that the code leaves out goes back as well, also when every number agrees; what no particle can answer stands on the result page. First in a turn that ends soon: one comparison, and the draft is handed over with its open row, also when nobody says why it parts. The same command goes on from there.
RAVEL_MODEL=$(session 600) agentrivet 2001.00001 search > l.log 2>&1 || { tail l.log; exit 1; }
[[ $(grep -c "^# Draft" search/TEST_2020_I1_check.txt) == 1 ]] && grep -q "goes on from here" search/TEST_2020_I1_result.txt && grep -q "Nobody has given a reason" search/TEST_2020_I1_result.txt && grep -q "1 are too rare.*of other: 1 rows part" search/TEST_2020_I1_result.txt || { tail l.log; exit 1; }
agentrivet 2001.00001 search --events signal=search/signal.hepmc > s.log 2>&1 || { tail s.log; exit 1; }
[[ $(grep -c "^# Draft" search/TEST_2020_I1_check.txt) == 4 ]] && grep -q "^! 3. (of 2) both above 40 GeV" search/TEST_2020_I1_check.txt && grep -q " 0 rows part, 1 conditions are left out" search/TEST_2020_I1_check.txt &&
  grep -q " 0 rows part" search/TEST_2020_I1_result.txt && grep -q "distance to the vertex" search/TEST_2020_I1_result.txt && grep -q "^? region RARE" search/TEST_2020_I1_result.txt && grep -q " 1 are too rare" search/TEST_2020_I1_result.txt && grep -q "here over published: signal 1.00 .* and 2.00 .* without the 1 numbers .* With them: signal 1.00 .* and 1.00" search/TEST_2020_I1_result.txt && grep -q "about them: 0. (all events)" search/TEST_2020_I1_result.txt && grep -q "of this one: signal 1. So both count all events" search/TEST_2020_I1_result.txt && grep -q "marked ? is not checked" search/TEST_2020_I1_result.txt && grep -q "charge()\*muons" search/TEST_2020_I1.cc || { cat search/TEST_2020_I1_check.txt; tail s.log; exit 1; }
echo "a draft of AgentRivet, corrected after the compiler refused it and after Rivet could not start it, counts the two muons of an event; the draft of a search was corrected after the published cut table did not come out and after a condition was left out"
