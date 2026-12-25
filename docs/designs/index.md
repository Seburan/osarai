# Architecture d'Osarai — Vue d'Ensemble Système

Ce répertoire rassemble la **documentation d'architecture pérenne** d'Osarai. Il remplace l'ancienne spécification monolithique du pilote MVP ([`osarai-mvp-architecture.md`](osarai-mvp-architecture.md), conservée comme archive historique) par des documents modulaires maintenus au fil des versions.

> **Vous cherchez plutôt…**
> - Le **guide grand public** (Élève, Parent, Enseignant) : [`docs/guide/index.md`](../guide/index.md) (également consultable sur `/guide/` dans le portail web).
> - La **feuille de route long terme** : [`docs/roadmap.md`](../roadmap.md).
> - Les **décisions d'architecture enregistrées (*ADR*)** : [`docs/adr/`](../adr/).
> - Les **consignes opérationnelles pour agents IA** : [`AGENTS.md`](../../AGENTS.md).
> - Le **guide de contribution** : [`CONTRIBUTING.md`](../../CONTRIBUTING.md).

---

## 1. Mission et Positionnement

**Osarai** (*おさらい*, « réviser ses leçons ») est une plateforme **libre, statique et sans serveur** de révisions scolaires pour le collège français (11–15 ans, avec extension long terme au lycée). Elle répond à quatre lacunes structurelles des solutions existantes :
1. **Fermeture commerciale** des plateformes EdTech (abonnements, absence d'export ouvert).
2. **Dispersion juridique et technique** des ressources gratuites publiques (*Éduscol*, *Vikidia*, *Wikipédia*, *Lumni*, *CoopMaths*).
3. **Rareté des schémas et cartes interactifs** masquables sans détruire l'image libre d'origine.
4. **Protection des mineurs (RGPD)** : offrir un outil complet (cours, cartes mémoire, QCM, signalement, et en Phase 2 SRS + progression locale) **sans aucun compte, cookie ni traceur tiers**.

---

## 2. Architecture en Quatre Couches

```mermaid
flowchart TD
    subgraph Authoring["1. Couche d'Édition (Locale, HITL ou Manuelle)"]
        Skills["Compétences .agents/skills/*<br/>(init-curriculum, audit-curriculum, author-theme, update-theme, fix-flagged-cards)"]
        Manual["Contribution manuelle par Pull Request<br/>(sans agent IA ni clé API)"]
    end

    subgraph CLI["2. Couche Déterministe Python >= 3.12 (uv run osarai)"]
        Network["Acquisition filtrée par sources.yaml<br/>(sync-bo, fetch-grounding, fetch-commons, probe-links, check-urls)"]
        Quality["Validation & Audits hors-ligne<br/>(assign-ids, preview-occlusions, audit-coverage, audit-curriculum, audit-themes, validate)"]
        Builder["Compilateur Statique<br/>(build-site : Jinja2 + markdown-it-py + KaTeX local)"]
    end

    subgraph Repo["3. Couche Référentielle Git (Content-as-Code)"]
        Policy["sources.yaml & curriculum/sources/bo_manifest.yaml"]
        Curr["curriculum/cycle-{3,4}/*.yaml (CC BY-SA 4.0)"]
        Content["content/cycle-{3,4}/<matiere>/<slug>/ (CC BY-SA 4.0)"]
        Guides["docs/guide/*.md (Guide Utilisateur)"]
    end

    subgraph Portal["4. Couche de Diffusion Statique (GitHub Pages — Zéro Serveur)"]
        HTML["Pages HTML pré-rendues + CSP stricte + KaTeX auto-hébergé"]
        Islands["Îlots JS/CSS Modern Web Guidance<br/>(Recherche, Cartes mémoire, QCM, Signalements, Guide)"]
        Storage["Persistance 100 % locale<br/>(localStorage + export/import JSON osarai-backup)"]
    end

    Policy --> Network
    Skills --> Network --> Curr
    Skills --> Network --> Content
    Manual --> Content
    Curr --> Quality
    Content --> Quality
    Guides --> Builder
    Curr --> Builder
    Content --> Builder
    Quality --> Builder --> HTML --> Islands --> Storage
```

---

## 3. Cartographie de la Documentation Technique

| Document | Périmètre couvert |
| :--- | :--- |
| **[`content-and-schemas.md`](content-and-schemas.md)** | Arborescence *Content-as-Code*, schémas YAML 1.2 (`schema_version: 2`), contrat d'immuabilité des identifiants, encodage LaTeX/KaTeX, règles Cloze et géométrie des masques/flèches CSS. |
| **[`cli-and-governance.md`](cli-and-governance.md)** | Référence complète des `12` sous-commandes CLI `uv run osarai`, codes de sortie, pare-feu `sources.yaml`, gouvernance de double licence (`Apache-2.0` / `CC BY-SA 4.0` / `Etalab-2.0`), audits BO et workflows GitHub Actions. |
| **[`web-portal.md`](web-portal.md)** | Architecture du générateur statique (`site_builder.py`), conformité **Modern Web Guidance** et politique navigateur, CSP stricte, îlots JS/CSS, accessibilité WCAG 2.2 AA, portail `/guide/` et stockage local (`v1` → `v2` SRS & `/progression/`). |
| **[`authoring-workflow.md`](authoring-workflow.md)** | Contrat « Contrôle de Collège » (*Exam-First*), partition BO annualisée vs liberté de progression, Test Contradictoire en Aveugle (*Zero-YAML*), compétences HITL et contribution manuelle. |
| **[`docs/adr/`](../adr/)** | Décisions d'architecture datées et justifiées (`0001` à `0005`). |
| **[`osarai-mvp-architecture.md`](osarai-mvp-architecture.md)** | Archive historique complète de la spécification Phase 1 (MVP). |

---

## 4. Exigences Non Fonctionnelles Transversales

- **Vie privée & RGPD (mineurs < 15 ans)** : zéro compte, zéro cookie, zéro requête tierce (`Content-Security-Policy: default-src 'none'`, KaTeX et illustrations auto-hébergés).
- **Sécurité XSS & intégrité** : assainissement amont des métadonnées Wikimedia/MediaWiki, `markdown-it-py` avec `html=False`, `Jinja2` `autoescape=True`, injection `localStorage` strictement via `textContent`, validation de chaque saut de redirection HTTP `3xx` sur la liste blanche `sources.yaml`.
- **Budget de stockage & performance** : illustrations ciblées `<= 150 Ko` (plafond bloquant `300 Ko`), maintenant le site complet sous la limite de `1 Go` de GitHub Pages (~`160–315 Mo` à 350 thèmes) ; `search-index.json` `< 150 Ko` non compressé avec filtrage `< 50 ms`.
- **Qualité & Accessibilité** : couverture de branches Python `>= 85 %` (`pytest`), linting `ruff`, refonte et évolution conformes à **`modern-web-guidance`**, zéro débordement horizontal à `320 CSS px` (WCAG 1.4.10) et scores Lighthouse maintenus à **`100 / 100 / 100 / 100`**.
- **Retour arrière (*Rollback*)** : site 100 % déclaratif sous Git (`git revert <sha>` + redéploiement GitHub Pages `< 60 s`).
