# Feeding the memory without scattering it

Filing guide for every agent, for every input (note, meeting minutes, document, answer).
The structure of each note is set in `schema/notes.json`; `python3 scripts/tim.py guide <type>`
prints it. `save` puts every note back into shape and refuses what it cannot fix.

## The principle: one fact, one place

Every piece of information has **one** place, the one where it will be looked for first.
Other notes link to it. Write to be found and read fast: one sentence per fact, subject
first, the full date.

## What goes where

| I receive… | It goes in… | Section |
|---|---|---|
| What the organization is, its mission, its principles | `profile` | Mission, How we work |
| Who is on which team | the team note (`team`) | Members |
| What a team is responsible for | its `team` note | Scope |
| A person's role and responsibilities | their `person` note | Responsibilities |
| What a role can decide, its signing thresholds | the role note (`role`) | Delegations |
| What we do with a client or supplier | its `organization` note | Our relationship |
| A project's goal, deadline, budget | its `project` note | Key facts, Objectives |
| "We decided that…" | a `decision` note, linked from the project or team | Context, Decision, Options considered |
| "To do X, we…" | a `process` note | Steps (numbered list) |
| "It is forbidden / mandatory to…" | a `policy` note | Rule, Why |
| An acronym, an in-house word | a `term` note | opening = definition |
| How we use a piece of software, whom to ask for access | its `tool` note | Usage, Access |
| Meeting minutes | an `event` note; each decision in its `decision` note; each action in the relevant project | What was said, Decisions and follow-ups |
| A lesson learned, a good practice | `knowledge` | free sections |
| A reference document | a `source` note, and the facts in the notes they concern | links to the source |

For a given text, `python3 scripts/tim.py where "<text>"` lists the notes it names.

## Creating a note, or not

- A person, organization, tool or acronym **named in two notes** gets its own note. A name
  cited once stays plain text.
- Before creating: `find` on the name and its variants (acronym, long name, former name),
  to avoid duplicates. Variants go into `aliases`.
- Choose the confidentiality at creation (`--confidentiality`): `internal` by default.

## Shape of every note

1. `# Title` (identical to the `title` field).
2. **One opening sentence** that says the essential (not a bullet).
3. The sections of the type, **in schema order**, and only those.

A timeline fits in **a single table** Date | What, in order.

## At the end of every run

1. `finish` reformats the notes touched.
2. `save` regenerates, checks, updates `index/gaps.md` and saves.
3. Look at the gaps **related to this input** and fix them right away.
