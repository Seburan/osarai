# CLI Déterministe Python, Pare-feu de Sources et Gouvernance

Toute la logique métier d'Osarai réside dans le paquet Python `osarai` (`src/osarai/`, `Python >= 3.12`), géré exclusivement par [`uv`](https://docs.astral.sh/uv/) (`pyproject.toml` + `uv.lock`). Aucun appel API LLM payant, aucun `.env`, aucun `Node.js` ni `Ruby` n'est autorisé.

---

## 1. Gouvernance de Double Licence et Pare-feu `sources.yaml`

### A. Séparation juridique des périmètres
| Périmètre | Licence | Fichier de référence |
| :--- | :---: | :--- |
| Code Python (`src/`, `tests/`), gabarits HTML/CSS/JS, compétences `.agents/skills/`, docs techniques et CI | **`Apache-2.0`** | [`LICENSE`](../../LICENSE) |
| Bibliothèque mathématique embarquée (`src/osarai/web_assets/vendor/katex/`) | **`MIT`** | `vendor/katex/LICENSE` |
| Programmes officiels découpés (`curriculum/`), thèmes (`content/`) et guide utilisateur (`docs/guide/`) | **`CC BY-SA 4.0`** | [`LICENSE-CONTENT`](../../LICENSE-CONTENT) |
| Textes ministériels sources (Éduscol / MEN) | **`Etalab-2.0`** | `bo_manifest.yaml` |
| Illustrations Wikimedia Commons (`content/**/assets/`) | Licence libre d'origine (`CC0`, `CC-PDM`, `CC-BY`, `CC-BY-SA`) | `assets.yaml` + `modifications_note` |

> Par dérogation expresse à la section 5 d'`Apache-2.0` (documentée dans [`CONTRIBUTING.md`](../../CONTRIBUTING.md) et `.github/PULL_REQUEST_TEMPLATE.md`), toute contribution sous `content/` et `curriculum/` est soumise sous `CC BY-SA 4.0`.

### B. Pare-feu de provenance (`sources.yaml`)
Toutes les commandes réseau de la CLI imposent `sources.yaml`, le `USER_AGENT` canonique `Osarai/<version>` et la **vérification de chaque saut de redirection HTTP `3xx` (`301, 302, 303, 307, 308`)** contre la liste blanche des domaines :
- **`allow_grounding: true`** (autorisés pour la rédaction de textes avec traçabilité *TASL*) : `eduscol.education.gouv.fr`, `eduscol.education.fr`, `education.gouv.fr`, `data.education.gouv.fr` (`Etalab-2.0`), `fr.vikidia.org` (`CC-BY-SA-3.0`), `fr.wikipedia.org` (`CC-BY-SA-4.0`).
- **`allow_embed_media: true`** (illustrations ré-hébergées avec métadonnées *TASL*) : `commons.wikimedia.org`, `upload.wikimedia.org`, `thumb.wikimedia.org`.
- **`outbound_only_sources`** (`allow_grounding: false`, `allow_embed_media: false`) : *Lumni*, *Lelivrescolaire.fr*, *CoopMaths*, *Sésamath*, *YouTube* (`allowed_youtube_channel_urls` uniquement). Ces domaines ne peuvent jamais alimenter le texte d'un cours et ne sont sondés que par en-têtes/`<title>` ou `oEmbed` pour `resources.yaml`.

---

## 2. Référence de la CLI (`uv run osarai`)

Toutes les commandes supportent `--json` et renvoient un code de sortie typé (`ExitCode` dans `src/osarai/__init__.py`) :
- `0` (`OK`) : succès.
- `2` (`VALIDATION_ERROR`) : violation de schéma, de règle éditoriale, de licence locale ou d'immuabilité.
- `3` (`RATE_LIMITED`) : limitation ou pare-feu distant (`HTTP 403` / `429`).
- `4` (`LICENSE_DISALLOWED`) : domaine ou licence interdits par `sources.yaml`.
- `5` (`UPSTREAM_NOT_FOUND`) : ressource distante introuvable (`404`).

| Sous-commande | Module principal | Rôle | Réseau |
| :--- | :--- | :--- | :---: |
| `sync-bo` | `bo_sync.py` | Télécharge les PDF officiels déclarés dans `bo_manifest.yaml`, vérifie leur `SHA-256` et extrait les tableaux en Markdown (`pdfplumber`) dans `.osarai_tmp/bo_texts/`. | Oui |
| `fetch-grounding` | `grounding_fetcher.py` | Récupère des extraits propres (`<= 40 Ko`) depuis Vikidia FR / Wikipédia FR (`MediaWiki API`) avec crédits *TASL*. | Oui |
| `fetch-commons` | `commons_fetcher.py` | Recherche, contrôle la licence, convertit au palier `1280 px` WebP/PNG (`<= 300 Ko`), produit la grille `0..100 %` et remplit `assets.yaml`. | Oui |
| `preview-occlusions` | `occlusion_preview.py` | Rend hors Git les aperçus `--full.png`, `--mobile-800w.png` (Retina `2x`) et `--zoom.png` pour contrôle HITL des masques et flèches. | Non |
| `probe-links` | `url_checker.py` | Vérifie les liens sortants (`HEAD`/`GET` limité au `<title>` ou `oEmbed` YouTube sur chaînes autorisées) avant écriture dans `resources.yaml`. | Oui |
| `assign-ids` | `id_manager.py` | Attribue de façon monotone et idempotente les `id` manquants de `flashcards.yaml` et `quiz.yaml` et met à jour `last_*_seq`. | Non |
| `audit-coverage` | `validator.py` | Inventorie les programmes et thèmes publiés / incomplets / manquants (`--cycle`, `--subject`, `--grade`, `--missing-only`). | Non |
| `audit-curriculum` | `curriculum_auditor.py` | Vérifie le rappel lexical sur les tableaux BO extraits (formats 2020 et 2024–2026), détecte les thèmes composites/surchargés et `INTRA_CYCLE_EXCLUSION_WARNING`, et sonde optionnellement Vikidia/Wikipédia/Commons (`--probe-resources`). | Optionnel |
| `audit-themes` | `validator.py` | Contrôle la version de schéma (`v1`/`v2`), les densités min/max par notion et la synchronisation `curriculum_sha256`. | Non |
| `validate` | `validator.py` | Validateur complet : schémas Pydantic, YAML 1.2, LaTeX/KaTeX, Cloze, masques, quotas v2, `attendus_indices`, `CHANGELOG.md` & SemVer, `--against-ref` (immuabilité Git), et `--feedback` (assainissement `osarai-feedback-v1`). | Non |
| `check-urls` | `url_checker.py` | Contrôle de validité des liens de `resources.yaml` (mode `--diff` en PR ou complet en cron hebdomadaire). | Oui |
| `build-site` | `site_builder.py` | Compile l'intégralité du portail statique HTML/CSS/JS + `/guide/` + `search-index.json` dans `dist/`. | Non |

---

## 3. Intégration Continue, Déploiement et Releases Automatisées

Trois workflows GitHub Actions assurent la qualité et la mise en ligne sans intervention manuelle :
1. **`.github/workflows/ci.yml`** (sur chaque PR et push) :
   - `uv sync --frozen`, `ruff check`, `ruff format --check`, `pytest --cov=osarai --cov-branch --cov-fail-under=85`.
   - `uv run osarai validate --against-ref origin/main` et `uv run osarai build-site` (100 % hors-ligne).
   - `check-urls --diff` exécuté uniquement si `resources.yaml` ou `sources.yaml` est modifié.
2. **`.github/workflows/deploy.yml`** (sur push sur `main`) :
   - Validation complète + compilation `dist/` avec `--base-url` adapté à GitHub Pages.
   - Déploiement atomique sur GitHub Pages.
   - Création automatique du tag `vX.Y.Z` et de la **GitHub Release** à partir de la section correspondante de [`CHANGELOG.md`](../../CHANGELOG.md) (contrôlée en cohérence avec `src/osarai/__init__.py`, `pyproject.toml` et `uv.lock`).
3. **`.github/workflows/link-rot.yml`** (cron périodique) :
   - Sondage des liens externes `resources.yaml` en traitant les blocages anti-robots `403`/`429`/`5xx` en avertissements non bloquants pour éviter les faux positifs cloud.
