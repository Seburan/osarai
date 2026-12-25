# ADR 0002 — Chaîne 100 % Python (`uv`) et Portail Statique Sans Serveur

- **Statut** : Acceptée
- **Date** : 2026-11-15 (formalisée en ADR le 2026-12-25)

## Contexte
Osarai cible des collégiens de 11 à 15 ans (soumis en France au seuil RGPD de 15 ans pour le consentement numérique) et doit rester déployable à coût nul sur GitHub Pages avec une maintenance soutenable par un ou quelques mainteneurs. Par ailleurs, la syntaxe Cloze d'Anki (`{{c1::...}}`) entre en conflit avec Liquid (Jekyll), et multiplier les runtimes (`Python` + `Node.js` + `Ruby`) alourdit chaque machine de développement et chaque workflow CI.

## Décision
1. Standardiser un **environnement unique `Python >= 3.12`** géré par [`uv`](https://docs.astral.sh/uv/) (`pyproject.toml` + `uv.lock`, zéro `package.json`, zéro `Gemfile`, zéro appel API LLM payant).
2. Compiler un **portail HTML statique pré-rendu** (`Jinja2` + `markdown-it-py`) enrichi d'**îlots JavaScript ES Modules natifs** et de [`KaTeX`](https://katex.org/) auto-hébergé dans le dépôt.
3. Imposer une architecture **zéro serveur, zéro compte, zéro cookie et CSP stricte (`default-src 'none'`)**, toute progression et quarantaine de signalement restant stockée localement dans le navigateur et portable via export/import JSON (`osarai-backup`).

## Alternatives écartées
- Double chaîne Python + Astro / `Node.js` (duplication des schémas et de l'écosystème).
- Jekyll / Ruby (conflit syntaxique direct avec `{{c1::...}}`).
- SPA coquille vide chargeant des JSON (perte du pré-rendu HTML sans JS, des aperçus Open Graph par leçon et du référencement naturel).
- Backend authentifié pour la progression (surface RGPD mineurs, coûts d'hébergement et de maintenance).

## Conséquences
- Build complet hors-ligne en quelques secondes, hébergement gratuit sur GitHub Pages, protection native de la vie privée des mineurs.
- Les fonctionnalités riches de Phase 2 (répétition espacée FSRS, page `/progression/`, gamification locale) doivent être conçues en JavaScript natif léger et persistance navigateur portable (`osarai-backup-v2.json`).
