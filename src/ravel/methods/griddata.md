# Data on the grid

## Scope

Use when the input is a Rucio name (`scope:name`), a value is "in AMI", or a
`root://` address asks for a grid proxy. Released collision data need none:
`opendata.md`. The grid is open to your session, not to the recorded run.

## Actions

- **Right to read**: run `voms-proxy-info -timeleft` (seconds left). The proxy
  is the person's: never open, print or copy the file `$X509_USER_PROXY` or
  anything else under `/grid`.
- **Ask the person** when it prints 0 or an error, or a client reports a missing,
  expired or refused proxy. Return the help request, action `clarify`, with what
  you need it for and the command they must type, `$GRID_FOLDER` written out:
  `voms-proxy-init -voms THEIR_EXPERIMENT -valid 96:00 -out $GRID_FOLDER/x509up`.
  `griddata` prints it. Ask the same way for a missing setting, naming the file
  `$GRID_FOLDER/rucio.cfg`. Never ask for a password or a key. With no
  `$GRID_FOLDER`, this installation has no grid part: ask them to install
  `griddata`.
- **Names**: a `scope:name` is a file, a dataset of files or a container of
  datasets. `rucio did content list SCOPE:NAME` shows what is in it. Record the
  datasets and files you used: a container can change.
- **Size first**: `griddata files SCOPE:NAME` prints the number of files, their
  size and events, then one address per file with its bytes and events. The
  addresses already go through the site's cache where one is set. Say what you
  will read before you read it.
- **A few files first**: open one, list trees and branches, check units, run the
  whole selection on it, time it, then take the rest.
- **Read or copy**: read remotely the branches you need, in
  `in-env griddata python`:
  `for part in uproot.iterate({address: "TREE"}, BRANCHES, library="np"): ...`.
  Give the tree in the braces, since the address holds colons. Copy with
  `xrdcp ADDRESS /work/` only what you read many times or whole and what fits.
  Write sums, histograms or a skim; plot them with `python3`.
- **Normalisation**: for each sample, cross section, filter efficiency, k-factor,
  sum of generator weights and campaign. `griddata ami COMMAND -key=value` asks
  AMI. Its command names are the experiment's: take them from the request, the
  person or its documentation. Take the sum of weights before any skim, from the
  metadata of exactly the files you read, those without a selected event included. It
  is no count, and not the sum of the whole sample if you read a part. Match each
  campaign to its own data-taking period, and never add two processing versions
  of the same events (`normalization.md`).
- **What stays inside**: files, events and internal metadata may be restricted.
  A file with restricted data is an input like any other, and the answer names
  it without its content. What you print reaches the provider of your model:
  print counts and sums, not events. Send nothing of them to a search or any
  other web service.
- **Recorded run**: it has no network and no proxy. Make sums and histograms in
  your session and name them, with the program that made them, in "files" of your
  reply, with their checksums. These files go out with the answer, in `workflow/`: a
  skim with restricted events is not among them.

## Decline or stop when

- No proxy comes: do what needs no grid data and say which parts are left. Do
  not put public samples in their place without saying so.
- A file shows `no-copy-on-disk`: only the person can request a copy.
- A cross section, efficiency or sum of weights cannot be traced: give no rate
  that rests on a guess.

## Adverse example

- Two of forty files read, weighted with the sum of weights of all forty: the
  expected yield is about twenty times too low, and the shape looks fine.

## Expected evidence and downstream effect

Names as resolved, files read of files listed, events read, each normalisation
value with its source and campaign, the program and checksum of what you made. A part that
was not read is a limitation in the answer.
