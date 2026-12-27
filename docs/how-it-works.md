# How RAVEL works

## What RAVEL studies

- Cross sections and distributions of Standard Model and new-physics processes, at parton, particle and detector level, at leading and next-to-leading order.
- Published searches applied to new models, with the experiments' public analysis code and likelihoods, up to exclusions in a parameter plane.
- Limits, significances, fits with nuisance parameters, combinations and unfolding.
- Models from a public model file, or from a Lagrangian where Mathematica is present; mass spectra and decays; dark-matter relic density and detection rates; Higgs, flavour and effective-field-theory fits.
- Classifiers and taggers trained on simulated events, tested, and used in a later step or delivered as a program.
- Open collision data and published tables.
- Open research questions, with rival hypotheses tested against each other.

Each study can redraw a published figure with the same binning, ranges and units and set its own result on it.

## From your question to the paper

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/overview-dark.svg">
  <img alt="From your question to the paper: plan, early figure, two calculations, comparison, review, release and paper, with check-ins 1 and 2 after the plan and after the early figure" src="pictures/overview-light.svg" width="830">
</picture>

A study is one record and one program that decides every next step from it. The roles are language models, each working in a sandboxed session with the installed software and a library of method guides. Intake splits your question into parts and names the papers, figures and tables that RAVEL then fetches. A planner writes the steps and a critic reviews them before any number exists. For each measurement, two authors write separate programs from the same inputs and definitions, and a program compares their results field by field. Figures are drawn by one role and read back by another. A critic and a proofreader challenge the answer, an adjudicator decides on the release, and a reader program opens every delivered file. A hall monitor watches the workers, and a coordinator acts on what it reports. Calculations run as recorded runs in a closed sandbox, on this machine or as Slurm or HTCondor jobs. The record keeps who produced each number, who challenged it and what changed.

## The parts

Colours mark who acts: blue for roles that plan and judge, orange for roles that calculate and draw, green for programs, an outline for you.

### From a question to a plan

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/frame-dark.svg">
  <img alt="Question to intake, intake to sources and planner, planner to critic, critic back to planner once, then check-in 1" src="pictures/frame-light.svg" width="830">
</picture>

Intake quotes each part of your question and names the quantity and the files that answer it. RAVEL fetches the sources from arXiv, INSPIRE, HEPData, CERN and Zenodo, and with the installer's site files from any other site. The planner writes the steps and assumptions, and the critic reviews the method. A plan the critic rejects goes back to the planner once. If the critic still objects, the adjudicator rules. Check-in 1 shows you the plan.

### Two calculations

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/checks-dark.svg">
  <img alt="Same inputs to producer and independent author, both to comparison; agreement goes to the adjudicator, a difference to a rebuttal and then the adjudicator" src="pictures/checks-light.svg" width="830">
</picture>

The producer and the independent author receive the same data and neutral definitions, and neither sees the other's program or answer. A program compares their results within the tolerance the question needs. A difference goes to the critic and the adjudicator with both values. The adjudicator accepts the result, limits it or orders one correction, which both measure again.

### Figures

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/figures-dark.svg">
  <img alt="Accepted measurements to the illustrator, to the figure reviewer, who can send a figure back for a redraw, then to release" src="pictures/figures-light.svg" width="830">
</picture>

The illustrator draws the final figures from accepted numbers. The figure reviewer opens each figure, reads values off it and compares them with the numbers behind it. A figure that misses what you asked for goes back for a redraw.

### Release and paper

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/release-dark.svg">
  <img alt="Result critic, adjudicator, reader and edition; then writer, referee and auditor, adjudicator and paper" src="pictures/release-light.svg" width="830">
</picture>

The result critic challenges the whole result. Beside it a proofreader, who has seen neither the plan nor what others said, checks each number against its definition. Both look at their own remarks a second time. A delivery worker compares the files with your request: the form, the names and the folders. Then the adjudicator decides. The reader opens every file, and the files become an edition that you can reopen at any time. The writer then names results and the study prints their values into the text. A referee reads the pages as an outside reader, an auditor checks them against the record, and an adjudicator rules on each finding.

### Where the work runs

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/machines-dark.svg">
  <img alt="Your commands reach the study record, which starts the roles' sessions and the recorded runs; runs go to this machine, Slurm or HTCondor; both use one installation of physics software" src="pictures/machines-light.svg" width="830">
</picture>

Your commands go to the study record. The roles think and write in sandboxed sessions on your machine. Their programs run as recorded runs, each with its declared inputs and a closed network, on this machine or as batch jobs. Both see the same installed software.

### Hall monitor and coordinator

Every study has a hall monitor. Every ten minutes it looks at all workers for faults of the process, such as a hanging command or an order that nobody has in hand. A coordinator reads its report and, for example, tells a worker something, tries a step again or sends the plan back. In a study that runs on one machine it can also repair RAVEL's own program for that study. When a study without check-ins would stop with no accepted answer, the coordinator is asked whether to retry, redirect or end. [More](checkins.md#somebody-watches-while-the-study-runs).

### Open research

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/research-dark.svg">
  <img alt="Two proposers to the planner, planner to tests, tests to evaluator and back, tests to confirmation, confirmation to final review" src="pictures/research-light.svg" width="830">
</picture>

Two proposers, each in a separate context, offer a mechanism and a rival explanation. The planner ranks the ideas by what each would teach, its cost and its risk. After each group of tests an evaluator chooses the next one. A confirmation fixed in advance, on data set aside for it, settles the claim, and a final review weighs every open objection.
