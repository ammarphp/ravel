# Machine-learned models and surrogates

## Scope

Use when a learned model replaces or approximates a calculation: a neural
reweighting, a fast simulation, or an emulator of a likelihood or cross
section. Training a classifier goes to `tagger.md`, a selection learned from
data to `anomaly.md`. Learned unfolding stays in `unfolding.md`.

## Inputs

Training, validation and test samples with their provenance and
independence. The domain covered in features and parameters. The quantity
approximated. Seeds and architecture.

## Actions

- Train in `in-env ml python` (on a graphics card `in-env ml-gpu python`):
  PyTorch, scikit-learn, XGBoost. `$TOOLS/ml/proof/fit.py` shows how a model is
  saved with its inputs and scaling and loaded again.
- Test on independent samples from the true model, never the training
  sample.
- Map performance across the domain and mark where extrapolation begins.
- Check calibration: predicted probabilities or uncertainties against
  observed frequencies or coverage.
- Compare final results with the exact calculation at a few chosen points.
- Check input data/simulation agreement before trusting outputs on data.

## Consult

A direct calculation beats a surrogate when affordable. Consult a
machine-learning specialist when calibration fails, the domain cannot be
covered, or retraining changes the result.

## Decline or stop when

A result depends on a region outside the training domain: the model only guesses there.
Generate training points in it, or cut the region from the result.

## Adverse example

A narrow feature appears in an emulated likelihood. An artefact predicts the
feature moves or vanishes with another seed or architecture and is absent
in direct evaluation there. A real feature persists in both.

## Evidence and downstream effect

Held-out residuals, calibration or coverage plots, the seed spread and the
comparison with the exact calculation. Remedies: retrain with points where residuals are
large, restrict the domain, or carry the residual as an uncertainty into
`inference.md`.
