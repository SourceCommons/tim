# Onboarding: filling an empty memory

Follow this when the repository has no notes yet (or almost none). The agent runs a short
interview with the person setting up TIM, then files the answers as ordinary inputs
(`AGENTS.md`, "Ingesting an input").

## 1. The organization (one input)

Ask, all at once:

- Name, form (nonprofit, company, cooperative, public body, internal team…), founding date,
  headcount, locations.
- Mission in one sentence: for whom, for what.
- Three to five working principles (working language, rhythms, how decisions are made).

→ one `profile` note (confidentiality `public` if all of this is public).

## 2. Teams and roles (one input)

- The teams or departments, their scope, their lead (role).
- The key roles: who signs, who approves spending, who hires, who speaks to the press.

→ one `team` note per team, one `role` note per key role. People only get a note if they
are named twice or hold a key role.

## 3. Tools (one input)

- The software used every day, what each one is for, who administers it (role).

→ one `tool` note per tool, with `owner`. Never a login or password.

## 4. Vocabulary (one input)

- The acronyms and in-house words a newcomer would not understand.

→ one `term` note per word.

## 5. Projects, clients and recent decisions (as you go)

Do not ask for everything at once: suggest dropping in existing documents (presentation,
org chart, policies, meeting minutes), one at a time, in normal or filter mode.

## 6. The question reserve

Once these notes exist, add about fifteen questions (`question add`) targeting visible
gaps, each with `--to` (the role best placed to answer).

Then `save -m "memory onboarding"` and give the exact status.
