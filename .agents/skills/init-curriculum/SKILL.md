---
name: init-curriculum
description: Initialiser et découper en thèmes officiels le programme d'une matière du collège (Cycle 3 ou Cycle 4) depuis les PDF ministériels Éduscol sous Licence Ouverte Etalab 2.0, avec validation humaine (HITL).
---

# Compétence `init-curriculum` — Découpage Officiel d'une Matière depuis Éduscol

Utilisez cette procédure séquentielle avec validation humaine (*Human-in-the-Loop*, HITL) une seule fois par couple `(<cycle>, <matiere>)` afin de créer ou mettre à jour `curriculum/sources/bo_manifest.yaml` et `curriculum/<cycle>/<matiere>.yaml`.

Lisez au préalable `AGENTS.md` et `sources.yaml` (et exécutez `uv run osarai audit-coverage --missing-only` pour visualiser les couples `curriculum/<cycle>/<matiere>.yaml` restant à initialiser).

---

## Étape 1 — Découverte des PDF officiels ministériels (*Etalab 2.0*)

1. Exécutez la découverte automatique sur la page sommaire ministérielle du cycle visé (ex. Cycle 4 : `https://eduscol.education.gouv.fr/4362/enseigner-au-cycle-4`, ou une page matière sur `eduscol.education.gouv.fr` / `education.gouv.fr`) :
   ```bash
   uv run osarai sync-bo --discover-url https://eduscol.education.gouv.fr/4362/enseigner-au-cycle-4 --json
   ```
2. **Gestion du filtrage anti-robots (`ExitCode 3` / `HTTP 403` ou `429`)** :
   - Si l'environnement cloud reçoit un code `3` sur `eduscol.education.gouv.fr`, vérifiez les URL directes des *Bulletins Officiels* publiées sur `education.gouv.fr` / `media.eduscol.education.fr` / `eduscol.education.fr` (domaines autorisés par l'adaptateur `eduscol_bo` dans `sources.yaml`), ou demandez à l'humain d'exécuter `sync-bo` depuis son poste local ou de confirmer les URL PDF officielles de la discipline (*Programme consolidé du cycle*, *Attendus de fin d'année* et *Repères annuels de progression*).
3. **Point de contrôle HITL n°1** :
   - Présentez à l'utilisateur la liste courte des documents PDF officiels retenus pour `(<cycle>, <matiere>)` (`title`, `url`, `doc_type`, `publication_date`).
   - Après validation, inscrivez ces entrées dans `curriculum/sources/bo_manifest.yaml` avec `sha256: null` avant le premier téléchargement.

---

## Étape 2 — Téléchargement vérifié et extraction tabulaire hors Git (`pdfplumber`)

1. Lancez la synchronisation et l'extraction tabulaire :
   ```bash
   uv run osarai sync-bo --cycle <cycle> --subject <matiere> --json
   ```
   - Cette commande télécharge chaque PDF hors Git dans `.osarai_tmp/bo_pdfs/`, calcule et inscrit automatiquement son `sha256` dans `curriculum/sources/bo_manifest.yaml`, et produit un fichier Markdown structuré par document (`<idx:02d>-<doc_slug>.md`) dans `.osarai_tmp/bo_texts/<cycle>-<matiere>/` en préservant les tableaux multi-colonnes `5e | 4e | 3e`.
2. Lisez les fichiers `.md` pertinents générés dans `.osarai_tmp/bo_texts/<cycle>-<matiere>/` (en ciblant les pages de la discipline sans charger de documents étrangers).

---

## Étape 3 — Découpage thématique en « Chapitres-Objets Complets » et point de contrôle HITL

1. Concevez le découpage en unités thématiques autonomes (`themes`) pour `curriculum/<cycle>/<matiere>.yaml` en respectant ces règles impératives :
   - **Distinguer les 2 régimes officiels du Collège** :
     - **Matières à programme annualisé** (*Cycle 3 / 6ème*, *Histoire-Géographie*, *Mathématiques BO 2026*, *EMC BO 2024*, *Français BO 2026*, *Anglais BO 2025*) : privilégiez des thèmes mono-niveau (`reperes_levels: ["5eme"]`, `["4eme"]` ou `["3eme"]`) correspondant aux repères annuels officiels du BO (en *Français* et *Anglais*, les domaines transversaux de méthode, vocabulaire, oral ou outils linguistiques peuvent toutefois rester spiralaires sur `["5eme", "4eme", "3eme"]`).
     - **Matières de Cycle 4 à liberté pédagogique sur 3 ans** (*Physique-Chimie*, *SVT*, *Technologie*) : ne transformez **jamais** un simple tableau d'*« Exemple de progression »* Éduscol en mur rigide entre `5ème` et `4ème`. Respectez la **règle du « Chapitre-Objet Complet »** : une entrée cohérente du BO évaluée en classe (ex. *Signaux sonores*, *Lumière et ombres*, *Mouvements et vitesse*, *Séismes et volcanisme*, *Masse volumique*) inclut dans `reperes_levels` **toutes les classes où les professeurs l'enseignent couramment** (notamment `"5eme"` dès qu'une part significative des collèges l'aborde en 5ème).
   - **Granularité d'un contrôle en classe & `related_themes`** : chaque thème correspond à une séquence révisable de façon autonome (~1 000 à 2 000 jetons d'attendus et d'exclusions). Lorsque deux chapitres forment un diptyque de contrôle naturel (ex. *Signaux sonores (1/2)* ↔ *Signaux sonores (2/2)*, *Séismes et volcanisme* ↔ *Tectonique des plaques*), reliez-les mutuellement via `related_themes: ["<slug-voisin>"]`.
   - **Doctrine stricte sur `scope_exclusions` (zéro auto-censure intra-chapitre)** : réservez `scope_exclusions` aux **notions hors-programme Collège (Lycée / Supérieur)** et aux **exclusions ministérielles explicites du BO** (jamais d'exclusion artificielle du type *« réservé à la classe de 4ème »* censurant `d = v × t`, `300 000 km/s` ou les `Hz`/`dB` dans une discipline à progression libre de Cycle 4 — contrôlé par `INTRA_CYCLE_EXCLUSION_WARNING`).
   - **Références `bo_sources`** : reportez les URL officielles, dates, `license_spdx: "Etalab-2.0"`, `license_url` et les empreintes `sha256` exactes calculées à l'Étape 2.
2. **Point de contrôle HITL n°2** :
   - Demandez à l'humain de confirmer le découpage thématique (notamment l'accessibilité en `5ème` / `4ème` / `3ème`, les liens `related_themes` et l'absence de `scope_exclusions` intra-cycle castratrices).
3. Écrivez `curriculum/<cycle>/<matiere>.yaml`, validez hors-ligne au code `0`, puis exécutez systématiquement l'audit de fidélité au BO, la sonde préalable des ressources **et le Test Contradictoire du Contrôle en Aveugle (*Zero-YAML*)** décrit dans `.agents/skills/audit-curriculum/SKILL.md` :
   ```bash
   uv run osarai validate --json
   uv run osarai audit-curriculum --cycle <cycle> --subject <matiere> --probe-resources --json
   ```
