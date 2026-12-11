# Daily routine (at most once a day)

You are in a TIM (Team Intelligence Model) repository. Follow `AGENTS.md`. No question is
asked during this routine: nobody is there to answer.

1. `python3 scripts/tim.py status --fetch`. If the local repository is behind, update it
   (`git pull --rebase`) first.
2. Resume interrupted runs, then process each `pending` input according to "Ingesting an
   input". What would require approval is not written: record it with `--uncertain`;
   decide nothing on the organization's behalf.
3. `python3 scripts/tim.py check`. Fix what is mechanical (stale index, link broken after a
   rename). Do not "fix" the substance of a note.
4. If the reserve has fewer ready questions than `question_reserve`, replenish it with
   `question add` ("Questions" section).
5. `python3 scripts/tim.py save -m "routine: …"`. End with three lines: inputs processed,
   points awaiting a decision, exact status returned by `save`.
