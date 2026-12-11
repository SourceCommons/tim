# Démarrage : remplir une mémoire vide

À suivre quand le dépôt ne contient encore aucune fiche (ou presque). L'agent mène un
entretien court avec la personne qui installe TIM, puis range ses réponses comme des
apports ordinaires (`AGENTS.md`, « Ingérer un apport »).

## 1. L'organisation (un apport)

Demander, en une seule fois :

- Nom, forme (association, entreprise, coopérative, collectivité, équipe interne…), date de
  création, effectif, implantation.
- Mission en une phrase : pour qui, pour quoi.
- Trois à cinq principes de fonctionnement (langue de travail, rythmes, manière de décider).

→ une fiche `profile` (confidentialité `public` si tout cela est public).

## 2. Les équipes et les rôles (un apport)

- Les équipes ou pôles, leur périmètre, leur responsable (rôle).
- Les rôles clés : qui signe, qui valide les dépenses, qui recrute, qui parle à la presse.

→ une fiche `team` par équipe, une fiche `role` par rôle clé. Les personnes ne reçoivent une
fiche que si elles sont nommées deux fois ou si elles tiennent un rôle clé.

## 3. Les outils (un apport)

- Les logiciels utilisés tous les jours, à quoi sert chacun, qui l'administre (rôle).

→ une fiche `tool` par outil, avec `owner`. Jamais d'identifiant ni de mot de passe.

## 4. Le vocabulaire (un apport)

- Les sigles et mots maison qu'un nouvel arrivant ne comprend pas.

→ une fiche `term` par mot.

## 5. Les projets, clients et décisions récentes (au fil de l'eau)

Ne pas tout demander d'un coup : proposer de déposer les documents existants (présentation,
organigramme, charte, comptes rendus), un par un, en mode normal ou en filtrage.

## 6. La réserve de questions

Une fois ces fiches créées, ajouter une quinzaine de questions (`question add`) qui visent
les lacunes visibles, chacune avec `--to` (le rôle le mieux placé pour répondre).

Puis `save -m "démarrage de la mémoire"` et donner le statut exact.
