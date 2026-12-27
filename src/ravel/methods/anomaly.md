# Searches without a signal model

## Scope

Use when the selection is learned from the data, or many selections are tried,
with no one signal in mind. A bump fit goes to `resonance.md`, supervised
training to `tagger.md`, limits to `search.md`.

## Actions

- **Fix first**: mass windows, features, network, cuts as fixed fractions of
  events, background fit, number of trials.
- **Never score an event with a network that saw it.** Split the data into k
  random parts. Train on k − 2, choose the network on one, score the last,
  rotate. Cut on the fraction kept in each part, since raw scores of two
  networks do not compare. Keep copies of one event in one part.
- **Features must not know the mass.** Train window against sidebands on background,
  each sideband with the same total weight. If it beats chance, divide the
  dependence out, decorrelate, or interpolate the sideband density into the window
  and train against that.
- **Background** comes from the sidebands after the cut, with the fit's
  statistical uncertainty. Choose and test its function as in `resonance.md`.
- **Nothing gives nothing**: run the whole chain, training included, on many
  background samples (simulation, inverted cut, pseudo-data). Significances
  must have mean 0 and width 1. With few expected events they do not, so compare
  the number of small p-values with chance. One sample is no test.
- **A signal is found**: inject several types and sizes, retrain each time, and
  plot significance after the cut against before. Report what is missed.
- **Trials**: give the local value and the global one, from pseudo-experiments
  that repeat the whole search. Multiplying by the number of cuts is only a
  bound. Otherwise confirm the region on untouched data.
- **Limits** belong to a signal and a rate: the efficiency depends on how much
  signal was trained on. Inject and retrain at each rate. Exclude no rate below
  the one injected.

## Decline or stop when

- Background samples give more small p-values than chance. Any excess is then worth
  nothing: find the leak before you quote one.
- The background is simulation alone, with no uncertainty on rates and false
  objects. Then the simulation is tested. Add them, and remove one known process to
  show that the search finds it.
- The signal is too rare to train on. Give the result of a plain cut.

## Adverse examples

- A network was applied to the events it trained on. Every background sample
  showed an enormous excess. With five parts the mean was zero.
- A feature followed the mass: even split correctly, a third passed 3σ.
- Twenty windows with ten cuts each: one background sample in five to eight
  passed 3σ.

## Expected evidence and downstream effect

Spectrum before and after the cut, background significances, injection curve,
local and global value. An excess is a region to test on new data.
