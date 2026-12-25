# Portail Web Statique, Modern Web Guidance & Stockage Local

Ce document décrit l'architecture du compilateur statique ([`src/osarai/site_builder.py`](../../src/osarai/site_builder.py)), les gabarits Jinja2 (`src/osarai/templates/`), les îlots client (`src/osarai/web_assets/`) et les garanties de sécurité, d'accessibilité et de conformité **Modern Web Guidance**.

---

## 1. Architecture « Pages Pré-Rendues + Îlots JS »

Osarai génère un site **100 % statique** déployable sur GitHub Pages (y compris sous un sous-chemin `--base-url "/osarai"`) :
- **Contenu lisible sans JavaScript** : les fiches de synthèse (`summary.md`), le guide utilisateur (`/guide/`), la navigation par matière, les thèmes à venir et les crédits légaux *TASL* sont pré-rendus en HTML au build via `Jinja2` (`autoescape=True`) et `markdown-it-py` (`html=False` + plugin `texmath` à délimiteurs `brackets`).
- **Rendu mathématique 100 % local** : [`KaTeX`](https://katex.org/) (licence `MIT`) et ses polices `.woff2` sont embarqués sous `src/osarai/web_assets/vendor/katex/` — aucune requête vers un CDN tiers.
- **Îlots JS ES Modules natifs** (`src/osarai/web_assets/js/`) : zéro bundler, zéro framework, zéro `Node.js` :
  - `theme-init.js` : script synchrone minimal dans `<head>` évitant tout flash lumineux (*FOUC*) lors du chargement du thème clair/sombre choisi.
  - `app.js` : orchestration globale (filtrage unifié par niveau/cycle `#grade-select`, onglets ARIA + `hidden="until-found"`, `<dialog>` zoom panoramique mobile, repli léger Popover/Dialog, sauvegarde JSON `osarai-backup`).
  - `search.js` : recherche instantanée en mémoire sur `dist/search-index.json` (insensible aux accents et ligatures, `< 50 ms`).
  - `flashcards.js` : cartes `basic`, cartes `cloze` dépliées par indice, masques CSS & flèches SVG `role="pointer"`, raccourcis clavier et intégration future du moteur SRS FSRS (`v1.0.0`).
  - `quiz.js` : QCM 4 choix, mélange, difficulté, bouton *Passer (pas encore vu)*, explication immédiate et reprise des erreurs mémorisées.
  - `feedback.js` : quarantaine locale immédiate par `(item_id, content_hash)` et export `osarai-feedback-v1` (partage mobile / presse-papiers / GitHub Issue plafonné à `<= 5 500` octets encodés).

---

## 2. Routes Générées par `build-site`

| Route compilée dans `dist/` | Gabarit Jinja2 | Rôle |
| :--- | :--- | :--- |
| `/` | `home.html` | Accueil filtrable par classe (`6ème`, `5ème`, `4ème`, `3ème`), `Cycle 4` ou `Tout le collège`, affichant toutes les matières dont le curriculum existe |
| `/<cycle>/<subject>/` | `subject.html` | Liste complète des thèmes de la matière dans l'ordre officiel du BO : thèmes publiés cliquables + thèmes non encore rédigés grisés (`theme-card--unpublished`, sans `<a>`, non tabulables) |
| `/<cycle>/<subject>/<theme_slug>/` | `theme.html` | Page de révision à 4 onglets (*Fiche de synthèse*, *Cartes mémoire*, *Quiz QCM*, *Ressources*), bandeau `related_themes` et données pré-rendues `#theme-data` |
| `/guide/` et `/guide/<eleve\|parent\|enseignant>/` | `guide.html` | Documentation utilisateur grand public compilée depuis `docs/guide/*.md` (`v0.9.0`) |
| `/progression/` *(Jalon 2.2 — `v1.0.0`)* | `progression.html` | Tableau de bord local SRS + QCM, file « À réviser aujourd'hui », courbes SVG, export/import/reset et galerie de badges (`v1.1.0`) |
| `/search-index.json`, `/manifest.webmanifest` | — | Index de recherche et manifeste Web App installable sur écran d'accueil mobile/iPadOS |

---

## 3. Conformité *Modern Web Guidance* & Politique Navigateur

> Référence décisionnelle : [`ADR 0005 — Conformité Modern Web Guidance et Amélioration Progressive`](../adr/0005-modern-web-guidance-and-progressive-enhancement.md).

Toute création ou modification de gabarit HTML, feuille CSS ou script JS doit consulter préalablement les guides **`modern-web-guidance`** et respecter les règles suivantes :

1. **Politique Navigateur (*Browser Support Policy*)** :
   - Les primitives **Baseline Widely Available** sont utilisées directement sans repli.
   - Les primitives **Newly Available** ou **Limited Availability** (`<dialog closedby="any">`, `[popover]`, `position-area`, `hidden="until-found"`, `field-sizing: content`, `<meta name="text-scale" content="scale">`, `light-dark()`, `text-wrap: balance/pretty`, `@starting-style`) sont adoptées en **amélioration progressive**.
   - **Zéro polyfill externe (npm ou CDN)** : uniquement des replis CSS natifs (`@supports`) ou un repli JS local léger (`<= 25` lignes) détecté sur le prototype (`HTMLDialogElement.prototype`, `HTMLElement.prototype`).
2. **Sémantique HTML & Accessibilité (WCAG 2.2 AA / RGAA)** :
   - Landmarks uniques et nommés (`<header>`, `<nav aria-label="...">`, `<main>`, `<footer>`, `<search>`), lien d'évitement `.skip-link`, hiérarchie de titres stricte sans saut de niveau (`<h1>` unique par page).
   - Séparateurs de fil d'Ariane masqués de l'arbre d'accessibilité (`content: "›" / "";`), `[aria-current="page"]` distingué sans reposer sur la seule couleur et adapté sous `@media (forced-colors: active)`.
   - Cibles tactiles `min-block-size: 44px` (`--target-size`), jamais de `height` fixe sur des éléments textuels (WCAG 1.4.12 Text Spacing), reflow sans débordement horizontal à `320 CSS px` (WCAG 1.4.10) et zoom `200 %` (WCAG 1.4.4).
   - Contrastes WCAG AA (`>= 4,5:1` texte, `>= 3:1` bordures/focus/indicateurs graphiques), `:focus-visible` visible sur tous les contrôles, et respect de `prefers-reduced-motion: reduce`.
3. **Verrouillage visuel des illustrations** :
   - `.asset-container` verrouille `aspect-ratio: var(--asset-w) / var(--asset-h)` sans `object-fit`, conserve un fond `#ffffff` y compris en mode sombre, et fournit un zoom panoramique accessible via `<dialog>` (avec centrage automatique sur la cible `?` sur mobile).
4. **Core Web Vitals & Lighthouse** :
   - Pré-rendu HTML de l'état initial `5ème` (`CLS = 0,000`), dimensions `width`/`height` sur toute image, scores Lighthouse vérifiés à **`100 / 100 / 100 / 100`** (*Accessibility*, *Best Practices*, *SEO*, *Agentic Browsing*) sur bureau et mobile `320 × 640 px` (clair et sombre).

---

## 4. Politique de Sécurité (`CSP`) et Stockage Local

### A. `Content-Security-Policy` stricte
Déclarée dans `base.html` :
```text
default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self'; connect-src 'self'; manifest-src 'self'; base-uri 'self'; form-action 'none'
```
- Aucun script inline exécutable, aucun attribut `onclick=...`, aucune ressource distante.
- Toute donnée lue depuis `localStorage` ou saisie par l'utilisateur est injectée dans le DOM **exclusivement via `textContent`** (jamais `innerHTML`).

### B. Schéma de stockage local (`v1` actuel → `v2` Phase 2)
- **Actuel (`v1`)** :
  - `osarai:v1:grade` : portée active (`6eme`, `5eme`, `4eme`, `3eme`, `cycle-4`, `all`).
  - `osarai:v1:theme` : préférence manuelle (`light` / `dark`, supprimée si identique au système).
  - `osarai:v1:progress:<cycle>:<subject>:<slug>` : `{ cards: { [item_id]: { state, updated_at } }, quiz: { best_score, total, missed_ids, updated_at } }`.
  - `osarai:v1:flags` : panier de signalements en quarantaine (`osarai-feedback-v1`).
  - Sauvegarde portable : `osarai-backup-v1.json` + appel conditionnel à `navigator.storage.persist()` (mitigation de la purge à 7 jours de Safari/iPadOS).
- **Évolution planifiée (`v2` — Jalon 2.2 `v1.0.0`)** :
  - Module unifié `storage.js` avec migration automatique sans perte `v1 → v2`, état FSRS complet par `card_id`, historique QCM par notion et par tentative, journal d'activité quotidien `osarai:v2:activity`, catalogue léger `dist/catalog.json` et sauvegarde `osarai-backup-v2.json` rétrocompatible `v1`.
