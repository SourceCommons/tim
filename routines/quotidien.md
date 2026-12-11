# Routine quotidienne (au plus une fois par jour)

Tu es dans un dépôt TIM (Team Intelligence Model). Suis `AGENTS.md`. Aucune question n'est
posée pendant cette routine : personne ne répond.

1. `python3 scripts/tim.py status --fetch`. Si le dépôt local est en retard, le mettre à jour
   (`git pull --rebase`) avant tout.
2. Reprendre les traitements interrompus, puis traiter chaque apport `en-attente` selon
   « Ingérer un apport ». Ce qui demanderait une validation n'est pas écrit : le noter avec
   `--uncertain` ; ne rien trancher à la place de l'organisation.
3. `python3 scripts/tim.py check`. Corriger ce qui est mécanique (index périmé, lien cassé
   après renommage). Ne pas « corriger » le fond d'une fiche.
4. Si la réserve compte moins de questions prêtes que `question_reserve`, la compléter avec
   `question add` (section « Questions »).
5. `python3 scripts/tim.py save -m "routine : …"`. Terminer par trois lignes : apports traités,
   points qui attendent une décision, statut exact renvoyé par `save`.
