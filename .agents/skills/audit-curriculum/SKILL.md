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
   - **`COMPOSITE_THEME_WARNING` / `OVERLOADED_THEME_WARNING`** : un thème mélange deux objets d'étude disjoints (ex. *nutrition animale* et *nutrition végétale*) ou empile `>= 6` attendus hétérogènes → scindez-le en deux thèmes autonomes calibrés à l'échelle d'un contrôle en classe (reliés par `related_themes` si complémentaires).
   - **`INTRA_CYCLE_EXCLUSION_WARNING`** : sur une matière de Cycle 4 à progression libre (*Physique-Chimie, SVT, Technologie, EMC, Français, Anglais*), une `scope_exclusion` restreint indûment un attendu à la `4ème` ou `3ème` sur la foi d'un exemple indicatif Éduscol → supprimez l'exclusion intra-cycle artificielle et réservez `scope_exclusions` aux bornes Lycée et aux limites explicites du BO.
   - **Verdicts de ressources (`readiness` : `🟢 ready` / `🟡 partial_resources` / `🔴 bo_gap_or_missing_grounding`)** :
     - Si `vikidia_words < 150` : notez que `author-theme` devra cibler des `--section` précises de *Wikipédia FR* avec vigilance accrue sur `scope_exclusions`.
     - Si `commons_diagrams == 0` (`MISSING_COMMONS_DIAGRAMS` `🟡`, fréquent en Géométrie ou Circuits électriques) : avertissement informatif signalant que le thème pourra être publié avec `assets: []` (en attendant la génération SVG par script Python) ou nécessitera une requête Commons alternative en anglais/multilingue.

---

## Étape 2 — Audit Contradictoire en 2 Temps : Contrôle en Aveugle (*Zero-YAML*) + Fidélité BO (`curriculum/*.yaml`)

> **Règle de séparation des rôles (Zéro auto-validation circulaire)** : l'agent qui a rédigé `curriculum/<cycle>/<matiere>.yaml` ne doit **jamais** auditer seul son propre découpage, et l'auditeur ne doit **jamais** valider circulairement un YAML mal découpé sans d'abord mobiliser un référentiel de contrôle réel. Déléguez toujours cette vérification à un **sous-agent `research` isolé en lecture seule**.

1. Invoquez un sous-agent `research` avec un protocole en **2 temps strictement séparés** :
   - **Temps 1 — En aveugle total (`Zero-YAML`, AVANT de lire aucun fichier du dépôt)** : en tant que professeur certifié français de `<Matière>`, dresser de mémoire la liste des chapitres réels et des attendus de contrôle typiques de `5ème` / `4ème` / `3ème` (mécanismes, ordres de grandeur, expériences de cours, exercices-types incontournables).
   - **Temps 2 — Confrontation à `.osarai_tmp/bo_texts/<cycle>-<matiere>/*.md` et `curriculum/<cycle>/<matiere>.yaml`** : retourner quatre listes explicites d'anomalies (`EXAM_COVERAGE_GAP`) :
     1. **Items du BO ou attendus classiques de contrôle oubliés ou implicites** (aucun `attendus_bo` explicite).
     2. **`scope_exclusions` intra-cycle artificielles** qui censureraient une notion ou un calcul classique du contrôle (ex. interdire `d = v × t` ou `300 000 km/s` en 5ème).
     3. **Fusions abusives ou thèmes invisibles dans une classe où ils sont couramment enseignés** (ex. `"5eme"` manquant sur un chapitre spiralaire de Physique-Chimie ou de SVT).
     4. **Couples de chapitres frères** devant être reliés mutuellement via `related_themes`.
2. Corrigez `curriculum/<cycle>/<matiere>.yaml` pour lever toute anomalie confirmée (et, si des thèmes de cette matière sont déjà publiés sous `content/`, vérifiez via `uv run osarai audit-themes` si leur `curriculum_sha256` doit être aligné via `update-theme`).

---

## Étape 3 — Test Contradictoire du Contrôle en Aveugle (*Zero-YAML Blind Exam Test*) sur un Thème Rédigé

Lorsqu'un thème `content/<cycle>/<matiere>/<theme_slug>/` vient d'être rédigé :

1. Exécutez d'abord les contrôles déterministes bloquants (`attendus_indices` couvrant `1..N`, présence de `## Méthodes et exercices-types résolus`, rappel lexical `ATTENDU_LEXICAL_GAP_WARNING`, équilibre des pôles du titre `TITLE_POLE_IMBALANCE_WARNING`, parité AST KaTeX) :
   ```bash
   uv run osarai validate --theme content/<cycle>/<matiere>/<theme_slug> --json
   uv run osarai audit-themes --theme content/<cycle>/<matiere>/<theme_slug> --json
   ```
2. Invoquez un **sous-agent `research` isolé** (interdiction de consulter Wikipédia/Vikidia ou `resources.yaml`) exécutant ce protocole en **2 temps** :
   - **Temps 1 (En aveugle total, AVANT d'ouvrir `curriculum/` ni `content/`)** : rédiger de mémoire un sujet type de contrôle de fin de chapitre (`10` questions/notions incontournables + `2` à `3` exercices-types classiques) qu'un professeur de collège français donnerait à sa classe sur ce titre de chapitre.
   - **Temps 2 (Confrontation au dossier `content/<cycle>/<matiere>/<theme_slug>/` et à `curriculum/`)** : lire `meta.yaml`, `summary.md`, `flashcards.yaml`, `quiz.yaml`, les aperçus `.osarai_tmp/previews/<prefix>-*--mobile-800w.png` et la tranche `curriculum/`, puis évaluer :
     - Un élève ayant révisé **uniquement** ce thème (et son éventuel thème lié `related_themes`) peut-il obtenir **>= 19/20** au contrôle du Temps 1 ? Toute lacune réelle lève un **`EXAM_COVERAGE_GAP` bloquant**.
     - **Chaque clause** de `attendus_bo[1..N]` est-elle réellement expliquée dans `summary.md` (y compris dans `## Méthodes et exercices-types résolus`) et évaluée dans les cartes/QCM ?
     - Aucun formalisme **hors-programme Lycée** listé dans `scope_exclusions` ne s'est-il glissé dans le cours ?
     - Les vignettes `--mobile-800w.png` et `--zoom.png` sont-elles parfaitement lisibles et sans ambiguïté ?
