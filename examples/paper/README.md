# From one sentence to a short paper

## The request

> Predict the dilepton invariant-mass spectrum of Drell-Yan production in proton-proton collisions at 13 TeV from 50 GeV to 3 TeV at next-to-leading order in QCD, with scale and PDF uncertainties, compare it with the published measurements, and draw the spectrum with its ratio to the data.

## The command

    ravel -w ~/studies/drell-yan ask "Predict the dilepton invariant-mass spectrum of Drell-Yan production in proton-proton collisions at 13 TeV from 50 GeV to 3 TeV at next-to-leading order in QCD, with scale and PDF uncertainties, compare it with the published measurements, and draw the spectrum with its ratio to the data." --profiles ~/ravel-install/site/normal.json --checkins

`normal.json` allows 12 hours.

## The two stops

    ravel -w ~/studies/drell-yan checkin ~/pages/drell-yan

1. **Check-in 1.** Read `check-in-1.md`: the parts of the request, the published figures found, the steps and the numbered assumptions, such as the PDF set and the scale choice. Answer with the number on the page:

       ravel -w ~/studies/drell-yan approve PAGE "Go."

2. **Check-in 2.** Read `check-in-2.md`: one part of a published figure redrawn from a small calculation beside the original. Approve, or send it back with `change`.

## What comes out

    ravel -w ~/studies/drell-yan read ~/editions/drell-yan

| File | Content |
|---|---|
| `report.md` | the answer, method, numbers with uncertainties, assumptions and what is open |
| `result.json` | every number of the report |
| the figure | named at check-in 1: the spectrum, the measurements on the same axes, the ratio below |
| `paper.pdf`, `paper.zip` | the short paper and its LaTeX source, in the edition whose folder ends in `-paper` |

`checkin` also writes `result.md`: the answer, its limits and any objection a reviewer still holds.
