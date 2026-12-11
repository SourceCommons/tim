# TIM (Team Intelligence Model) — Claude

@AGENTS.md

## Propre à Claude

- **Interface.** L'écriture passe par Claude Code (terminal, app de bureau, web ou mobile)
  ouvert sur ce dépôt. Un chat qui ne lit le dépôt que par une intégration en lecture
  seule ne peut rien y écrire : le dire au lieu de prétendre mémoriser.
- **Session locale.** Travailler sur `main` ; `save` pousse et vérifie.
- **Session cloud (web, mobile, routines).** Elle travaille sur un clone neuf et pousse sa
  propre branche `claude/…`. Une fois `routines/github/fusion.yml` installé dans
  `.github/workflows/`, GitHub la fusionne seul dans `main` si les contrôles passent.
  Tant que ce n'est pas constaté, répondre « enregistré sur la branche X, pas encore dans main ».
- **Pièces jointes.** Une image ou un fichier joint est aussi un fichier sur disque dont le
  chemin est indiqué : c'est ce chemin qu'on passe à `--attach`.
- **Qui parle.** Passer à `--by` le nom ou le rôle de la personne qui apporte
  l'information, quand on le connaît ; ne pas le deviner.
- **Mémoire de Claude.** Ne rien noter de l'organisation dans la mémoire automatique de
  Claude Code (`~/.claude`) : tout va dans le dépôt.
- **Démarrage.** « Démarre TIM » ou « Initialise la mémoire » : suivre `routines/demarrage.md`.
- **Traitements périodiques.** Les consignes sont dans `routines/`. N'activer aucune
  planification sans qu'on ait donné l'horaire et le fuseau.
