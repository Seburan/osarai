# ADR 0004 — Doctrine « Contrôle de Collège », Partition BO et Audit *Zero-YAML*

- **Statut** : Acceptée
- **Date** : 2026-12-13 (étendue en `v0.8.0`, formalisée le 2026-12-25)

## Contexte
Les premiers essais réels sur des devoirs de 5ème (SVT *Nutrition*, Physique-Chimie *Ondes sonores*) ont révélé trois faiblesses d'une lecture trop littérale ou circulaire des programmes :
1. Des `scope_exclusions` intra-cycle recopiées d'exemples indicatifs Éduscol 2016 censuraient en 5ème des attendus réellement évalués en contrôle (ex. `d = v × t`, fréquences en `Hz`, niveau sonore en `dB`).
2. Le masquage par défaut des cartes/QCM étiquetés `4eme` dans un chapitre ouvert privait l'élève d'une partie de son cours.
3. Les audits qui lisaient le YAML avant de mobiliser les attendus de terrain souffraient d'auto-validation circulaire.

## Décision
1. **Distinguer formellement les deux régimes du Bulletin Officiel** dans `curriculum_auditor.py`, `AGENTS.md` et les compétences :
   - `STRICT_ANNUAL_SUBJECTS` : `mathematiques` (BO 2026), `histoire-geographie`, `emc` (BO 2024), `francais` (BO 2026), `anglais` (BO 2025), ainsi que tout le Cycle 3 (`6eme`).
   - `CYCLE_PROGRESSION_SUBJECTS` : `physique-chimie`, `svt`, `technologie` (liberté de progression sur les 3 années du Cycle 4 — détection automatique des exclusions intra-cycle castratrices via `INTRA_CYCLE_EXCLUSION_WARNING`).
2. **Chapitres complets, reliés et sans masquage silencieux** :
   - Champ `related_themes` dans `curriculum/*.yaml` (exclu de `curriculum_sha256`) rendu en bandeau de navigation croisée sur `theme.html`.
   - `includeAllLevels = true` par défaut dans `flashcards.js` et `quiz.js` dès qu'un thème est ouvert.
   - Section **`## Méthodes et exercices-types résolus`** obligatoire dans `summary.md` pour tout nouveau thème (`NEW_THEME_MISSING_METHODS_SECTION`).
3. **Test Contradictoire en Aveugle (*Zero-YAML Blind Exam Test*)** : systématiser dans `audit-curriculum` et `author-theme` un audit en deux temps étanches par sous-agent `research` isolé (Temps 1 : liste des attendus réels de contrôle *sans lire le dépôt* ; Temps 2 : confrontation au BO et au YAML).

## Conséquences
- Tous les programmes initialisés (`9/9`, `233` thèmes) ont atteint `100 %` de rappel lexical sur les BO 2020–2026 avec `0` alerte et des graphes `related_themes` 100 % symétriques.
- Chaque nouveau thème publié couvre à la fois les savoirs du BO et les savoir-faire opératoires évalués en classe.
