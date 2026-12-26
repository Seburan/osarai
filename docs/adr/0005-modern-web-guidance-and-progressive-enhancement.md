# ADR 0005 — Conformité *Modern Web Guidance* et Amélioration Progressive

- **Statut** : Acceptée
- **Date** : 2026-12-25

## Contexte
Osarai est un portail web statique sans bundler ni framework JS, utilisé au quotidien par des collégiens sur des appareils très variés (smartphones compacts `320 CSS px`, iPadOS/Safari, PC de collège, lecteurs d'écran, modes clair/sombre et contraste élevé). Les API natives HTML/CSS évoluent rapidement (`<dialog closedby="any">`, `[popover]`, `light-dark()`, `hidden="until-found"`, `text-wrap`, `<search>`, `content: "›" / ""`, container queries), tandis que les habitudes héritées ou les polyfills tiers alourdissent le site et introduisent des dettes de maintenance ou de sécurité (CSP).

## Décision
1. **Référentiel obligatoire sur tout le projet** : toute création ou modification de gabarit HTML (`src/osarai/templates/`), de CSS (`src/osarai/web_assets/css/`) ou de script client (`src/osarai/web_assets/js/`) doit consulter au préalable les guides pertinents de **`modern-web-guidance`** avant écriture du code.
2. **Politique Navigateur (*Browser Support Policy*)** :
   - Utiliser directement les primitives **Baseline Widely Available** sans surcouche.
   - Adopter les primitives **Newly Available** ou **Limited Availability** en **amélioration progressive** (`@supports`, `light-dark()`, `<dialog closedby="any">`, `[popover]`, `hidden="until-found"`, `<meta name="text-scale" content="scale">`, `text-wrap: balance/pretty`, `position-area`).
   - **Interdiction de tout polyfill externe (npm ou CDN)** : uniquement des replis CSS natifs ou un repli JavaScript local léger (`<= 25` lignes) conditionné par une détection sur le prototype (`HTMLDialogElement.prototype`, `HTMLElement.prototype`).
3. **Critères d'acceptation vérifiés systématiquement (Chrome DevTools & Lighthouse)** :
   - Sémantique native (landmarks, `<nav aria-label>`, `<button>` vs `<a>`, `[aria-current="page"]`, `<dialog>.showModal()`, `<details>`), zéro ARIA redondant.
   - Accessibilité **WCAG 2.2 AA / RGAA** : contrastes `>= 4,5:1` (texte) et `>= 3:1` (bordures, focus, indicateurs non-couleur), `@media (forced-colors: active)`, cibles tactiles `>= 44 px` sans `height` fixe (WCAG 1.4.12), zéro débordement horizontal à `320 × 640 px` (WCAG 1.4.10), zoom `200 %` (WCAG 1.4.4) et respect de `prefers-reduced-motion`.
   - Maintien des scores **Lighthouse à `100 / 100 / 100 / 100`** (*Accessibility*, *Best Practices*, *SEO*, *Agentic Browsing*), `CLS = 0,000` et `0` erreur console/réseau sur bureau et mobile en modes clair et sombre.

## Alternatives écartées
- Recourir à un framework UI / bibliothèque de composants tierce ou charger des polyfills CDN (violation de la CSP sans requête externe et alourdissement inutile).
- Geler le HTML/CSS sur des motifs anciens (div cliquables, modals JS artisanaux avec focus-trap manuel) au détriment de l'accessibilité native et de la maintenabilité.

## Conséquences
- Chaque jalon de la Phase 2 (`/guide/` en `v0.9.0`, `/progression/` et SRS en `v0.10.0`, gamification en `v0.11.0`) bénéficie d'une interface légère, native, accessible et pérenne, validée objectivement dans Chrome DevTools.
