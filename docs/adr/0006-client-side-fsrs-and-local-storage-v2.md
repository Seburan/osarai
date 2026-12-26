# ADR 0006 — Répétition Espacée FSRS-5 Côté Client et Stockage Local `v2`

- **Statut** : Acceptée (`v0.10.0`)
- **Date** : 2026-12-25

## Contexte

En Phase 1 (`v0.1` à `v0.9`), Osarai ne stockait qu'un statut binaire par carte mémoire (`a_revoir` / `connu`) et un meilleur score global par QCM (`osarai:v1:progress:*`). Ce modèle ne permettait ni de planifier les révisions juste avant l'oubli, ni de mesurer finement la maîtrise par notion clé (`key_concepts`), ni de fusionner proprement la progression entre deux appareils familiaux. Parallèlement, la contrainte d'architecture (ADR 0002) impose un fonctionnement **100 % statique, zéro serveur, zéro compte et zéro dépendance JavaScript externe**.

## Décision

1. **Planificateur ouvert FSRS-5 en JavaScript natif (`src/osarai/web_assets/js/srs.js`)** :
   - Implémentation pure et déterministe de l'algorithme ouvert **FSRS-5** (19 paramètres par défaut, zéro dépendance) évitant l'*ease hell* de SM-2 et fournissant directement la stabilité `S` (jours), la difficulté `D` (`[1, 10]`), la date d'échéance `due` et la probabilité de rétention `R(t)`.
   - Interface graduée à **4 boutons** (*À revoir*, *Difficile*, *Bien*, *Facile*) affichant le délai projeté, complétée par une **protection de révision anticipée** (*mode Révision libre / veille de contrôle*) : réviser une carte déjà en état `review` avant son échéance et la réussir (*Bien* / *Facile*) ne raccourcit jamais sa stabilité ni sa date de prochaine révision.
   - `4` paliers lisibles de maîtrise par carte : *Nouvelle*, *En apprentissage* (`S < 7 j` ou `relearning`), *En consolidation* (`7 <= S < 21 j`), *Maîtrisée* (`S >= 21 j` et `R >= 0,7`).
2. **Stockage local unifié `v2` et migration transparente (`src/osarai/web_assets/js/storage.js`)** :
   - Clés par thème `osarai:v2:progress:<cycle>:<subject>:<slug>` réunissant l'état FSRS par `item_id`, l'historique QCM détaillé (`items[item_id]` + `attempts[]` borné à `20` séances) et un indicateur réversible `srs_paused` permettant de masquer un chapitre des notifications après un contrôle sans effacer son historique, complétées par un journal d'activité local glissant sur `365` jours (`osarai:v2:activity`) et des métadonnées (`osarai:v2:meta`).
   - Migration idempotente et sans perte au premier chargement (`connu` → `review` `s = 4 j`, `a_revoir` → `relearning` due immédiatement, `quiz` préservé).
   - Export **`osarai-backup-v2.json`** et import validé rétrocompatible **`osarai-backup-v1.json`** avec aperçu structuré et choix **Fusionner** (horodatage le plus récent) ou **Remplacer**, ainsi que réinitialisation granulaire (*thème*, *matière* ou *tout*) nettoyant également les éventuelles clés `v1` correspondantes.
3. **Catalogue statique léger `dist/catalog.json`, métriques sur le total & File groupée par thème sur `/progression/`** :
   - `build-site` émet `dist/catalog.json` (`schema: "osarai-catalog-v1"`) contenant uniquement les métadonnées, notions clés et identifiants/hashes actifs (zéro duplication HTML de cartes ou de questions).
   - Les pourcentages Cartes (`consolidées / total`) et QCM (`réussis / total`) sont alignés sur les totaux actifs du niveau, de la matière, du thème et de chaque notion clé (la précision sur les questions déjà testées figurant en sous-texte informatif), afin d'éviter des taux globaux trompeurs après quelques essais.
   - La page `/progression/` calcule en mémoire la file quotidienne « À réviser aujourd'hui » (excluant les thèmes en pause, réactivables en 1 clic) et ouvre directement les thèmes concernés via lien profond `?tab=flashcards&filter=due`.
   - La pastille de l'en-tête (`#header-due-badge`) et le bandeau d'accueil (`#home-srs-banner`) sont calculés de façon synchrone sur `localStorage` en `< 1 ms` sans aucune requête réseau.

## Alternatives écartées

- **Algorithme SM-2 classique** : sujet au blocage d'*ease factor* (*ease hell*) lorsque l'élève utilise régulièrement le bouton *Difficile*, et dépourvu de probabilité de rétention `R` pour caractériser les paliers de maîtrise.
- **Session mixte multi-thèmes compilant le HTML de toutes les cartes dans un seul méga-JSON** : alourdirait fortement la bande passante mobile et dupliquerait l'intégralité du rendu des cartes et des schémas hors de leurs pages thèmes.
- **Bibliothèque FSRS npm (`ts-fsrs`)** : contraire à ADR 0002 (zéro `Node.js` / zéro dépendance JS externe).

## Conséquences

- Les identifiants permanents monotones (`card_id`, `card_id#cK`, `quiz_id`, ADR 0003) portent désormais un historique SRS durable compatible avec le futur export Anki (`.apkg`, Jalon 2.5) et les futurs badges de maîtrise (Jalon 2.3).
- Toute donnée issue de `localStorage` ou d'un fichier `.json` importé est validée contre la regex de clé et injectée exclusivement via `textContent` dans le DOM, préservant intégralement la CSP stricte (`default-src 'none'`).
