---
name: update-theme
description: Mettre à jour en mode interactif HITL un thème existant du collège (migration vers schema_version 2 avec 3 à 5 cartes et QCM par concept clé, ou alignement sur une évolution du programme officiel curriculum/) sans jamais casser ses identifiants permanents.
---

# Compétence `update-theme` — Mise à Niveau d'un Thème Existant sans Rupture d'ID (HITL)

Utilisez cette compétence pour mettre à niveau un dossier `content/<cycle>/<matiere>/<theme_slug>/` déjà publié lorsqu'une évolution des spécifications (`schema_version: 1` → `2`) ou une modification du programme officiel (`curriculum/<cycle>/<matiere>.yaml`) est signalée par `uv run osarai audit-themes` ou `uv run osarai validate`.

Lisez au préalable `AGENTS.md` et l'entrée correspondante du thème dans `curriculum/<cycle>/<matiere>.yaml`.

---

## Étape 1 — Diagnostic déterministe préalable (`audit-themes` & `validate`)

1. Inspectez l'état exact du thème cible (ou de tous les thèmes à mettre à niveau avec `--outdated-only`) :
   ```bash
   uv run osarai audit-themes --theme content/<cycle>/<matiere>/<theme_slug> --json
   uv run osarai validate --theme content/<cycle>/<matiere>/<theme_slug> --json
   ```
2. Relevez dans la sortie JSON de `audit-themes` :
   - `schema_version` actuelle et `latest_schema_version` (`2`),
   - la distribution par concept (`cards_per_concept_min_max`, `quiz_per_concept_min_max`),
   - `curriculum_status` (`"synced"` | `"drift"` | `"missing_hash"`), `expected_curriculum_sha256` et la liste `reasons`.
3. **Règle d'étanchéité `CC BY-SA 4.0`** : tant que vous modifiez `meta.yaml`, `summary.md`, `flashcards.yaml` ou `quiz.yaml`, ne consultez **aucun** lien externe de `resources.yaml` ni aucun site propriétaire ou `CC BY-NC-SA`. Appuyez-vous exclusivement sur le cours existant, sur `curriculum/` (*Etalab 2.0*) et, si de nouvelles notions doivent être documentées, sur `uv run osarai fetch-grounding` (*Vikidia FR*, *Wikipédia FR*) et `uv run osarai fetch-commons` (*Wikimedia Commons*).

---

## Étape 2 — Volet A : Alignement sur une évolution du programme officiel (`curriculum_status == "drift"`)

Si `curriculum_status` vaut `"drift"` (ou si `CURRICULUM_DRIFT_WARNING` apparaît) :

1. Comparez `title`, `reperes_levels`, `attendus_bo`, `scope_exclusions` et `related_themes` entre `curriculum/<cycle>/<matiere>.yaml` et `meta.yaml`.
2. Mettez à jour `title`, `reperes_levels`, `scope_exclusions` et `summary.md` (en veillant à inclure `## Méthodes et exercices-types résolus` si absente) pour refléter fidèlement le programme officiel et les attendus réels d'un contrôle en classe.
3. Si une notion a été retirée du programme ou basculée dans `scope_exclusions` :
   - Supprimez de `flashcards.yaml` / `quiz.yaml` les cartes et questions devenues hors-programme.
   - Ajoutez impérativement chaque `id` parent retiré dans `meta.yaml -> retired_ids` **sans jamais décrémenter `last_card_seq` ni `last_quiz_seq`**.
4. Si un nouvel attendu du programme requiert un complément documentaire ou visuel :
   - Utilisez `uv run osarai fetch-grounding --url "https://fr.vikidia.org/wiki/..." --theme content/<cycle>/<matiere>/<theme_slug> --json` pour tracer automatiquement le crédit *TASL* dans `sources_used`, et `uv run osarai fetch-commons` si un nouveau schéma est nécessaire.

---

## Étape 3 — Volet B : Mise à niveau vers `schema_version: 2` (`3..5` cartes et QCM par `key_concept`)

1. **Vérification du découpage `key_concepts` (`3..15` concepts clés) et de `attendus_indices`** :
   - Vérifiez que `meta.yaml -> key_concepts` compte entre `3` et `15` concepts clés et que leurs listes `attendus_indices` (`1..len(attendus_bo)`) couvrent `100 %` des `attendus_bo` du thème dans `curriculum/`.
   - Si un concept existant concentre `>= 7` cartes ou QCM, scindez-le en deux `concept_id` distincts dans `meta.yaml` et répartissez le champ `concept_id` sur les cartes/questions existantes correspondantes (**en gardant leurs `id` intacts**).
2. **Invariants d'immuabilité absolus sur l'existant** :
   - Ne renommez, ne réattribuez et ne supprimez **jamais** silencieusement un `id` existant (`cNNNN`, `qNNNN`).
   - Ne modifiez **jamais** le `type` (`basic` ↔ `cloze`) d'une carte existante.
3. **Complétion proportionnelle des exercices (`3..5` par `concept_id`)** :
   - Pour chaque `concept_id` comptant `< 3` cartes dans `flashcards.yaml` ou `< 3` questions dans `quiz.yaml`, rédigez les éléments complémentaires pour atteindre la cible **`3` à `5` cartes** et **`3` à `5` QCM** par concept (tolérance `6` en avertissement, `>= 7` bloquant).
   - **Omettez systématiquement le champ `id`** sur toutes les nouvelles entrées.
   - Respectez les standards pédagogiques et techniques d'`AGENTS.md` :
     - **Atomicité et variété** : aucune question en doublon, ~70 % `priority: "essentiel"` / ~30 % `approfondissement` sur les cartes, et panachage équilibré `facile` / `moyen` / `difficile` sur chaque concept au QCM avec 3 distracteurs plausibles et une `explanation` précise.
     - **Cloze sans synonyme** : omettez `::indice` par défaut (`{{c1::réponse}}`) en plaçant le contexte dans la phrase autour du trou ; réservez `::indice` aux seules méta-catégories de format (`sigle`, `nombre`, `pourcentage`, `date`, `unité`, `formule`, `continent`, `pays`, ou `X ou Y ?`).
     - **LaTeX / KaTeX en YAML 1.2** : dans `flashcards.yaml` et `quiz.yaml`, utilisez **exclusivement `\(...\)`** en ligne (`\[...\]` y est interdit et réservé à `summary.md` encadré par une ligne vide avant et après) avec `\text{...}` (jamais `\ce{...}` ni commande LaTeX hors délimiteurs), ne placez jamais `^` ou `_` juste après un espacement LaTeX (`\(37\,\text{°C}\)`, jamais `\(37\,^\circ\text{C}\)`), groupez tout exposant/indice multiple (`x^{2^3}`) et doublez toujours les antislashs dans les chaînes entre guillemets doubles (`"\\(\\text{CO}_2\\)"`).
4. **Attribution monotone des identifiants et empreinte `curriculum_sha256`** :
   - Attribuez automatiquement les nouveaux identifiants séquentiels :
     ```bash
     uv run osarai assign-ids --theme content/<cycle>/<matiere>/<theme_slug> --json
     ```
   - Dans `meta.yaml`, réglez `schema_version: 2` et renseignez `curriculum_sha256: "<expected_curriculum_sha256>"` tel qu'indiqué par `audit-themes`.

---

## Étape 4 — Contrôle visuel HITL, validation Git et mise en ligne

1. Si un élément visuel `front_occluded` a été ajouté ou modifié, générez et vérifiez avec l'humain (HITL) les aperçus `--full.png`, `--mobile-800w.png` (`800 px`) et `--zoom.png` :
   ```bash
   uv run osarai preview-occlusions --theme content/<cycle>/<matiere>/<theme_slug> --json
   ```
2. Présentez à l'humain (HITL) le récapitulatif des ajouts/modifications par `key_concept`.
3. Exécutez la vérification complète hors-ligne et l'audit de conformité final :
   ```bash
   uv run osarai audit-themes --theme content/<cycle>/<matiere>/<theme_slug> --json
   uv run osarai validate --against-ref origin/main --json
   uv run osarai build-site --output dist --base-url ""
   ```
   *(Confirmez que `needs_update` vaut `false`, `curriculum_status` vaut `"synced"` et `error_count` vaut `0`).*
4. Si la mise à jour fait l'objet d'une version déployée en ligne, synchronisez les 4 fichiers de version (`src/osarai/__init__.py`, `pyproject.toml`, `uv.lock` via `uv sync --frozen --reinstall-package osarai`, et `CHANGELOG.md`) conformément à `AGENTS.md` §4.3.
