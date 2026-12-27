# How results are checked

A number passes through separate hands before RAVEL delivers it: one role proposes, another calculates, a third calculates again on its own, and others judge. Each role sees what its task needs. The study record keeps who produced each measurement, who challenged it and what changed.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/checks-dark.svg">
  <img alt="Same inputs to producer and independent author, both to comparison; agreement goes to the adjudicator, a difference to a rebuttal and then the adjudicator" src="pictures/checks-light.svg" width="830">
</picture>

## Before any number

- **The request.** A reviewer who did not write it compares intake's reading with your words and points to any words that no part covers.
- **The plan.** The critic reviews the method before work begins: whether each step can answer its question, and which assumption could fail. A test the critic asks for becomes part of the plan and stays there through every revision, until an adjudicator records a reason to drop it.
- **The early figure.** One part of a published figure is redrawn from a small calculation and set beside the original, before any large calculation runs.

## Two calculations

Measurements are made twice. The producer writes one program. The independent author writes another from neutral definitions: the population, the units and the meaning of each field. The independent author receives the same input data and never the first program or its answer. Both results are fixed before either author sees the other. The steps that build on a measurement begin with its first calculation. If the comparison leads to a correction, they are measured again. The review of an answer waits until every second calculation behind it has ended.

A program then compares the two, field by field:

- a field marked as exact, such as a bin edge or an event count, must be equal;
- any other number agrees within the tolerance the plan set for the question;
- a quantity given with its uncertainty also agrees within one combined standard deviation. Agreement within two is reported as weak. Beyond two it is a difference;
- two units written differently are shown to a reviewer.

A difference stops nothing: it goes to the result critic and the adjudicator with both values, marked with the requested files that hold it. If only one calculation finishes, they judge that one and are told that its repeat is missing. The adjudicator defends the result, limits it, or orders one correction, which a rebuttal author writes and both calculators measure. With both results before them they then settle the answer. If a study holds protected data, a difference stops the step until a rebuttal author has traced it.

## Figures

The illustrator draws the final figures from measurements that others made. A figure reviewer opens each figure, reads values off it and compares them with the numbers behind it. The plotting guide asks that a figure meant to match a published one use the same binning, ranges, units and scale, with the published points on the same axes. A figure that lacks what your request asks for goes back once to its maker.

## Before the release

The result critic challenges the whole result. Beside it, a proofreader who has seen neither the plan nor what others said works out what each number of the answer has to be and then reads how the programs form it. Two calculations that agree can share a mistake, and this is where it shows. Both look at their own remarks a second time before the adjudicator hears them, and change or withdraw what does not hold. The adjudicator also reads what was withdrawn, with the reason. The adjudicator then decides on its release, citing the evidence that each part of the decision rests on. Objections that remain stand on the result page, in the reviewer's own words. The review starts as soon as the steps behind the requested files are measured, and an accepted answer goes out at once. Steps still running go on beside it. A later finding is attached to the answer, or leads to a better one that replaces it after its own review. Only you can withdraw what is delivered. What the adjudicator writes into the files, such as a corrected sentence or the closing section, others check against the evidence before it goes out. Each calculator writes what limits its result and every approach it ran and dropped, with the number it gave.

Finally a separate reader program opens every delivered file: a ROOT file is as long as its header says, a PDF ends, an archive unpacks, a figure is drawn, a table holds values, a Python program compiles (it is never run here), and a report holds no placeholder.

## The paper

| Role | Sees | Does |
|---|---|---|
| writer | the accepted results, their programs, figures, sources and the study record | lists the claims, then writes |
| referee | the question and the pages | judges the paper as an outside reader would |
| auditor | the paper, results, programs, logs and sources | traces each number, the method, the citations and what is left out |
| adjudicator | both reports and the evidence | rules on every finding |

The writer names a result and the study prints its value, so every number in the text is the accepted one. A typed number that is neither a setting of the study nor part of the question goes back to the writer. A published value must stand in the quoted passage of its source, and a table sets it beside the study's value. Reference records come from INSPIRE or the DOI registry. The appendix lists the assumptions, the changes made after work began and what is open. Each finding gets one correction by the writer and one check by the auditor, who puts right in the text what a few words can still settle. What stays open is listed beside the paper.

## How much review

The `review` setting of the site file or study file chooses the depth:

| Setting | Review |
|---|---|
| `full` | every reviewer justifies each premise it relies on, down to its evidence |
| `focused` | the same reviewers, each judging the evidence in front of it |
| `flat` | the final decision follows the two calculations without a separate result critic or proofreader |

The installer's site files use `focused`.

## Open research

Many requests hold parts of two kinds. A rate, a limit on a given model or a comparison with data has a known method. A better observable, the cause of a difference or the gain from a better selection needs an idea first. The first reading of a request marks its open parts, and a reviewer checks the marks.

For the open parts two proposers, each in a context of its own, propose an idea that rests on a mechanism and a rival to it. Each writes down where the known method ends, with the sentence that shows it, and which published work comes nearest. RAVEL looks these works up, searches for others and follows their citations, and an evaluator says of each idea whether it is new, a variation or known. A known idea may be tested, and is then called a repetition. The planner ranks the ideas by what each would teach, its cost and its risk, and designs tests that tell them apart: screens, then ablations, then a confirmation on events that chose nothing. A step that builds on such a test waits until an evaluator has judged it. If an idea does not hold, the planner changes the plan before anything is built on it. If none is left, both proposers read what was tried and why it failed, and propose others, the second one with another cause than the first: up to four rounds, as long as the study has the time.

The parts with a known method run beside these tests and wait for none of them. The answer goes to review as soon as the requested files are measured, and later tests improve it. The report says what was tried and what failed. A final reviewer decides with every open objection in view. A request without an open part meets none of this.

## What a check shows

These checks show that two separate calculations agree, that reviewers found the method sound and that every file opens. Whether the physics is right is a judgment for a physicist. The result page and the paper say which reviews took place, and the paper says that no physicist has reviewed it.
