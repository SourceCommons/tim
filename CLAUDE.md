# TIM (Team Intelligence Model) — Claude

@AGENTS.md

## Specific to Claude

- **Interface.** Writing goes through Claude Code (terminal, desktop app, web or mobile)
  opened on this repository. A chat that only reads the repository through a read-only
  integration cannot write anything: say so instead of pretending to remember.
- **Local session.** Work on `main`; `save` pushes and verifies.
- **Cloud session (web, mobile, routines).** It works on a fresh clone and pushes its own
  `claude/…` branch. Once `routines/github/merge.yml` is installed in `.github/workflows/`,
  GitHub merges it into `main` by itself if the checks pass. Until that is confirmed,
  answer "saved on branch X, not in main yet".
- **Attachments.** An attached image or file is also a file on disk whose path is given:
  that path is what goes to `--attach`.
- **Who is speaking.** Pass to `--by` the name or role of the person contributing the
  information, when known; do not guess it.
- **Claude's memory.** Write nothing about the organization in Claude Code's automatic
  memory (`~/.claude`): everything goes into the repository.
- **Onboarding.** "Start TIM" or "Initialize the memory": follow `routines/onboarding.md`.
- **Scheduled routines.** Instructions are in `routines/`. Do not enable any schedule
  until a time and a time zone have been given.
