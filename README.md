# TIM — Team Intelligence Model

**Le wiki d'entreprise écrit pour les IA.** TIM est un modèle de dépôt Git, vide et prêt à
l'emploi, qui donne à une organisation (entreprise, association, coopérative, équipe) une
mémoire structurée que des agents IA peuvent lire, compléter et maintenir : qui fait quoi,
comment on travaille, ce qu'on a décidé et pourquoi, le vocabulaire maison, les clients,
les outils.

- **Des fiches Markdown** reliées entre elles, une par sujet, avec un en-tête normalisé.
- **16 types de fiches** pensés pour une organisation : profil, équipes, personnes, rôles,
  organisations externes, projets, offres, processus, décisions, règles, glossaire, outils,
  événements, lieux, savoirs, sources.
- **Un index compact** que l'IA lit en premier, au lieu de tout charger.
- **Une traçabilité complète** : chaque fait renvoie à l'apport d'où il vient
  (`inbox/`) et au traitement qui l'a rangé (`history/`).
- **Trois niveaux de confidentialité** (`public`, `interne`, `restreint`) respectés par les
  exports.
- **Un outil unique, sans dépendance** : `python3 scripts/tim.py` (Python 3.9+, bibliothèque
  standard seulement).
- **Des règles pour les agents** (`AGENTS.md`, lu par Claude, Codex et les autres) : comment
  lire, ranger, écrire, ce qui ne doit jamais entrer dans le dépôt.

TIM dérive de PIM (Personal Intelligence Model), une mémoire personnelle structurée, adaptée
ici au travail en équipe. Ce dépôt ne contient aucune donnée : seulement le modèle, l'outil et
une démonstration fictive (`examples/demo/`).

## Démarrer

1. Créer son dépôt à partir de ce modèle (« Use this template » sur GitHub), **privé** sauf si
   toute la mémoire est publique.
2. Le cloner, puis ouvrir un agent dessus (Claude Code, Codex…) :
   ```bash
   git clone git@github.com:<organisation>/<depot>.git && cd <depot>
   python3 scripts/tim.py check
   ```
3. Dire à l'agent : **« Démarre TIM »**. Il suit `routines/demarrage.md` : un court entretien
   sur l'organisation, ses équipes, ses rôles, ses outils et son vocabulaire, rangé en fiches.
4. Ensuite, au fil de l'eau : déposer des comptes rendus, des documents, des notes, répondre
   aux questions que la mémoire pose pour combler ses lacunes.

Pour voir à quoi ressemble une mémoire remplie :

```bash
python3 scripts/tim.py --root examples/demo find tarif
python3 scripts/tim.py --root examples/demo brief "devis"
```

## Au quotidien

| Je veux… | Je dis à l'agent… |
|---|---|
| Mémoriser quelque chose | « Retiens que… », ou je colle un compte rendu, je joins un fichier. |
| Soumettre un document sans le garder | « En filtrage » : l'utile est extrait, le document n'est conservé nulle part. |
| Vérifier que c'est enregistré | L'agent termine par `ENREGISTRÉ sur le dépôt distant : …`. Sinon, ce n'est pas enregistré. |
| Interroger la mémoire | « Qui valide les devis ? », « Pourquoi a-t-on quitté tel outil ? » : l'agent lit l'index, puis les fiches, et les cite. |
| Combler les lacunes | « Pose-moi une question » (ou « … pour l'équipe commerciale »). |
| Donner le contexte à une IA sans accès au dépôt | `python3 scripts/tim.py bundle --max public --out contexte.md` |
| Corriger une fiche | Le dire à l'agent, ou modifier le fichier ; l'index se reconstruit. |

## Organisation du dépôt

```
AGENTS.md, CLAUDE.md  règles des agents
schema/types.json     types, statuts, niveaux, limites (lu par l'outil)
schema/fiches.json    structure de chaque type de fiche
templates/            modèles de fiche et de source
memory/               les fiches, un dossier par type
sources/              une fiche par document de référence
inbox/                trace de chaque apport (+ attachments/)
history/              un fichier par traitement : le journal
questions/            réserve de questions
reviews/              revues hebdomadaires
index/                généré : overview.md, catalog.jsonl, topics/, manquements.md
routines/             démarrage, routines quotidienne et hebdomadaire, flux GitHub
scripts/tim.py        l'outil
tests/                contrôles automatiques
examples/demo/        mémoire fictive d'une organisation imaginaire
```

Une fiche = un en-tête (`id`, `type`, `title`, `created`, `updated`, `status`,
`confidentiality`, `owner`, `review_by`, `provenance`, `links`, `aliases`, `keywords`,
`topics`, `summary`) et un texte qui dit ce qui est vrai, simplement ; « à confirmer » est la
seule marque d'incertitude.

## Garanties

- **Pas de doublon** : l'identifiant d'un apport vient de son contenu ; `begin` répond
  `DÉJÀ TRAITÉ` à un apport déjà rangé.
- **Rien ne se perd** : l'apport est écrit avant toute fiche ; un traitement interrompu reste
  `en-cours` et `status` le signale.
- **Deux sessions ne s'écrasent pas** : `save` rejoue le commit sur l'état distant ; conflit
  hors index = arrêt, rien d'écrasé, jamais de `--force`.
- **Pas de secret** : `check` et `capture` refusent mots de passe, clés d'API, jetons, IBAN.
- **Fraîcheur** : chaque fiche a un responsable et une date de relecture ; les fiches à relire
  sont listées par `python3 scripts/tim.py audit`.

Contrôles : `python3 scripts/tim.py check` et `python3 -m unittest discover -s tests`.
Pour les lancer sur GitHub à chaque push : `routines/github/README.md`.

## Données personnelles

TIM range ce qui sert le travail (rôles, responsabilités, expertises, décisions), jamais la vie
privée des membres (`AGENTS.md`, principe 6). Le contenu existe sur les postes des membres, chez
l'hébergeur Git et chez le fournisseur d'IA pendant qu'il travaille : choisir un hébergement et
un fournisseur conformes aux obligations de l'organisation (RGPD, Loi 25…). **Un fichier
supprimé reste dans l'historique Git** : pour un document sensible, utiliser le mode filtrage.

## Licence

MIT — voir `LICENSE`. Le modèle est libre ; la mémoire que vous y rangez vous appartient.
