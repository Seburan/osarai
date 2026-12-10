---
name: audit-curriculum
description: Auditer de manière programmatique et contradictoire (via CLI Python déterministe et sous-agent isolé en lecture seule) la fidélité d'un curriculum au Bulletin Officiel Éduscol, la disponibilité préalable des ressources libres (Vikidia, Wikipédia, Wikimedia Commons) et l'équilibre de couverture d'un thème rédigé.
---

# Compétence `audit-curriculum` — Audit Déterministe & Contradictoire (BO, Ressources & Thèmes)

Utilisez cette compétence :
1. **Dès qu'un fichier `curriculum/<cycle>/<matiere>.yaml` est créé ou modifié** (avant de lancer la rédaction automatisée ou par lot des thèmes d'un niveau comme la `5ème`), afin de détecter tout oubli du *Bulletin Officiel*, toute fusion abusive de deux chapitres en un seul et tout manque de ressources libres (*Vikidia*, *Wikipédia*, *Wikimedia Commons*).
2. **Après la rédaction d'un thème (`author-theme`)**, lorsque l'utilisateur ne peut pas relire humainement l'intégralité du programme ligne par ligne.

Lisez au préalable `AGENTS.md` et `sources.yaml`.

---

## Étape 1 — Extraction BO & Audit Programmatique (`uv run osarai audit-curriculum`)

1. Vérifiez que les PDF officiels déclarés dans `curriculum/sources/bo_manifest.yaml` ont bien été extraits hors Git dans `.osarai_tmp/bo_texts/<cycle>-<matiere>/` ; sinon, exécutez d'abord :
   ```bash
   uv run osarai sync-bo --cycle <cycle> --subject <matiere> --json
   ```
2. Lancez l'audit déterministe de fidélité au BO et la sonde préalable des ressources libres :
   ```bash
   uv run osarai audit-curriculum --cycle <cycle> --subject <matiere> --probe-resources --json
   ```
   *(Vous pouvez cibler un niveau précis avec `--grade 5eme` et ignorer les thèmes déjà publiés avec `--missing-only`).*
3. Analysez systématiquement chaque alerte remontée :
   - **`MISSING_BO_PROGRAMME_DOC` / `MISSING_REPERES_DOC` / `PARTIAL_BO_RESOURCES_WARNING`** : complétez `bo_manifest.yaml` avec les documents ministériels *Repères annuels de progression* ou ressources d'accompagnement Éduscol manquants avant d'aller plus loin.
   - **`BO_STATEMENT_LOW_COVERAGE`** : un énoncé officiel du tableau du BO (page indiquée) est faiblement couvert dans les `attendus_bo` / `scope_exclusions` de `curriculum/<cycle>/<matiere>.yaml` → vérifiez dans `.osarai_tmp/bo_texts/` si un sous-thème a été oublié ou écrasé.
   - **`COMPOSITE_THEME_WARNING` / `OVERLOADED_THEME_WARNING`** : un thème mélange deux objets d'étude disjoints (ex. *nutrition animale* et *nutrition végétale*) ou empile `>= 6` attendus hétérogènes → scindez-le en deux thèmes autonomes calibrés à l'échelle d'un contrôle en classe.
   - **Verdicts de ressources (`readiness` : `🟢 ready` / `🟡 partial_resources` / `🔴 bo_gap_or_missing_grounding`)** :
     - Si `vikidia_words < 150` : notez que `author-theme` devra cibler des `--section` précises de *Wikipédia FR* avec vigilance accrue sur `scope_exclusions`.
     - Si `commons_diagrams == 0` (`MISSING_COMMONS_DIAGRAMS` `🟡`, fréquent en Géométrie ou Circuits électriques) : avertissement informatif signalant que le thème pourra être publié avec `assets: []` (en attendant la génération SVG par script Python) ou nécessitera une requête Commons alternative en anglais/multilingue.

---

## Étape 2 — Audit Contradictoire par Sous-Agent Indépendant (`BO brut` ↔ `curriculum/*.yaml`)

> **Règle de séparation des rôles (Zéro auto-validation)** : l'agent qui a rédigé `curriculum/<cycle>/<matiere>.yaml` ne doit **jamais** auditer seul son propre découpage. Déléguez toujours cette vérification à un **sous-agent `research` isolé en lecture seule** (sans contexte préalable).

1. Invoquez un sous-agent `research` avec la mission stricte suivante :
   - Lire uniquement les fichiers `.osarai_tmp/bo_texts/<cycle>-<matiere>/*.md` (section de la matière) et `curriculum/<cycle>/<matiere>.yaml`.
   - Extraire indépendamment la liste exhaustive de toutes les compétences, sous-puces de connaissances et exemples canoniques du BO (ex. *ruminants / ciliés*, *groupes d'aliments et apports quantitatifs*, *repères annuels 5e/4e/3e*).
   - Associer chaque item officiel à un `theme_slug` + `attendus_bo[i]` précis, et retourner trois listes explicites :
     1. **Items du BO oubliés ou implicites** (aucun `attendus_bo` explicite).
     2. **Fusions abusives** (deux chapitres de cours distincts en classe comprimés en un seul thème, risquant d'éclipser l'une des deux moitiés lors de la rédaction).
     3. **Erreurs d'affectation annuelle (`5eme` / `4eme` / `3eme`) ou `scope_exclusions` manquantes**.
2. Corrigez `curriculum/<cycle>/<matiere>.yaml` pour lever toute anomalie confirmée (et, si des thèmes de cette matière sont déjà publiés sous `content/`, vérifiez via `uv run osarai audit-themes` si leur `curriculum_sha256` doit être aligné via `update-theme`).

---

## Étape 3 — Audit Contradictoire d'un Thème Rédigé sous « Voile d'Ignorance » (`curriculum` ↔ `content/*`)

Lorsqu'un thème `content/<cycle>/<matiere>/<theme_slug>/` vient d'être rédigé :

1. Exécutez d'abord les contrôles déterministes bloquants (`attendus_indices` couvrant `1..N`, rappel lexical `ATTENDU_LEXICAL_GAP_WARNING`, équilibre des pôles du titre `TITLE_POLE_IMBALANCE_WARNING`, parité AST KaTeX) :
   ```bash
   uv run osarai validate --theme content/<cycle>/<matiere>/<theme_slug> --json
   uv run osarai audit-themes --theme content/<cycle>/<matiere>/<theme_slug> --json
   ```
2. Invoquez un **sous-agent `research` isolé sous « voile d'ignorance »** (interdiction de consulter Wikipédia/Vikidia ou `resources.yaml`) lisant uniquement la tranche du thème dans `curriculum/<cycle>/<matiere>.yaml` ainsi que `meta.yaml`, `summary.md`, `flashcards.yaml`, `quiz.yaml` et les aperçus `.osarai_tmp/previews/<prefix>-*--mobile-800w.png` :
   - Vérifier que **chaque clause** de chaque `attendus_bo[1..N]` est réellement expliquée dans `summary.md` et évaluée par des cartes et QCM pertinents (que `attendus_indices` n'est pas un simple rattachement de façade).
   - Vérifier qu'**aucun détail hors-programme** listé dans `scope_exclusions` (ou relevant d'une classe supérieure / du Lycée) ne figure dans le cours ni les exercices.
   - Vérifier la lisibilité et l'absence d'ambiguïté visuelle ou chromatique des vignettes `--mobile-800w.png` et `--zoom.png`.
