# Journal de Décisions d'Architecture (*ADR*) — Osarai

Ce dossier consigne les **décisions d'architecture structurantes** (*Architecture Decision Records*) qui guident Osarai sur le long terme. Chaque ADR explique le contexte, la décision retenue, les alternatives écartées et les conséquences durables.

| ID | Décision | Statut |
| :---: | :--- | :---: |
| **[0001](0001-content-as-code-dual-license.md)** | Architecture *Content-as-Code* sous Git, double licence `Apache-2.0` / `CC BY-SA 4.0` et pare-feu `sources.yaml` | Acceptée |
| **[0002](0002-python-only-static-portal.md)** | Chaîne 100 % Python `>= 3.12` (`uv`), portail statique pré-rendu Jinja2 + KaTeX local, zéro serveur ni `Node.js` | Acceptée |
| **[0003](0003-immutable-ids-and-css-occlusions.md)** | Identifiants permanents monotones (`retired_ids`) et masques/flèches CSS non destructifs sur schémas libres | Acceptée |
| **[0004](0004-exam-first-and-annual-vs-cycle-bo.md)** | Doctrine « Contrôle de Collège » (*Exam-First*), partition BO annualisée vs cycle et audit *Zero-YAML* | Acceptée |
| **[0005](0005-modern-web-guidance-and-progressive-enhancement.md)** | Conformité **Modern Web Guidance**, politique navigateur Baseline et amélioration progressive sans polyfill externe | Acceptée |
| **[0006](0006-client-side-fsrs-and-local-storage-v2.md)** | Planificateur **FSRS-5** côté client, stockage local `v2` (migration sans perte `v1 → v2`), `catalog.json` et `/progression/` | Acceptée |
