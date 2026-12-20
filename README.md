# Osarai (おさらい)

> **Plateforme libre et statique de révisions scolaires pour le Collège**  
> *Conforme aux programmes officiels de l'Éducation nationale — Pilote 5ème (Cycle 4)*

[![License: Apache 2.0](https://img.shields.io/badge/Code_License-Apache_2.0-blue.svg)](LICENSE)
[![Content License: CC BY-SA 4.0](https://img.shields.io/badge/Content-CC_BY--SA_4.0-lightgrey.svg)](LICENSE-CONTENT)
[![Python: 3.12+](https://img.shields.io/badge/Python-3.12%2B-brightgreen.svg)](pyproject.toml)
[![Status: Pilote 5ème](https://img.shields.io/badge/Status-Pilote_5%C3%A8me-orange.svg)](#-périmètre-du-pilote-mvp)
[![Web Portal](https://img.shields.io/badge/Web_Portal-GitHub_Pages-22c55e.svg)](#-portail-web-statique-zéro-serveur)

---

## À propos du projet

**Osarai** vient du japonais **おさらい** (*osarai* : *« réviser ses leçons, repasser sur ce que l'on a appris »*), en écho à **Anki** (**暗記**, *mémorisation active*).

Au collège français (11–15 ans), les élèves et parents font face à des plateformes commerciales fermées, à des ressources publiques dispersées entre plusieurs sites et licences, et à un manque de schémas et cartes interactifs indexés par thème du *Bulletin Officiel*.

**Osarai répond à ce besoin par une approche *Content-as-Code* libre et sans serveur :**
- **100 % texte clair sous Git** : fiches de synthèse en Markdown, cartes mémoire (*basic* et textes à trous *Cloze*), QCM corrigés et métadonnées d'illustrations en YAML 1.2 sous licence [`CC BY-SA 4.0`](LICENSE-CONTENT).
- **Questions visuelles à masques d'occultation CSS** : schémas de SVT et cartes de Géographie importés depuis Wikimedia Commons au palier `1280 px`, accompagnés de caches CSS non destructifs contrôlés visuellement avant publication.
- **Rédaction assistée sans coût marginal d'API** : compétences portables `SKILL.md` dans `.agents/skills/` (compatibles Antigravity, Claude Code et OpenAI Codex) exécutées avec validation humaine (*Human-in-the-Loop*, HITL), tout en prenant en charge les contributions manuelles sans agent IA.
- **Outillage Python déterministe sans appel LLM (`osarai`)** : validation hors-ligne des schémas, des formules LaTeX/KaTeX et des licences, attribution monotone d'identifiants permanents et compilation HTML statique via [`uv`](https://docs.astral.sh/uv/).

---

## Architecture « Content-as-Code »

```mermaid
flowchart TD
    subgraph Authoring["1. Rédaction HITL Locale ou Manuelle"]
        Skills["Compétences .agents/skills/* (init-curriculum, audit-curriculum, author-theme, update-theme, fix-flagged-cards)"]
        Manual["Contribution manuelle par Pull Request (sans agent IA)"]
    end

    subgraph CLI["2. CLI Python Déterministe sans Appel LLM (uv run osarai)"]
        Sync["sync-bo / fetch-grounding / fetch-commons / probe-links"]
        Preview["preview-occlusions (Aperçus plein format, mobile 800px et loupe hors Git)"]
        Validate["assign-ids + audit-coverage + audit-themes + validate (Schémas v1/v2, Cloze, LaTeX, TASL)"]
        Build["build-site (Jinja2 + markdown-it-py + KaTeX local)"]
    end

    subgraph Repo["3. Dépôt Git Public (Apache-2.0 + CC BY-SA 4.0)"]
        Curriculum["sources.yaml + curriculum/cycle-4/*.yaml"]
        Themes["content/cycle-4/<matiere>/<slug-theme>/"]
    end

    subgraph Portal["4. Portail Statique GitHub Pages (Zéro Serveur)"]
        Pages["Pages HTML pré-rendues + CSP stricte + KaTeX embarqué"]
        Revision["Cours, QCM, Cartes mémoire, Masques CSS, Recherche"]
        Feedback["Quarantaine localStorage + Export osarai-feedback-v1"]
    end

    Curriculum --> Skills
    Skills --> Sync --> Themes
    Skills --> Preview
    Manual --> Themes
    Themes --> Validate --> Build --> Pages --> Revision --> Feedback --> Skills
```

---

## Portail Web Statique (Zéro Serveur)

Déployé sur **GitHub Pages** sans compte utilisateur, sans cookie et sans requête réseau vers un domaine tiers :

1. **Fiche de Synthèse** : résumé structuré du cours, définitions clés, formules rendues par KaTeX auto-hébergé et pièges fréquents au contrôle.
2. **Cartes Mémoire en Ligne** : cartes question/réponse, textes à trous *Cloze* dépliés par indice et schémas occultés zoomables sur mobile, avec filtre *Essentielles / À revoir uniquement*, mélange aléatoire de la pile et raccourcis clavier d'étude.
3. **Quiz QCM Interactif** : `3` à `5` questions à 4 choix par notion clé (`schema_version: 2`) avec filtre par difficulté (*Facile / Moyen / Difficile*), bouton *Passer (pas encore vu)*, mode *Mélanger* sur l'ensemble du QCM, raccourcis clavier, explication immédiate et reprise des erreurs mémorisées.
4. **Ressources Externes Vérifiées** : sélection de liens contrôlés (*Lumni*, *Lelivrescolaire.fr*, *Vikidia*, *CoopMaths*, chaînes YouTube éducatives autorisées).
5. **Quarantaine Locale et Signalement** : tout élément signalé est immédiatement écarté de la séance dans `localStorage` et exportable au format `osarai-feedback-v1` (partage mobile ou GitHub Issue) ainsi qu'en sauvegarde locale `osarai-backup-v1.json`.

---

## Périmètre du Pilote MVP & Socle des Matières

L'architecture couvre les **8 disciplines fondamentales du Collège** (`Cycle 3` : `6ème` ; `Cycle 4` : `5ème`, `4ème`, `3ème`). La **Phase 1 (MVP)** démarre sur le niveau pilote **5ème** avant déploiement progressif sur l'ensemble des matières et niveaux :

| Discipline (`subject` / `code`) | Statut Actuel | Thèmes Publiés / Programme | Couverture Collège Cible |
| :--- | :---: | :--- | :---: |
| **SVT** (`svt`) | Pilote 5ème actif | *La respiration*, *La digestion*, *Régimes et équilibre alimentaire*, *La nutrition des animaux et des plantes chlorophylliennes* (programme Cycle 4 découpé : 20 thèmes) | Cycle 3 (6ème) & Cycle 4 (5ème–3ème) |
| **Histoire-Géographie** (`histoire-geographie` / `hg`) | Pilote 5ème actif | *La croissance démographique et ses effets*, *Répartition de la richesse et de la pauvreté dans le monde* (programme Cycle 4 découpé : 47 thèmes) | Cycle 3 (6ème) & Cycle 4 (5ème–3ème) |
| **Enseignement Moral et Civique — EMC** (`emc`) | Programme Cycle 4 prêt | Programme Cycle 4 (5ème–3ème : 12 thèmes annualisés, BO juin 2024) découpé ; Cycle 3 à initialiser | Cycle 3 (6ème) & Cycle 4 (5ème–3ème) |
| **Mathématiques** (`mathematiques` / `maths`) | **5ème complet (16/16)** | **16/16 thèmes de 5ème publiés** avec vidéos Yvan Monka (`@YMONKA`) et exercices MathALÉA (programme Cycle 4 découpé : 46 thèmes, BO mars 2026 ; Cycle 3 à initialiser) | Cycle 3 (6ème) & Cycle 4 (5ème–3ème) |
| **Français** (`francais` / `fr`) | Programme Cycle 4 prêt | Programme Cycle 4 (5ème–3ème : 34 thèmes, BO mars 2026) découpé ; Cycle 3 à initialiser | Cycle 3 (6ème) & Cycle 4 (5ème–3ème) |
| **Physique-Chimie** (`physique-chimie` / `pc`) | Pilote 5ème actif | *Signaux sonores (1/2)*, *Signaux sonores (2/2)* (programmes Cycle 3 : 11 thèmes & Cycle 4 : 23 thèmes découpés) | Cycle 3 (6ème) & Cycle 4 (5ème–3ème) |
| **Anglais — LV1** (`anglais` / `en`) | Programme Cycle 4 prêt | Programme Cycle 4 (5ème–3ème : 26 thèmes, BO mai 2025) découpé ; Cycle 3 à initialiser | Cycle 3 (6ème) & Cycle 4 (5ème–3ème) |
| **Technologie** (`technologie` / `techno`) | Programme Cycle 4 prêt | Programme Cycle 4 (5ème–3ème : 14 thèmes spiralaires, BO février 2024) découpé | Cycle 4 (5ème–3ème) |

### Feuille de route Phase 2 et au-delà
- **Paquets Anki (`.apkg`) hiérarchiques pré-compilés via `genanki`** : 3 granularités (Thème, Matière, Méga-Deck Niveau sous `Collège::<Niveau>::<Matière>::<Thème>`), diffusion automatisée sur GitHub Releases (et méga-paquets sur AnkiWeb) appuyée sans migration sur les identifiants permanents (`guid` déterministe) et noms d'images plats définis dès la Phase 1.
- **Évaluation et audit de qualité pédagogique des cartes mémoire et QCM** : combinaison des contrôles déterministes Python (`osarai validate`) et d'une compétence d'audit par sous-agents critiques isolés (conformité BO sous « voile d'ignorance », atomicité des cartes, plausibilité des distracteurs QCM et clarté des explications, sans coût API).
- **Répétition espacée dans le navigateur (*SRS*)** : planificateur *FSRS* / *SM-2* côté client avec file quotidienne de cartes dues et courbe de progression locale.
- **Page dédiée « Mes données & Statistiques »** : espace centralisé de gestion de la progression locale regroupant l'export, l'import, la réinitialisation (*reset* global ou par matière/thème avec confirmation) et les statistiques détaillées d'avancement (cartes maîtrisées / à revoir, scores aux QCM, suivi par classe), permettant d'alléger les raccourcis d'en-tête du MVP.
- **Figures géométriques et schémas SVG par code Python** pour les *Mathématiques* et la *Physique-Chimie*, orchestration par lots bornée, statistiques d'audience agrégées conformes au référentiel d'exemption de la CNIL, ouverture aux LV2/options du Collège et **extension structurelle au Lycée général et technologique (`2nde`, `1ère`, `Terminale`)**.
- **Audit et élargissement des sources YouTube éducatives (`sources.yaml`)** : revue complète des chaînes YouTube déjà autorisées (normalisation des handles `oEmbed` canoniques) et sélection de nouvelles chaînes francophones de référence par discipline du collège.
- **Onglet *Exercices guidés* à indices progressifs** : ajout d'un onglet d'exercices d'application par thème accompagné d'une cascade d'indices déroulables/dévoilables pas à pas avant le corrigé détaillé (rendu KaTeX inclus) pour encourager la recherche autonome.
- **Système de gamification locale** : mécaniques de motivation sans compte ni serveur (séries de révision bienveillantes, badges de maîtrise par thème et matière, objectifs hebdomadaires), persistées exclusivement en local (`localStorage`/`IndexedDB`) et sauvegardables via `osarai-backup`.
- **Évaluation des solutions d'IA de création de bandes dessinées pédagogiques** : étude exploratoire technique, pédagogique et juridique (cohérence graphique, exactitude disciplinaire, validation HITL, compatibilité `CC BY-SA 4.0` et accessibilité) avant toute intégration.
- **Refonte de la documentation d'architecture (passage du MVP au long terme)** : évolution de `docs/designs/osarai-mvp-architecture.md` vers une documentation d'architecture pérenne et modulaire (architecture système, contrats de données, décisions *ADR* et gouvernance multi-niveaux).
- **Refonte complète de la documentation utilisateur** : création de guides dédiés aux **élèves**, **parents** et **enseignants** (prise en main du portail, révisions, installation Web App mobile/tablette, sauvegarde `osarai-backup`, signalements), distincts de la documentation technique développeur/contributeur.

---

## Arborescence du Dépôt

```text
osarai/
├── LICENSE                             # Licence Apache-2.0 (code, gabarits, compétences, CI)
├── LICENSE-CONTENT                     # Licence CC BY-SA 4.0 (contenus pédagogiques)
├── CONTRIBUTING.md                     # Gouvernance de double licence, core.symlinks et guide
├── AGENTS.md                           # Règles communes aux agents IA (CLAUDE.md -> AGENTS.md)
├── pyproject.toml                      # Configuration Python (>= 3.12) et dépendances uv
├── uv.lock                             # Verrouillage des paquets Python
├── sources.yaml                        # Politique déclarative des domaines et licences
├── docs/designs/
│   └── osarai-mvp-architecture.md      # Spécification d'architecture MVP de référence
├── .agents/skills/                     # Compétences portables (init-curriculum, audit-curriculum, author-theme, update-theme, fix-flagged-cards)
├── .claude/skills/                     # Liens symboliques vers ../../.agents/skills/*
├── curriculum/                         # Manifeste BO Éduscol et découpages thématiques par matière
├── content/                            # Dossiers de thèmes validés (YAML + Markdown + WebP)
├── src/osarai/                         # CLI Python déterministe, validateurs et générateur statique
├── tests/                              # Suite de tests unitaires et d'intégration (pytest)
└── .github/                            # Modèle de PR et workflows CI / GitHub Pages / suivi des liens
```

---

## Démarrage Rapide (Développement Local & CLI)

### 1. Prérequis et installation de l'environnement (`Python >= 3.12`)
Aucun outil `Node.js` ni `Ruby` n'est requis ; [`uv`](https://docs.astral.sh/uv/) gère automatiquement l'interpréteur Python et les dépendances verrouillées :

```bash
# Installer uv si nécessaire (Linux / macOS)
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh

# Cloner le dépôt (sous Windows, activer d'abord : git config --global core.symlinks true)
git clone https://github.com/Seburan/osarai.git
cd osarai

# Synchroniser l'environnement verrouillé et installer le paquet local en mode éditable
uv sync --frozen --reinstall-package osarai
```

### 2. Vérifier la qualité, les schémas et la suite de tests
```bash
uv run osarai validate
uv run ruff check src/ tests/ && uv run ruff format --check src/ tests/
uv run pytest --cov=src/osarai --cov-branch --cov-fail-under=85
```

### 3. Compiler et tester le portail statique en local
```bash
# Aperçu standard à la racine (http://localhost:8000)
uv run osarai build-site --output dist --base-url ""
uv run python -m http.server -d dist 8000

# Simulation exacte du sous-chemin GitHub Pages (http://localhost:8000/osarai/)
mkdir -p .osarai_tmp/gh_pages_sim
uv run osarai build-site --output .osarai_tmp/gh_pages_sim/osarai --base-url "/osarai"
uv run python -m http.server -d .osarai_tmp/gh_pages_sim 8000
```

### 4. Principales commandes métier (`uv run osarai --help`)
- `uv run osarai assign-ids --theme <chemin>` : attribue les identifiants permanents monotones manquants.
- `uv run osarai audit-coverage [--grade 5eme] [--missing-only]` : inventorie les programmes (`curriculum/`) et thèmes (`content/`) déjà publiés ou restant à rédiger, avec leurs chemins complets.
- `uv run osarai audit-curriculum [--grade 5eme] [--probe-resources]` : audite la fidélité des `curriculum/*.yaml` aux tableaux du Bulletin Officiel extrait et sonde à l'avance la disponibilité des ressources libres (*Vikidia*, *Wikipédia*, *Wikimedia Commons*).
- `uv run osarai audit-themes [--outdated-only]` : inventorie la conformité des thèmes (`schema_version`, quotas `3..5` par concept clé et dérive éventuelle du programme `curriculum/`).
- `uv run osarai preview-occlusions --theme <chemin>` : génère dans `.osarai_tmp/previews/` les aperçus `--full.png`, `--mobile-800w.png` (Retina mobile `800 px`) et `--zoom.png` (loupe sur les flèches `pointer`).
- `uv run osarai validate --against-ref origin/main` : valide hors-ligne les schémas YAML 1.2, LaTeX/Cloze, TASL et l'immuabilité Git.
- `uv run osarai check-urls` : vérifie les liens externes de `resources.yaml` (`oEmbed` YouTube et détection Soft-404).

---

## Contribuer & Documentation

Consultez le [Journal des Versions (`CHANGELOG.md`)](CHANGELOG.md), le [Guide de Contribution (`CONTRIBUTING.md`)](CONTRIBUTING.md) et la [Spécification d'Architecture MVP (`docs/designs/osarai-mvp-architecture.md`)](docs/designs/osarai-mvp-architecture.md).

---

## Licences

- **Code source, gabarits, compétences IA et workflows** : [Apache License 2.0](LICENSE) (la bibliothèque embarquée KaTeX conserve sa licence `MIT` dans `vendor/katex/LICENSE`).
- **Contenus pédagogiques (`content/` et `curriculum/`)** : [Creative Commons Attribution - Partage dans les Mêmes Conditions 4.0 International (`CC BY-SA 4.0`)](LICENSE-CONTENT).
- **Illustrations tierces (`content/**/assets/`) et programmes officiels** : chaque illustration conserve sa licence libre d'origine documentée dans `assets.yaml`, et les programmes officiels de l'Éducation nationale relèvent de la *Licence Ouverte Etalab 2.0*.
