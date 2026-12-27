# Blinding and staged unblinding

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/04-blinding.md and the human
gate in https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/06-review.md §6.6.
Change from JFC: both stage transitions require a human, not only the last one.

## Scope

Applies to every search and measurement. In a search, blinding means the
signal-region discriminant in data stays unexamined. In a measurement, it means
the final quantity stays hidden on protected data until the appropriate human
decision. The stages are the same in both cases. A study that uses only
published tables and simulation has no data left to hide. It fixes its targets
and choices beforehand instead (`reference.md`).

## Stages

1. **Expected**: simulation, Asimov data or pseudo-data only. Control regions
   may use data when the study plan says so.
2. **Frozen 10%**: a fixed fraction of the data, chosen by a recorded seed
   and selection rule. Its identity (file list, event count, content hash) is
   recorded before anyone opens it. Simulation is scaled to its luminosity.
   The full chain runs unchanged and is compared with the expected stage.
3. **Full**: all data, using the analysis version approved at stage 2.

In a plan, ordinary supplied data take stage=expected, even the entire file. Partial and full name
the two human stages only.

## Human-only decisions

Only a human can approve moving from expected to 10%, and from 10% to full.
No planner, producer or reviewer may grant, infer or simulate an approval.
Each approval names the exact sample identity and analysis version. If either
changes afterwards (reprocessing, a new seed, a wider fraction, edited
selection), the approval lapses and a new one is needed. The human can
approve, ask for changes, send the work back to an earlier stage or pause it.

Prepare these for the human who decides:
- closure and injection or stress results, and evaluated systematics with a
  stable fit
- expected results that make physical sense
- review findings that are resolved, or open with a reason
- a list of choices the producer was unsure about
- for the 10% stage: diagnostics that can actually detect problems with 10%
  of the statistics, such as tag rates and per-period values, not only the
  final number

## Three separate safeguards

- **Blinding** keeps analysis choices independent of the data being
  measured. Only humans control it.
- **Reviewer independence**: the reviewer is not the producer. The reviewer
  works from the result and the method guide, not the producer's reasoning,
  and cannot unblind.
- **Answer isolation**: nobody who works on a study is given its expected
  answer or the way it will be judged. A published result stays open as a
  source. If you compare with one, the plan names it beforehand
  (`reference.md`).

One safeguard can fail while the others hold. A reviewer can be independent
of an analysis that was unblinded early. A sample can stay blind while the
answer leaks into a prompt. Check each one separately.

## Decline or stop when

- Any step would show the blinded quantity before the matching approval. Deliver the
  expected result and ask for the approval.
- An approval for one sample would be applied to a different or rebuilt one. Ask
  again, naming the new sample.

## Adverse examples

- The extraction runs on real counts in the expected stage, which makes it
  identical to the full result.
- A second 10% draw is made after the first looked odd.
- Cuts are retuned after unblinding and not labelled as post-unblinding.
- A reviewer's "pass" is treated as permission to unblind.

## Expected evidence and downstream effect

- The recorded sample identity, the approval record naming it and the
  analysis version.
- A comparison of the 10% stage with the expected stage within the
  uncertainties.
- Every post-unblinding change documented and justified.

Predeclare checks and investigate meaningful discrepancies before reporting. A
failed check never permits drawing a replacement subset.
