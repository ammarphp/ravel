# A published search applied to another model

## The request

> Take a published 13 TeV search for top-quark partners in final states with jets and missing transverse momentum whose analysis code and likelihood are public, apply it to a model in which a scalar top partner decays to a top quark and a scalar dark-matter particle, give the expected and observed exclusion at 95% confidence level in the plane of the two masses, and check the asymptotic limit with toys at one mass point.

## The command

    ravel -w ~/studies/top-partner ask "Take a published 13 TeV search for top-quark partners in final states with jets and missing transverse momentum whose analysis code and likelihood are public, apply it to a model in which a scalar top partner decays to a top quark and a scalar dark-matter particle, give the expected and observed exclusion at 95% confidence level in the plane of the two masses, and check the asymptotic limit with toys at one mass point." --profiles ~/ravel-install/site/open.json --checkins

`open.json` allows 16 hours. A scan over many mass points runs faster on a cluster: see [machines and clusters](../../docs/machines.md).

## The two stops

1. **Check-in 1.** The search chosen, its public code and likelihood, the model file from the library, the grid of mass points, and the assumptions, such as the order of the signal cross section and the detector card.
2. **Check-in 2.** One published figure of the search, redrawn in part for its own benchmark signal beside the original, before the scan begins.

## What comes out

| File | Content |
|---|---|
| `report.md`, `result.json` | the exclusion, the method, the cross sections and the limit at each mass point, the toy check |
| the figures | named at check-in 1: the expected and observed exclusion contours in the mass plane, and the reproduced distribution |
| a table | the limit and CLs value at each mass point |
| `paper.pdf`, `paper.zip` | the short paper and its source |

Two separate authors compute the limits, and a program compares their results.
