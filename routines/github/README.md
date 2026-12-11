# Flux GitHub à installer

Ces fichiers n'agissent que copiés dans `.github/workflows/` (un agent ne peut pas toujours
les y pousser : GitHub exige un jeton doté du droit « workflow »). Pour les installer :

```bash
mkdir -p .github/workflows && cp routines/github/*.yml .github/workflows/
```

- `controles.yml` : lance `check` et les tests à chaque push et pull request.
- `fusion.yml` : fusionne dans `main` les branches `claude/…` poussées par les sessions
  cloud, si les contrôles passent. En cas de conflit hors `index/`, il s'arrête sans rien écraser.
