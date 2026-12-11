# GitHub workflows to install

These files only take effect once copied into `.github/workflows/` (an agent cannot always
push them there: GitHub requires a token with the "workflow" scope). To install them:

```bash
mkdir -p .github/workflows && cp routines/github/*.yml .github/workflows/
```

- `checks.yml`: runs `check` and the tests on every push and pull request.
- `merge.yml`: merges into `main` the `claude/…` branches pushed by cloud sessions, if the
  checks pass. On a conflict outside `index/`, it stops without overwriting anything.
