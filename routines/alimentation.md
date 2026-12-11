# Alimenter la mémoire sans l'éparpiller

Guide de rangement pour tout agent, à chaque apport (note, compte rendu, document, réponse).
La structure de chaque fiche est fixée dans `schema/fiches.json` ; `python3 scripts/tim.py guide <type>`
l'affiche. `save` remet seul chaque fiche dans sa forme et refuse ce qu'il ne sait pas corriger.

## Le principe : un fait, un seul endroit

Chaque information a **une** place, celle où on la cherchera en premier. Les autres fiches y
renvoient par un lien. On écrit pour être retrouvé et lu vite : une phrase par fait, le sujet
d'abord, la date en entier.

## Où va quoi

| Je reçois… | Ça va dans… | Section |
|---|---|---|
| Ce qu'est l'organisation, sa mission, ses principes | `profile` | Mission, Comment nous travaillons |
| Qui fait partie de quelle équipe | la fiche de l'équipe (`team`) | Membres |
| Ce dont une équipe est responsable | sa fiche `team` | Périmètre |
| Le rôle et les responsabilités d'une personne | sa fiche `person` | Responsabilités |
| Ce qu'un rôle peut décider, ses seuils de signature | la fiche du rôle (`role`) | Délégations |
| Ce que nous faisons avec un client ou un fournisseur | sa fiche `organization` | Notre relation |
| Le but, l'échéance, le budget d'un projet | sa fiche `project` | Repères, Objectifs |
| « On a décidé que… » | une fiche `decision`, liée depuis le projet ou l'équipe | Contexte, Décision, Options écartées |
| « Pour faire X, on fait… » | une fiche `process` | Étapes (liste numérotée) |
| « Il est interdit / obligatoire de… » | une fiche `policy` | Règle, Pourquoi |
| Un sigle, un mot maison | une fiche `term` | ouverture = définition |
| Comment on utilise un logiciel, à qui demander l'accès | sa fiche `tool` | Usages, Accès |
| Un compte rendu de réunion | une fiche `event` ; chaque décision dans sa fiche `decision` ; chaque action dans le projet concerné | Ce qui s'est dit, Décisions et suites |
| Une leçon apprise, une bonne pratique | `knowledge` | sections libres |
| Un document de référence | une fiche `source`, et les faits dans les fiches qu'ils concernent | liens vers la source |

Pour un texte donné, `python3 scripts/tim.py ou "<texte>"` liste les fiches qu'il nomme.

## Créer une fiche, ou non

- Une personne, une organisation, un outil ou un sigle **nommés dans deux fiches** reçoivent
  leur fiche. Un nom cité une seule fois reste du texte.
- Avant de créer : `find` sur le nom et ses variantes (sigle, nom long, ancien nom), pour ne
  pas faire de doublon. Les variantes vont dans `aliases`.
- Choisir la confidentialité dès la création (`--confidentiality`) : `interne` par défaut.

## Forme de chaque fiche

1. `# Titre` (identique au champ `title`).
2. **Une phrase d'ouverture** qui dit l'essentiel (pas une puce).
3. Les sections du type, **dans l'ordre du schéma**, et seulement celles-là.

Une chronologie tient dans **un seul tableau** Date | Quoi, dans l'ordre.

## À la fin de chaque traitement

1. `finish` remet en forme les fiches touchées.
2. `save` régénère, contrôle, met à jour `index/manquements.md` et enregistre.
3. Regarder les manquements **liés à cet apport** et les corriger tout de suite.
