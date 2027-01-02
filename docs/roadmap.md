# Feuille de Route Long Terme — Osarai

Ce document présente la **feuille de route vivante et priorisée** d'Osarai. Il est mis à jour à chaque jalon livré et complète la documentation d'architecture ([`docs/designs/index.md`](designs/index.md)) ainsi que le journal des versions ([`CHANGELOG.md`](../CHANGELOG.md)).

---

## 1. État Actuel du Projet (Phase 1 Livrée — Socle Collège Actif)

La **Phase 1** a validé l'architecture *Content-as-Code*, la gouvernance de double licence (`Apache-2.0` + `CC BY-SA 4.0`), la CLI Python déterministe sans appel LLM (`uv run osarai`), le contrat pédagogique « Contrôle de Collège » (*Exam-First*) et le portail statique accessible sur GitHub Pages :

| Indicateur | État livré |
| :--- | :--- |
| **Programmes officiels initialisés (`curriculum/`)** | **`9` programmes** (`8/8` disciplines du Cycle 4 + Physique-Chimie Cycle 3), **`233` thèmes** audités à `100 %` sur les BO 2020–2026 (`515 / 515` énoncés couverts) |
| **Thèmes complets publiés (`content/`, `schema_version: 2`)** | **`24` thèmes de 5ème** : Mathématiques (`16/16`), SVT (`4`), Histoire-Géographie (`2`), Physique-Chimie (`2`) |
| **Qualité & Accessibilité Web** | Portail statique 100 % sans serveur, CSP stricte, KaTeX auto-hébergé, WCAG 2.2 AA, **Lighthouse `100 / 100 / 100 / 100`** |
| **Outillage & Tests** | `12` sous-commandes CLI `osarai`, couverture de branches `>= 88 %` (`pytest`), zéro `Node.js` ni dépendance API payante |

---

## 2. Vue d'Ensemble de la Phase 2 (`v0.9.0` → `v0.14.0+`, pré-`v1.0.0`)

> Osarai reste volontairement en numérotation pré-`1.0.0` (`0.10.0`, `0.11.0`, …) pendant la construction de la Phase 2 ; le passage en **`v1.0.0`** interviendra uniquement sur décision produit lorsque la solution sera jugée suffisamment complète.

```mermaid
flowchart LR
    J21["Jalon 2.1 — v0.9.0 (P0)<br/>Refonte Docs & Guide /guide/"]
    J22["Jalon 2.2 — v0.10.0 (P1)<br/>Socle v2 + SRS FSRS + /progression/"]
    J23["Jalon 2.3 — v0.11.0 (P1)<br/>Gamification locale bienveillante"]
    J24["Jalon 2.4 — v0.12.0 (P2)<br/>Usine à contenu (YouTube, SVG, audit-theme, lots)"]
    J25["Jalon 2.5 — v0.13.0 (P2)<br/>Exercices guidés + Export Anki .apkg"]
    J26["Jalon 2.6+ — v0.14.0+ (P3)<br/>CNIL, BD IA exploratoire, 6e/4e/3e & Lycée"]

    J21 --> J22 --> J23 --> J24 --> J25 --> J26
```

---

## 3. Jalons Priorisés

### P0 — Jalon 2.1 (`v0.9.0`) : Refonte Documentaire & Portail `/guide/` — *Livré*
- **Documentation d'architecture modulaire (`docs/designs/`)** : séparation claire en 5 documents spécialisés (vue d'ensemble, contenus/schémas, CLI/gouvernance, portail web & *Modern Web Guidance*, workflow rédactionnel) + archivage propre de [`osarai-mvp-architecture.md`](designs/osarai-mvp-architecture.md).
- **Journal de décisions d'architecture (`docs/adr/`)** : formalisation des 5 ADR fondateurs, dont l'ADR dédié à la conformité **Modern Web Guidance** et à l'amélioration progressive sans polyfill externe.
- **Documentation Utilisateur dédiée (`docs/guide/` + portail web `/guide/`)** : guides clairs et accessibles, distincts de la documentation technique, structurés par public (**Élève**, **Parent**, **Enseignant**) et directement consultables dans Osarai.

### P1 — Jalon 2.2 (`v0.10.0`) : Socle Local `v2`, Répétition Espacée (*SRS* FSRS) & Page `/progression/` — *Livré*
- **Couche de stockage unifiée (`storage.js`) & `dist/catalog.json`** : migration automatique sans perte `osarai:v1:*` → `osarai:v2:*`, historique QCM SRS par question (`items[id].srs`) et par tentative, journal d'activité quotidien local (`365` jours), mise en pause réversible par chapitre (`srs_paused`) et sauvegarde **`osarai-backup-v2.json`** rétrocompatible `v1` (fusion ou remplacement après aperçu).
- **Planificateur FSRS-5 unifié Cartes + QCM (`srs.js`, `flashcards.js`, `quiz.js`)** : implémentation ouverte FSRS-5 en JS natif (zéro dépendance), mode **À réviser (SRS)** par défaut sur les deux onglets (4 boutons gradués sur Cartes ; planification automatique en séries de 10 questions avec mélange uniforme des 4 choix sur QCM), mode **Toutes (libre)** avec ordre **Par notion / Aléatoire**, et `4` paliers de maîtrise identiques (*Maîtrisées*, *En consolidation*, *En apprentissage*, *Nouvelles*).
- **Tableau de bord `/progression/` & en-tête épuré** : file quotidienne unifiée « À réviser aujourd'hui » (*Cartes* + *QCM*) avec mise en pause réversible, pastilles cliquables *Cartes* / *QCM* et *Total* par thème, courbes SVG natives accessibles doublées de tableaux dans `<div class="sr-only">`, réinitialisation granulaire confirmée par `<dialog closedby="any">`, et regroupement de *Signalements* dans le menu *Outils*.

### P1 — Jalon 2.3 (`v0.11.0`) : Gamification Locale Bienveillante & Ergonomie des Pages Thèmes — *Livré*
- **Étoiles de maîtrise sans XP (`gamification.js`, `progression.js`, `app.js`)** : `3` paliers qualitatifs alignés sur les couleurs SRS (**★☆☆ Découvert** ambre, **★★☆ Solide** bleu, **★★★ Maîtrisé** vert) aux niveaux **Notion clé**, **Thème** (sur `/progression/` et de façon synchrone sur `subject.html`), **Matière** (`★ X / Y`) et **Niveau actif**.
- **Collection globale de `15` badges multi-niveaux (`57` paliers)** : `1` badge déclic unique (`🌱 Premier déclic`) + `14` badges évolutifs sur `4` rangs (`I · Bronze` → `II · Argent` → `III · Or` → `IV · Platine`) en `4` familles, identifiés par `4` repères WCAG 1.4.1 / AA (étiquette + chiffre romain, `4` points `●○○○`→`●●●●`, bordures & teintes dédiées dont double bordure *Platine*, barre native `<progress>` et frise des `4` seuils), incluant le droit à l'erreur (`🔁 Persévérance` via `had_again`).
- **Régularité hebdomadaire bienveillante** : objectif personnalisable (`2`, `3`, `4` ou `5` jours actifs par semaine lundi–dimanche via `Temporal.PlainDate` + repli midi local, `≥ 1` révision par jour), cumul de semaines réussies sans aucune pénalité en cas de vacances, bandeau en ligne fermable d'annonce de nouveaux paliers (`ariaNotify()` + `#progression-status`) et persistance dans `osarai-backup-v2.json`.
- **Allègement de l'en-tête des pages thèmes (`theme.html`)** : déplacement du bandeau **Pour aller plus loin — Chapitres liés** (`related_themes`) de `<header class="theme-header">` vers la fin de la **Fiche de Synthèse** (`#panel-summary`), faisant remonter les `4` onglets d'étude plus haut sur mobile.

### P2 — Jalon 2.4 (`v0.12.0`) : Usine Éditoriale Phase 2 — *Prochain jalon*
- **Audit et élargissement des sources YouTube éducatives (`sources.yaml`)** : revue des chaînes existantes, normalisation des handles `oEmbed` canoniques et sélection transparente de nouvelles chaînes francophones couvrant les 8 disciplines du collège.
- **Figures géométriques et circuits électriques SVG générés par script Python** : production déterministe et vérifiée visuellement pour les thèmes de *Mathématiques* et *Physique-Chimie* pauvres en schémas Wikimedia Commons.
- **Audit qualité pédagogique (`audit-theme`) & orchestration par lots bornés** : sous-agents critiques isolés sous « voile d'ignorance » (atomicité des cartes, plausibilité des distracteurs QCM, clarté des explications) et génération par lots de 3 à 5 thèmes dans `.osarai_staging/` avec revue HITL groupée.

### P2 — Jalon 2.5 (`v0.13.0`) : Pédagogie Active & Écosystème Anki — *Planifié*
- **Onglet *Exercices guidés* à indices progressifs (`exercises.yaml`)** : énoncés compatibles KaTeX avec cascade d'indices déroulables (`<details>` natifs accessibles) avant le corrigé complet.
- **Compilation binaire Anki (`.apkg`) via `genanki`** : hiérarchie `Collège::<Niveau>::<Matière>::<Thème>`, 3 granularités (Thème, Matière, Méga-Deck Niveau), `guid` déterministes sans perte d'historique SRS et diffusion automatisée sur GitHub Releases (et méga-paquets sur AnkiWeb).

### P3 — Jalon 2.6+ (`v0.14.0+` → `v1.0.0`) : Déploiement Multi-Cycles, Audience CNIL & Veille — *Horizon long terme*
- **Couverture intégrale du Collège (`6ème`–`3ème`)** : finalisation des `86` thèmes de 5ème restants, initialisation des `6` programmes manquants de Cycle 3 (`6ème`), déploiement `4ème`/`3ème` et ouverture aux LV2 (*Espagnol*, *Allemand*).
- **Mesure d'audience publique exemptée CNIL** : intégration optionnelle (`--analytics-domain` au build) d'une solution agrégée auto-hébergée dans l'UE conforme au référentiel d'exemption CNIL (zéro cookie, zéro consentement mineur requis).
- **Veille bandes dessinées pédagogiques IA** : étude exploratoire comparative (exactitude disciplinaire, stabilité graphique, souveraineté, compatibilité `CC BY-SA 4.0`, accessibilité) avant toute décision d'intégration.
- **Extension structurelle au Lycée général et technologique (`2nde`, `1ère`, `Terminale`)**.

---

## 4. Invariants Non Négociables sur Toute la Durée du Projet

Quel que soit le jalon, cinq principes restent immuables :
1. **Gratuité, liberté juridique et ouverture** : double licence stricte `Apache-2.0` (code/outillage) + `CC BY-SA 4.0` (contenus) + `Etalab-2.0` (BO officiels).
2. **Zéro serveur, zéro compte élève, zéro cookie** : l'intégralité des données personnelles de révision reste sur l'appareil de l'utilisateur.
3. **Chaîne 100 % Python `>= 3.12` (`uv`)** : aucun `Node.js`, aucun `Ruby`, aucun appel API LLM payant dans le code.
4. **Identifiants permanents immuables** : aucune réattribution ni suppression silencieuse des `card_id` / `quiz_id`, préservant la compatibilité à vie avec le SRS local et Anki.
5. **Conformité *Modern Web Guidance* & Accessibilité WCAG 2.2 AA** : primitives natives en amélioration progressive (zéro polyfill externe), CSP stricte et **Lighthouse `100/100/100/100`**.
