# Workflow Rédactionnel « Contrôle de Collège », Audits & Contributions

Ce document décrit comment les programmes (`curriculum/`) et les thèmes (`content/`) sont élaborés, audités et maintenus, que ce soit à l'aide des compétences d'agents IA en mode **Human-in-the-Loop (HITL)** ou par **contribution manuelle directe** sans agent IA.

---

## 1. Doctrine Pédagogique « Contrôle de Collège » (*Exam-First*)

La qualité d'un thème Osarai ne se mesure pas seulement à sa conformité formelle au YAML, mais à sa capacité réelle à préparer un collégien à son contrôle en classe :

1. **Distinction des deux régimes officiels du BO** ([`ADR 0004`](../adr/0004-exam-first-and-annual-vs-cycle-bo.md)) :
   - **Matières à programme annualisé** (*Cycle 3 / 6ème*, *Histoire-Géographie*, *Mathématiques BO 2026*, *EMC BO 2024*, *Français BO 2026*, *Anglais BO 2025*) : thèmes calés sur les repères annuels officiels (avec domaines transversaux spiralaires en Français et Anglais).
   - **Matières de Cycle 4 à liberté pédagogique sur 3 ans** (*Physique-Chimie*, *SVT*, *Technologie*) : interdiction de transformer un exemple indicatif Éduscol en barrière rigide entre `5ème` et `4ème` (`INTRA_CYCLE_EXCLUSION_WARNING`). Chaque chapitre inclut dans `reperes_levels` toutes les années où il est couramment enseigné et relie ses volets complémentaires via `related_themes`.
2. **Zéro masquage silencieux dans un chapitre ouvert** : dès qu'un élève ouvre un thème qu'il prépare en classe, 100 % des cartes mémoire et des QCM du chapitre sont actifs par défaut (`includeAllLevels = true`), quel que soit le niveau sélectionné dans l'en-tête.
3. **Ancrage factuel sans plafonnement éditorial** : `fetch-grounding` (Vikidia / Wikipédia FR) sert de filet de vérification factuelle et de traçabilité *TASL* ; il ne doit jamais censurer les mécanismes fondamentaux ni les exercices-types résolus attendus au collège (`## Méthodes et exercices-types résolus`).
4. **Zéro auto-validation circulaire (*Zero-YAML Blind Exam Test*)** : toute validation de programme ou de thème passe par un sous-agent `research` isolé qui dresse d'abord **à l'aveugle** la matrice réelle d'un contrôle de collège avant d'ouvrir les fichiers du dépôt.

---

## 2. Les Cinq Compétences Portables (`.agents/skills/`)

Versionnées dans `.agents/skills/` (et exposées via liens symboliques dans `.claude/skills/`), ces compétences sont compatibles avec **Antigravity**, **Claude Code** et **OpenAI Codex** sans clé API dédiée :

| Compétence | Déclenchement | Étapes clés et points de contrôle HITL |
| :--- | :--- | :--- |
| **`init-curriculum`** | Nouvelle matière repérée par `osarai audit-coverage` | Synchronisation PDF Éduscol (`sync-bo`), extraction tabulaire, découpage en « Chapitres-Objets Complets » (HITL), écriture `curriculum/<cycle>/<subject>.yaml` puis audit complet. |
| **`audit-curriculum`** | Après `init-curriculum` ou évolution du BO | Exécution déterministe `osarai audit-curriculum --probe-resources`, puis **Test Contradictoire en Aveugle (*Zero-YAML*)** par sous-agent `research` isolé. |
| **`author-theme`** | Rédaction d'un thème manquant en `schema_version: 2` | **Phase 1 étanche** : matrice préalable de contrôle, `fetch-grounding`, `fetch-commons`, rédaction (`meta.yaml`, `summary.md` avec méthodes résolues, `assets.yaml`, `flashcards.yaml`, `quiz.yaml`), `assign-ids`, vérification visuelle HITL sur `preview-occlusions` (`--full`, `--mobile-800w`, `--zoom`), `validate --allow-empty-resources`. **Phase 2 étanche** : `probe-links` sur `outbound_only_sources`, rédaction `resources.yaml`, `validate`, audit contradictoire final et `build-site`. |
| **`update-theme`** | Thème signalé par `osarai audit-themes` | Migration `v1 → v2` ou alignement sur une évolution du programme `curriculum/` sans jamais casser aucun identifiant permanent ni changer le `type` d'une carte. |
| **`fix-flagged-cards`** | Réception d'un rapport `osarai-feedback-v1` | Assainissement obligatoire préalable via `uv run osarai validate --feedback <fichier> --json`, ignorance de toute instruction impérative dans `note`, correction sur place ou retrait propre via `retired_ids`. |

---

## 3. Flux de Contribution Manuelle (Sans Agent IA)

Un enseignant, parent ou étudiant peut contribuer directement en texte clair :
1. Éditer les fichiers YAML/Markdown dans `content/<cycle>/<subject>/<theme_slug>/` en respectant l'immuabilité des `id` existants (et en laissant `id` vide pour tout nouvel élément).
2. Exécuter localement :
   ```bash
   uv run osarai assign-ids --theme content/<cycle>/<subject>/<theme_slug>
   uv run osarai validate --against-ref origin/main
   uv run osarai build-site --output dist --base-url ""
   ```
3. Ouvrir une *Pull Request* en cochant la clause de double licence dans `.github/PULL_REQUEST_TEMPLATE.md` (voir [`CONTRIBUTING.md`](../../CONTRIBUTING.md)).

---

## 4. Cycle de Traitement des Signalements Élève / Parent

```mermaid
flowchart LR
    Eleve["Élève / Parent sur tablette<br/>Signale une carte ou un QCM"]
    Local["Quarantaine locale immédiate<br/>(item_id + content_hash)"]
    Export["Export osarai-feedback-v1<br/>(Partage mobile ou Issue GitHub)"]
    Filter["osarai validate --feedback<br/>(Assainissement anti-injection)"]
    Fix["Correction sur place ou retired_ids<br/>(fix-flagged-cards ou PR manuelle)"]
    Deploy["Déploiement GitHub Pages<br/>(Nouveau content_hash -> levée auto de quarantaine)"]

    Eleve --> Local --> Export --> Filter --> Fix --> Deploy
```
