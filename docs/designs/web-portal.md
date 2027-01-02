# Portail Web Statique, Modern Web Guidance & Stockage Local

Ce document décrit l'architecture du compilateur statique ([`src/osarai/site_builder.py`](../../src/osarai/site_builder.py)), les gabarits Jinja2 (`src/osarai/templates/`), les îlots client (`src/osarai/web_assets/`) et les garanties de sécurité, d'accessibilité et de conformité **Modern Web Guidance**.

---

## 1. Architecture « Pages Pré-Rendues + Îlots JS »

Osarai génère un site **100 % statique** déployable sur GitHub Pages (y compris sous un sous-chemin `--base-url "/osarai"`) :
- **Contenu lisible sans JavaScript** : les fiches de synthèse (`summary.md`), le guide utilisateur (`/guide/`), la navigation par matière, les thèmes à venir et les crédits légaux *TASL* sont pré-rendus en HTML au build via `Jinja2` (`autoescape=True`) et `markdown-it-py` (`html=False` + plugin `texmath` à délimiteurs `brackets`).
- **Rendu mathématique 100 % local** : [`KaTeX`](https://katex.org/) (licence `MIT`) et ses polices `.woff2` sont embarqués sous `src/osarai/web_assets/vendor/katex/` — aucune requête vers un CDN tiers.
- **Îlots JS ES Modules natifs** (`src/osarai/web_assets/js/`) : zéro bundler, zéro framework, zéro `Node.js` :
  - `theme-init.js` : script synchrone minimal dans `<head>` évitant tout flash lumineux (*FOUC*) lors du chargement du thème clair/sombre choisi.
  - `srs.js` : planificateur pur et déterministe **FSRS-5** côté client (zéro dépendance, 19 paramètres standards, calcul de stabilité `S`, difficulté `D`, probabilité de rétention `R`, fenêtre de rappel anticipé *learn-ahead* de `20 min`, classification exacte `getProgressBucket` / `isItemToReview`, suivi rétrocompatible `had_again` pour la persévérance, et protection des révisions anticipées *veille de contrôle*).
  - `gamification.js` : moteur pur et déterministe de gamification bienveillante sans XP (`TIER_META` `★☆☆`/`★★☆`/`★★★` par notion clé, chapitre et matière, régularité hebdomadaire lundi–dimanche via `Temporal.PlainDate` + repli midi local sans dérive DST, et collection globale de `15` badges multi-niveaux totalisant `57` paliers `I · Bronze` → `IV · Platine`).
  - `storage.js` : couche de stockage local unifiée `v2`, migration automatique idempotente et sans perte `osarai:v1:progress:*` → `osarai:v2:progress:*`, journal d'activité quotidien (`365` jours), objectif hebdomadaire (`weekly_goal_days`), suivi des paliers annoncés (`seen_badges`), calcul synchrone `computeStoredThemeTierSync()` pour `subject.html`, export `osarai-backup-v2.json`, import validé (`v1`/`v2`, fusion ou remplacement) et réinitialisations granulaires.
  - `app.js` : orchestration globale (migration `v1→v2`, filtrage unifié par niveau/cycle `#grade-select`, onglets ARIA + `?tab=` + `hidden="until-found"`, `<dialog>` zoom panoramique mobile, repli léger Popover/Dialog, pastille synchrone `#header-due-badge`, bandeau de reprise `#home-srs-banner` et injection synchrone `initSubjectTierBadges()` sur `subject.html`).
  - `search.js` : recherche instantanée en mémoire sur `dist/search-index.json` (insensible aux accents et ligatures, `< 50 ms`).
  - `flashcards.js` : cartes `basic`, cartes `cloze` dépliées par indice, masques CSS & flèches SVG `role="pointer"`, mode **À réviser (SRS)** par défaut (`?filter=due`, cartes dues + learn-ahead `20 min` + lots mélangés de `10` nouvelles), modes *Toutes (libre)* et *Essentielles* avec ordre **Par notion** / **Aléatoire**, 4 boutons FSRS avec intervalles projetés et raccourcis clavier `Espace`, `1`–`4`, `←`/`→`.
  - `quiz.js` : QCM 4 choix avec mode **À réviser (SRS)** par défaut (`?mode=due`, FSRS-5 automatique sans bouton d'auto-évaluation : juste → `Bien`, faux → `À revoir`, séries adaptatives de `10` questions), mode *Toutes (libre)* avec filtres de difficulté et ordre **Par notion** / **Aléatoire**, mélange uniforme Fisher-Yates des 4 choix dans tous les modes (`crypto.getRandomValues`), bouton *Passer (pas encore vu)* neutre (`S`), explication immédiate, suivi par question (`items[item_id].srs`) et historique des `50` dernières séances (`attempts[]`).
  - `progression.js` : tableau de bord `/progression/` alimenté par `dist/catalog.json`, `storage.js` et `gamification.js` (file quotidienne unifiée Cartes + QCM avec mise en pause réversible, section pré-rendue *Étoiles, régularité & badges* avec sélecteur d'objectif hebdomadaire, bandeau en ligne fermable d'annonce de nouveaux paliers, collection `<details>` de `15` badges multi-niveaux avec barres natives `<progress>`, compteurs exacts `validés / total` et barres 4 paliers SRS symétriques Cartes/QCM, étoiles par matière/thème/notion, courbes SVG doublées de tableaux `sr-only`, gestion des sauvegardes et réinitialisations confirmées).
  - `feedback.js` : quarantaine locale immédiate par `(item_id, content_hash)` et export `osarai-feedback-v1` (partage mobile / presse-papiers / GitHub Issue plafonné à `<= 5 500` octets encodés).

---

## 2. Routes Générées par `build-site`

| Route compilée dans `dist/` | Gabarit Jinja2 | Rôle |
| :--- | :--- | :--- |
| `/` | `home.html` | Accueil filtrable par classe (`6ème`, `5ème`, `4ème`, `3ème`), `Cycle 4` ou `Tout le collège`, affichant toutes les matières dont le curriculum existe |
| `/<cycle>/<subject>/` | `subject.html` | Liste complète des thèmes de la matière dans l'ordre officiel du BO : thèmes publiés cliquables (enrichis de façon synchrone par leur pastille d'étoiles `★☆☆`/`★★☆`/`★★★`) + thèmes non encore rédigés grisés (`theme-card--unpublished`, sans `<a>`, non tabulables) |
| `/<cycle>/<subject>/<theme_slug>/` | `theme.html` | Page de révision à 4 onglets (*Fiche de synthèse* avec bandeau `related_themes` en fin de cours, *Cartes mémoire*, *Quiz QCM*, *Ressources*) et données pré-rendues `#theme-data` |
| `/guide/` et `/guide/<eleve\|parent\|enseignant>/` | `guide.html` | Documentation utilisateur grand public compilée depuis `docs/guide/*.md` (`v0.9.0`) |
| `/progression/` | `progression.html` | Tableau de bord local SRS + QCM, file « À réviser aujourd'hui », étoiles de maîtrise, objectif hebdomadaire, `15` badges multi-niveaux (`57` paliers), maîtrise par notion clé, courbes SVG accessibles, export/import/reset (`v0.10.0`–`v0.11.0`) |
| `/catalog.json`, `/search-index.json`, `/manifest.webmanifest` | — | Catalogue des thèmes/notions/items pour `/progression/`, index de recherche et manifeste Web App installable sur écran d'accueil mobile/iPadOS |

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

### B. Schéma de stockage local (`v2` en vigueur depuis `v0.10.0`)

> Référence décisionnelle : [`ADR 0006 — Répétition espacée FSRS-5 côté client et stockage local v2`](../adr/0006-client-side-fsrs-and-local-storage-v2.md).

- **Préférences transversales (rétrocompatibles `v1`)** :
  - `osarai:v1:grade` : portée active (`6eme`, `5eme`, `4eme`, `3eme`, `cycle-4`, `all`).
  - `osarai:v1:theme` : préférence manuelle (`light` / `dark`, supprimée si identique au système ; lue par `theme-init.js`).
  - `osarai:v1:flags` : panier de signalements en quarantaine (`osarai-feedback-v1`).
- **Progression et activité `v2` (`storage.js`)** :
  - `osarai:v2:progress:<cycle>:<subject>:<slug>` :
    - `cards[item_id]` : état FSRS-5 (`state`: `new | learning | review | relearning`, stabilité `s` en jours, difficulté `d` dans `[1, 10]`, `reps`, `lapses`, `last_rating`, `had_again`, `due`, `last_review`).
    - `quiz` : `best_score`, `total`, `missed_ids`, `updated_at`, détail `items[item_id]` (`attempts`, `correct`, `last_ok`, `updated_at`, `srs`: état FSRS-5 automatique) et `attempts[]` (`50` dernières séances `{ date, score, answered, total, mode }`).
    - `srs_paused` : booléen réversible masquant un chapitre (ex. après un contrôle) de la file quotidienne et des pastilles de rappel sans supprimer sa maîtrise ni son historique.
  - `osarai:v2:activity` : agrégat journalier local glissant sur `365` jours (`days[YYYY-MM-DD] = { cards_reviewed, quiz_answered, themes_touched }`).
  - `osarai:v2:meta` : métadonnées locales (`migrated_v1_at`, `last_export_at` pour le rappel de sauvegarde à 14 jours, `weekly_goal_days` dans `[2, 5]`, `seen_badges` au format `"<badge_id>:<tier>"` — exportés de façon optionnelle et rétrocompatible dans `osarai-backup-v2.json`).
- **Migration sans perte & Sauvegarde portable** :
  - Migration automatique idempotente de tout `osarai:v1:progress:*` au démarrage (`connu` → `review` `s=4 j`, `a_revoir` → `relearning` due immédiatement, `quiz` préservé).
  - Export **`osarai-backup-v2.json`** et import validé rétrocompatible **`osarai-backup-v1.json`** avec aperçu et choix **Fusionner** (par date la plus récente) ou **Remplacer**, plus appel conditionnel à `navigator.storage.persist()` (mitigation de la purge Safari/iPadOS à 7 jours).
