# Train a classifier and use it in a later step

## The request

> Train a classifier that separates hadronically decaying top-quark jets with transverse momentum above 500 GeV from light-quark and gluon jets in simulated 13 TeV events, report its background rejection at 50% signal efficiency on an independent test sample, then use it in a later step to select events of a 2 TeV resonance decaying to two top quarks and give the signal efficiency and background yield for 140 fb-1, and deliver the trained classifier as a program that others can run.

## The command

    ravel -w ~/studies/top-tagger ask "Train a classifier that separates hadronically decaying top-quark jets with transverse momentum above 500 GeV from light-quark and gluon jets in simulated 13 TeV events, report its background rejection at 50% signal efficiency on an independent test sample, then use it in a later step to select events of a 2 TeV resonance decaying to two top quarks and give the signal efficiency and background yield for 140 fb-1, and deliver the trained classifier as a program that others can run." --profiles ~/ravel-install/site/normal.json --checkins

`normal.json` allows 12 hours. Training runs on the processors of the machine. On a cluster with GPUs, copy the `training` profile from the installation's `site/examples.json` into `normal.json` and add `"training"` to `tools`: see [a GPU](../../docs/machines.md#a-gpu).

## The stops

1. **Check-in 1.** The samples to generate, the jet inputs, the network or tree model, how training, validation and test events are kept apart, and the assumptions, such as the shower and the detector card.
2. **Check-in 2.** One part of a published figure redrawn beside the original, when the study has one to compare with. Otherwise check-in 1 gives the reason. `--file` hands in a published figure of your choice.

## What comes out

| File | Content |
|---|---|
| `report.md`, `result.json` | the rejection at 50% signal efficiency on the test sample, the selection of the later step, its signal efficiency and background yield |
| the figures | named at check-in 1, such as the ROC curve and the classifier output for signal and background |
| the classifier | one `.zip` with its start command, its list of software, a description of input and output, the trained weights with their input order and scaling, and a small test input |
| `paper.pdf`, `paper.zip` | the short paper and its source |
