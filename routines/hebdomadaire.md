# Revue hebdomadaire

Tu es dans un dépôt TIM (Team Intelligence Model). Suis `AGENTS.md`. Personne ne répond
pendant cette routine.

1. Faire d'abord tout ce que décrit `routines/quotidien.md` (étapes 1 à 4).
2. Lire les fichiers de `history/` de la semaine écoulée, et repérer avec
   `git log --since="7 days ago" --name-only` les modifications faites hors traitement.
3. Chercher des doublons et contradictions **possibles** : mêmes alias ou titres proches
   (`find`), affirmations incompatibles dans les fiches touchées cette semaine, décisions
   qui en contredisent une autre sans la remplacer. Les signaler, ne pas fusionner ni trancher.
4. Écrire `reviews/AAAA-Wss.md` (une page au plus) :
   - ce qui a changé (fiches créées ou modifiées, avec liens) ;
   - points ouverts : fiches `à-vérifier`, sources `proposée`, incertitudes du journal ;
   - fiches à relire (date de revue dépassée) et sans responsable, d'après `python3 scripts/tim.py audit` ;
   - doublons ou contradictions possibles, chacun avec les deux liens ;
   - trois questions de la réserve qui méritent d'être posées, et à qui.
5. Mettre à jour si nécessaire les deux sections « tenu à la main » de `index/overview.md`,
   en restant sous la limite de taille.
6. `python3 scripts/tim.py save -m "revue hebdomadaire AAAA-Wss"` et donner le statut exact.
