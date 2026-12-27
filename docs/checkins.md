# Check-ins, questions, pause and redirect

With `--checkins` the study stops twice for you. Without it, the study records the same decisions and goes on by itself.

## The two check-ins

1. **Check-in 1, the plan.** The question, the published figures, what will be reproduced first, the steps, and each assumption as a numbered flag.
2. **Check-in 2, the early figure.** One part of a published figure redrawn beside the original, from a small fast calculation, before any large one. It shows that the setup reproduces the published one before the study spends its time.

Write the current page, read it, then answer with the number printed on it:

    ravel -w STUDY checkin ~/pages/zprime
    ravel -w STUDY approve 3f2a91c0 "F1 is fine. Go."
    ravel -w STUDY change 3f2a91c0 "Use the expected limit instead."

`checkin` writes every check-in so far, and the result once there is one, as Markdown pages with their figures. `approve` lets the study go on. `change` sends the page back with your words: at check-in 1 they go to intake first, so a change can add a part or a file, and then to the planner. The new plan is reviewed like the first. A page that is out of date is refused, and `checkin` writes the current one.

Between the two stops RAVEL corrects its own mistakes. It comes back to you early when the agreed figure or the requested files change, and the second page lists what changed. After check-in 2 a change of plan comes back to you with its reason. A redrawn figure goes on without you.

## Several studies at once

Put your studies side by side in one folder, such as `~/studies/first` and `~/studies/second`. With that folder in the place of STUDY, these commands speak about all of them:

    ravel -w ~/studies status
    ravel -w ~/studies checkin ~/pages
    ravel -w ~/studies approve 3f2a91c0,77aa01bc "Go."

`status` says in a sentence where each study is. `checkin` writes one page, `waiting.md`, with a table of the studies that wait for you: the question, the plan in a line, what there is to check, what the study has used so far and what it may still use. The name of a study leads to its own page. The line under the table says go to all of them. Take out the number of a study that you do not want to start.

`approve` and `change` give your words to each study you name, and each records them as if you had answered it alone. On one machine the studies then work side by side, and the command ends when all of them rest. On a Slurm cluster each goes on as a batch job of its own.

## A question at any time

    ravel -w STUDY question "Why is the control region fitted apart from the signal region?"

A specialist answers. The specialist sees the sources and the plan. The answer stands on the check-in page under "Answers of the specialists" and goes to the planner and to every later reviewer. `ravel -w STUDY inspect expertise` shows it. While a question waits, no new step starts.

## Redirect

    ravel -w STUDY redirect "Use the calibration of the 2018 data for the rest."

Your words go to the planner with the rest of the study. In a study begun with `ask`, intake reads them first, so they can ask for another file too. Finished steps keep their work. A running step that the new plan leaves unchanged keeps its work. In a changed step a calculator starts again, from its own program and files, if the plan now tells it something new. The other one goes on. If the plan is with its reviewers at that moment, the command says so, waits and sends your words when they are done. It does the same while an accepted answer is read once more before it goes out, which takes a few minutes. In a paused study your words go in at once, and the new plan takes the place of that answer: copy it first with `provisional` if you want to keep it.

## Pause and continue

    ravel -w STUDY pause
    ravel -w STUDY continue

In a paused study nothing new starts and its batch jobs are cancelled. A run on the study's own machine goes on to its end, and its result is kept. `status` says that the study waits for you. `continue` goes on from the finished steps and gives a cancelled step its next attempt. A question asked during a pause is answered after it.

`continue` also restarts a study after you mend the cause of a failure, such as an expired sign-in. `continue --hours N` gives a study whose time is over N more hours from now. Each failed connection or run gets one more attempt by itself. After you mend the cause, each gets its second attempt again.

In a study without check-ins nobody is there to type these commands. When it would end without an accepted answer while time and model replies are left, because it rests or because a step cannot be measured and no new test was offered, the coordinator is asked first, at most twice about the same trouble. It sees why the study would stop, the end of each failed program's error, what was tried and the time and replies left, and does what you could: try a step again, with a sentence for the author of its program or after some minutes for a fault of the machine, redirect the plan in its own words, or end the study with a reason for you. Its answer goes through the same checks as yours. `status` shows it under `coordinator`, and the final page says what it was asked and what it chose. It is not asked when no round of work would fit in what is left, about a "no" a reviewer gave, or about anything that only you can release, such as held data. Once you have released them it is asked again when work on them fails, and can have it tried again or end the study, but the plan stays as it is. With check-ins, the study waits for you as before.

### Somebody watches while the study runs

Where the site file names the role `monitor`, one worker looks at all the others every ten minutes, in one conversation from the first look to the last. It does none of the study's work and changes nothing. It looks for faults of the process: a worker who writes that a supplied file is missing, a command that hangs, the same error for the third time, an order that nobody has in hand. The coordinator reads its report and acts within minutes: it tells a worker something, hands it a file that worker may see, ends its hanging command, has a failed attempt tried again, lets a step begin with one finished calculation when the other was lost, or sends the plan back. It can send the plan back twice, and one time more past that count. Once an answer is accepted the plan stays, and only a finished file that is wrong or lacks a value goes back. What it wants of a plan that does not exist yet waits for the planner. Every action goes through the same checks as yours.

The monitor also looks at once when RAVEL refuses the same worker's reply a second time, cannot take something in, or a worker calls for help.

RAVEL can be wrong itself. If the monitor finds that RAVEL's own program holds a study up, the coordinator may change that program for this one study. RAVEL tries the change on a copy of the study first, and your installation is never touched. What protects held data, your hours and spending and the sandbox, keeps the two calculators apart or leaves the answer to its judge cannot be changed. If the study stops or stands still with the change, RAVEL takes it back by itself and goes on. The terminal says all this at once. The result page and the end of the report say what was changed, when, by whom and why, and the changed files lie in `workflow/repairs`. `"repairs": false` in the site file's `study` turns this off. A study whose calculations run as batch jobs, or that holds protected data, cannot be changed this way.

No work waits for either of them. Only a study without check-ins that would end without a file you asked for waits for one last look, at most twice. If they fail, the study goes on without them. Their work does not count against the study's model replies, and their tokens are in the sum that `status` shows. `status` says under `watched` what was seen and done, and so does the result page. All of it is in `inspect hall`. In a study with held data they see only states, times and names. `"monitor_minutes": 0` in the site file's `study` turns the watch off, and another number changes the time between two looks.

`question`, `redirect`, `approve` and `change` carry the study on by themselves when nothing else is working on it, as at a check-in or after the end.

## What a check-in page holds

| Page | Holds |
|---|---|
| `check-in-1.md` | the question, the published figures, the reproduction chosen for check-in 2, the steps, the numbered assumptions |
| `check-in-2.md` | the early figure beside the published one, what should already match and what will differ, and the changes since check-in 1 |
| `result.md`, or `result-page.md` when you asked for a file of that name yourself | the accepted result, what limits it in the calculators' own words, and the objections a reviewer still holds |

Next: [what you receive](results.md).
