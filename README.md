# TIM — Team Intelligence Model

**The company wiki written for AIs.** TIM is an empty, ready-to-use Git repository template
that gives an organization (company, nonprofit, cooperative, team) a structured memory that
AI agents can read, extend and maintain: who does what, how we work, what we decided and
why, internal vocabulary, clients, tools.

- **Markdown notes**, linked to each other, one per topic, with a standard header.
- **16 note types** designed for organizations: profile, teams, people, roles, external
  organizations, projects, offers, processes, decisions, policies, glossary, tools, events,
  places, knowledge, sources.
- **A compact index** the AI reads first, instead of loading everything.
- **Full traceability**: every fact points back to the input it came from (`inbox/`) and to
  the run that filed it (`history/`).
- **Three confidentiality levels** (`public`, `internal`, `restricted`), enforced by exports.
- **A single tool, no dependencies**: `python3 scripts/tim.py` (Python 3.9+, standard
  library only).
- **Rules for agents** (`AGENTS.md`, read by Claude, Codex and others): how to read, file
  and write, and what must never enter the repository.

This repository contains no data: only the model, the tool and a fictional demo
(`examples/demo/`).

## Getting started

1. Create your repository from this template ("Use this template" on GitHub), **private**
   unless the whole memory is public.
2. Clone it, then open an agent on it (Claude Code, Codex…):
   ```bash
   git clone git@github.com:<organization>/<repository>.git && cd <repository>
   python3 scripts/tim.py check
   ```
3. Tell the agent: **"Start TIM"**. It follows `routines/onboarding.md`: a short interview
   about the organization, its teams, roles, tools and vocabulary, filed as notes.
4. Then, as you go: drop in meeting notes, documents and notes, and answer the questions
   the memory asks to fill its gaps.

To see what a filled memory looks like:

```bash
python3 scripts/tim.py --root examples/demo find pricing
python3 scripts/tim.py --root examples/demo brief quote
```

## Day to day

| I want to… | I tell the agent… |
|---|---|
| Remember something | "Remember that…", or I paste meeting notes, attach a file. |
| Submit a document without keeping it | "Filter it": the useful parts are extracted, the document is kept nowhere. |
| Check that it is saved | The agent ends with `SAVED to the remote: …`. Otherwise it is not saved. |
| Query the memory | "Who approves quotes?", "Why did we drop that tool?": the agent reads the index, then the notes, and cites them. |
| Fill the gaps | "Ask me a question" (or "… for the sales team"). |
| Give context to an AI without repository access | `python3 scripts/tim.py bundle --max public --out context.md` |
| Fix a note | Tell the agent, or edit the file; the index rebuilds. |

## Repository layout

```
AGENTS.md, CLAUDE.md  agent rules
schema/types.json     types, statuses, levels, limits (read by the tool)
schema/notes.json     structure of each note type
templates/            note and source templates
memory/               the notes, one folder per type
sources/              one note per reference document
inbox/                record of every input (+ attachments/)
history/              one file per run: the log
questions/            question reserve
reviews/              weekly reviews
index/                generated: overview.md, catalog.jsonl, topics/, gaps.md
routines/             onboarding, daily and weekly routines, GitHub workflows
scripts/tim.py        the tool
tests/                automated checks
examples/demo/        fictional memory of an imaginary organization
```

A note = a header (`id`, `type`, `title`, `created`, `updated`, `status`,
`confidentiality`, `owner`, `review_by`, `provenance`, `links`, `aliases`, `keywords`,
`topics`, `summary`) and a text that says what is true, simply; "to be confirmed" is the
only uncertainty marker.

## Guarantees

- **No duplicates**: an input's id comes from its content; `begin` answers
  `ALREADY PROCESSED` for an input already filed.
- **Nothing is lost**: the input is written before any note; an interrupted run stays
  `in-progress` and `status` reports it.
- **Two sessions never overwrite each other**: `save` replays the commit on top of the
  remote state; a conflict outside the index = stop, nothing overwritten, never `--force`.
- **No secrets**: `check` and `capture` refuse passwords, API keys, tokens, IBANs.
- **Freshness**: every note has an owner and a review date; notes due for review are listed
  by `python3 scripts/tim.py audit`.

Checks: `python3 scripts/tim.py check` and `python3 -m unittest discover -s tests`.
To run them on GitHub at every push: `routines/github/README.md`.

## Personal data

TIM stores what serves the work (roles, responsibilities, expertise, decisions), never the
private lives of members (`AGENTS.md`, principle 6). The content exists on members'
machines, at the Git host and at the AI provider while it works: choose a host and a
provider that meet the organization's obligations (GDPR and similar laws). **A deleted
file remains in Git history**: for a sensitive document, use filter mode.

## License

MIT — see `LICENSE`. The model is free; the memory you put in it is yours.
