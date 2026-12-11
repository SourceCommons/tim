# Weekly review

You are in a TIM (Team Intelligence Model) repository. Follow `AGENTS.md`. Nobody answers
during this routine.

1. First do everything in `routines/daily.md` (steps 1 to 4).
2. Read the `history/` files of the past week, and find with
   `git log --since="7 days ago" --name-only` the changes made outside a run.
3. Look for **possible** duplicates and contradictions: same aliases or close titles
   (`find`), incompatible statements in notes touched this week, decisions contradicting
   another one without superseding it. Report them; do not merge or decide.
4. Write `reviews/YYYY-Www.md` (one page at most):
   - what changed (notes created or modified, with links);
   - open points: `to-verify` notes, `proposed` sources, uncertainties from the log;
   - notes due for review and without an owner, from `python3 scripts/tim.py audit`;
   - possible duplicates or contradictions, each with both links;
   - three questions from the reserve worth asking, and to whom.
5. Update if needed the two "kept by hand" sections of `index/overview.md`, staying under
   the size limit.
6. `python3 scripts/tim.py save -m "weekly review YYYY-Www"` and give the exact status.
