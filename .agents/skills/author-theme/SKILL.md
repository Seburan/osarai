---
name: author-theme
description: Rédiger en mode interactif HITL un thème complet du collège (cours synthétique, illustrations Wikimedia Commons masquées, cartes mémoire, QCM et ressources externes) en 2 phases étanches sous licence CC BY-SA 4.0.
---

# Compétence `author-theme` — Rédaction Séquentielle d'un Thème en 2 Phases (HITL)

Cette compétence guide la création complète d'un dossier `content/<cycle>/<matiere>/<theme_slug>/` en **deux phases strictement séparées** afin d'empêcher toute contamination des textes `CC BY-SA 4.0` par des ressources externes propriétaires ou `CC BY-NC-SA`.

Lisez au préalable `AGENTS.md` et la tranche du thème visé dans `curriculum/<cycle>/<matiere>.yaml`.

---

## Phase 1 — Cadrage officiel, visuels libres, rédaction sous `CC BY-SA 4.0` et verrouillage hors-ligne

> **Règle d'étanchéité de Phase 1** : durant toute la Phase 1, n'interrogez **aucun** site externe hors `fetch-grounding` (*Vikidia FR*, *Wikipédia FR*) et `fetch-commons` (*Wikimedia Commons*). N'exécutez pas `probe-links` avant que la validation de Phase 1 n'ait retourné le code `0`.

### 1.1 Cadrage sur le programme officiel et squelette initial
1. Identifiez si besoin le chemin exact `content/<cycle>/<matiere>/<theme_slug>` parmi les thèmes restant à rédiger via `uv run osarai audit-coverage --missing-only` (ou `--grade 5eme`), puis lisez uniquement l'entrée `theme_slug` correspondante dans `curriculum/<cycle>/<matiere>.yaml` (`title`, `macro_theme_bo`, `reperes_levels`, `attendus_bo`, `scope_exclusions`).
2. Créez le dossier `content/<cycle>/<matiere>/<theme_slug>/` et initialisez :
   - le squelette de `meta.yaml` (`schema_version: 2`, `cycle`, `subject`, `subject_code`, `theme_slug`, `title` identique à `curriculum/`, `reperes_levels`, `scope_exclusions`, `curriculum_sha256` récupéré via `uv run osarai audit-themes --theme content/<cycle>/<matiere>/<theme_slug> --json`, `qa_status: "hitl_verified"`, `key_concepts` comprenant `3` à `15` notions clés **dont les champs `attendus_indices: [1..N]` couvrent collectivement 100 % des `attendus_bo` du thème**, `sources_used: []`, `last_card_seq: 0`, `last_quiz_seq: 0`, `retired_ids: []`),
   - `assets.yaml` vide (`schema_version: 1` et `assets: []`),
   - `resources.yaml` temporairement vide (`schema_version: 1` et `resources: []`).

### 1.1bis Matrice des attendus d'un contrôle réel (*Classroom Exam Blueprint*) — AVANT `fetch-grounding`
Avant d'interroger *Vikidia* ou *Wikipédia*, mobilisez les textes officiels Éduscol (`attendus_bo`) **et** votre connaissance pédagogique des évaluations scolaires du collège français pour dresser mentalement la **check-list exhaustive d'un vrai contrôle en classe** sur ce chapitre :
1. **Mécanismes et grandeurs clés** (ex. *compression/raréfaction sans transport de matière*, unités et ordres de grandeur exigés par cœur) ;
2. **5 à 8 définitions canoniques** attendues mot pour mot au contrôle ;
3. **Expériences de cours / schémas / documents classiques** (ex. cloche à vide, eau de chaux, expérience témoin/test) ;
4. **`1` à `3` exercices-types incontournables du devoir surveillé** avec leur méthode de rédaction attendue (*Données → Formule → Unités → Calcul → Phrase-réponse* ; analyse de document/graphique) ;
5. **Contrôle de cohérence du découpage** : si une notion majeure d'un contrôle réel sur ce sujet est bloquée par une `scope_exclusion` intra-cycle artificielle de `curriculum/`, signalez-le immédiatement à l'utilisateur (ou vérifiez si elle est couverte par un thème frère relié via `related_themes`) au lieu de rédiger un chapitre amputé.
6. **Affectation réaliste de `reperes_level`** : étiquetez au niveau de base du thème (`reperes_levels[0]`, ex. `5eme`) **tout le socle standard** évalué lorsqu'un enseignant traite ce chapitre ; ne réservez `4eme` ou `3eme` sur un `key_concept` qu'aux extensions véritablement propres à une classe supérieure.

### 1.2 Documentation source compatible `CC BY-SA 4.0` (`fetch-grounding`)
> **Rôle de `fetch-grounding`** : *Vikidia FR* et *Wikipédia FR* servent à **vérifier factuellement** les valeurs, dates et repères scientifiques et à assurer la traçabilité *TASL* sous licence libre (`CC BY-SA 4.0`). Ils ne constituent **jamais un plafond éditorial** : n'omettez jamais un mécanisme, un ordre de grandeur ou une méthode d'exercice-type du contrôle au seul motif qu'un court article Vikidia ne le mentionne pas.

1. Recherchez d'abord sur *Vikidia FR* (calibré 8–13 ans), puis si nécessaire sur une section ciblée de *Wikipédia FR* :
   ```bash
   uv run osarai fetch-grounding --search "<requête>" --domain fr.vikidia.org --json
   uv run osarai fetch-grounding --url "https://fr.vikidia.org/wiki/<Article>" --theme content/<cycle>/<matiere>/<theme_slug> --json
   ```
   *(Sur Wikipédia FR, utilisez `--section "<Titre de section>"` pour éviter de charger des détails de niveau lycée exclus par `scope_exclusions`).*
2. Vérifiez que `meta.yaml -> sources_used` a bien reçu automatiquement les crédits *TASL* complets.

### 1.3 Recherche et import d'illustrations Wikimedia Commons (`fetch-commons`)
1. Recherchez 1 à 3 schémas didactiques ou cartes thématiques (privilégiez les versions francophones ou SVG multilingues) :
   ```bash
   uv run osarai fetch-commons --search "<mots-clés en français ou anglais>" --json
   ```
2. Importez chaque illustration retenue au palier standard `1280 px` :
   ```bash
   uv run osarai fetch-commons --file "File:<Nom_exact>" --theme content/<cycle>/<matiere>/<theme_slug> --asset-id <slug-court> --json
   ```
3. Inspectez visuellement l'image importée (`content/.../assets/<filename>`) ainsi que sa **grille graduée `0..100 %`** générée hors Git dans `.osarai_tmp/previews/<filename>--grid.png`, puis distinguez dans `assets.yaml` les **deux catégories d'illustrations** :
   - **Catégorie A — Illustration avec texte imprimé à masquer (`has_labels: true`, par défaut)** : schémas légendés, graphiques chiffrés → relevez `{x, y, w, h}` pour recouvrir le texte avec `role: "target"` (badge `"?"`) et `role: "mask"` (autres légendes qui trahiraient la réponse).
   - **Catégorie B — Illustration sans texte / carte muette (`has_labels: false`)** : fonds de carte géographique, photographies muettes → **ne masquez jamais le pays ou la zone** avec un rectangle opaque ; relevez la pointe `{x, y}` **exactement au milieu géométrique** du pays ou de la zone à identifier (jamais sur sa bordure) et la position déportée `{from_x, from_y}` (`3..97 %`) du badge `"?"` dans une zone neutre (océan, marge) avec `role: "pointer"`.

### 1.4 Rédaction pédagogique (`summary.md`, `flashcards.yaml`, `quiz.yaml`)
1. **`summary.md`** :
   - Démarrez directement au niveau `##` (aucun `# ` de niveau 1) avec les **cinq sections obligatoires dans l'ordre** :
     1. `## L'essentiel à retenir`
     2. `## Définitions clés`
     3. `## Méthodes et exercices-types résolus` (`1` à `3` exercices classiques de contrôle résolus pas à pas avec la rédaction attendue par les enseignants : énoncé court, méthode/formule, conversions d'unités, calcul détaillé ou analyse guidée, et phrase-réponse)
     4. `## Schémas et repères` (tableaux d'ordres de grandeur + illustrations locales `![Texte alternatif descriptif](assets/<filename>)`)
     5. `## Pièges fréquents au contrôle`
   - Si les `key_concepts` couvrent plusieurs `reperes_level` distincts, isolez les extensions des années supérieures sous `### Approfondissement 4ème` / `### Approfondissement 3ème`.
   - Respectez strictement `scope_exclusions` et utilisez `\(...\)` / `\[...\]` avec `\text{...}` (jamais `\ce{...}` ni HTML brut) ; encadrez impérativement toute formule bloc `\[...\]` par une **ligne vide avant et après** (avec l'indentation correspondante si elle est dans une liste), et réservez `\[...\]` à `summary.md` (`flashcards.yaml` et `quiz.yaml` utilisent uniquement `\(...\)`).
2. **`flashcards.yaml`** (**`3` à `5` cartes mémoire par `key_concept`** en `schema_version: 2`, plancher bloquant `3`, tolérance `6` en avertissement, `>= 7` bloquant) :
   - **N'écrivez aucun champ `id` à la main** (ils seront attribués par `assign-ids`).
   - Respectez le principe d'**atomicité** (une seule notion ou question précise par carte, aucun énoncé en doublon) et diversifiez les **4 angles pédagogiques** : *Définition*, *Repère chronologique ou spatial*, *Formule ou mécanisme*, *Piège fréquent au contrôle*.
   - Ciblez une répartition d'environ **~70 % `priority: "essentiel"`** (socle exigible du contrôle) et **~30 % `priority: "approfondissement"`** (maîtrise complète sans jamais déborder du programme).
   - Variez cartes `type: "basic"` (définitions actives, relations cause-conséquence, lecture de schémas légendés via `role: "target"` / `"mask"` ou de cartes muettes via `role: "pointer"` sous `asset_role: "front_occluded"`) et cartes `type: "cloze"` (`back: ""`, balises `{{c1::réponse}}` contiguës `1..K`, **jamais** couplées à `front_occluded`). Sur une carte `cloze`, **omettez `::indice` par défaut** en plaçant le contexte dans la phrase autour du trou ; n'utilisez `{{cN::réponse::indice}}` que pour préciser le format attendu (`sigle`, `nombre`, `pourcentage`, `date`, `unité`, `formule`, ou choix `X ou Y ?`), et **n'écrivez jamais un synonyme ou une périphrase** dans `::indice` (`❌ {{c1::pauvreté::précarité}}`).
   - Dans `flashcards.yaml` et `quiz.yaml`, utilisez **uniquement `\(...\)`** (`\[...\]` interdit), ne laissez aucune commande LaTeX (`\text`, `\frac`, `\rightarrow`) hors délimiteurs, n'écrivez jamais `^` ou `_` juste après un espacement LaTeX (`\(37\,\text{°C}\)`, jamais `\(37\,^\circ\text{C}\)`), groupez tout double exposant/indice (`x^{2^3}`), appariez `\left`/`\right`, doublez systématiquement les antislashs dans les chaînes entre guillemets doubles (`"\\(\\text{CO}_2\\)"`) pour éviter toute altération en caractère de contrôle (`\t`, `\f`, `\b`), et gardez des réponses concises (`<= 250` caractères recommandés, plafond `500`).
3. **`quiz.yaml`** (**`3` à `5` QCM à 4 choix distincts par `key_concept`** en `schema_version: 2`, plancher bloquant `3`, tolérance `6` en avertissement, `>= 7` bloquant) :
   - **N'écrivez aucun champ `id` à la main**.
   - Couvrez chaque `concept_id` de `meta.yaml` par `3` à `5` questions complémentaires et panachez les niveaux `difficulty` (`facile`, `moyen`, `difficile`).
   - Rédigez 3 distracteurs plausibles inspirés des confusions fréquentes d'élèves en contrôle (sans proposition caricaturale ni indice de longueur ou de grammaire trahissant la bonne réponse), et fournissez une `explanation` claire pour chaque question.

### 1.5 Attribution des ID, aperçus d'occultation HITL et verrouillage de Phase 1
1. Numérotez automatiquement les cartes et QCM :
   ```bash
   uv run osarai assign-ids --theme content/<cycle>/<matiere>/<theme_slug> --json
   ```
2. Si le thème comporte des éléments `front_occluded`, générez et inspectez les aperçus pleine taille (`--full.png`), mobile Retina (`--mobile-800w.png`) et loupe (`--zoom.png`) :
   ```bash
   uv run osarai preview-occlusions --theme content/<cycle>/<matiere>/<theme_slug> --json
   ```
   - Sur une illustration légendée (`has_labels: true`), vérifiez que chaque boîte `target` / `mask` couvre intégralement le texte sans masquer le dessin et que les textes/chiffres restent parfaitement lisibles sur l'aperçu mobile Retina `--mobile-800w.png` (`800 px`) ; si la typographie source demeure trop fine même à `800 px`, privilégiez une carte muette (`has_labels: false` + `role: "pointer"`) ou un schéma à police plus grande. Sur une carte/illustration muette (`has_labels: false`), inspectez systématiquement la loupe `<item_id>--zoom.png` pour vérifier que la pointe `(x, y)` de chaque flèche `pointer` tombe **au milieu géométrique** du pays ou de la zone cible (et non sur son bord), depuis une zone neutre `(from_x, from_y)` sans masquer aucun repère voisin, et que le badge reste net sur `--mobile-800w.png`. Ajustez les coordonnées et relancez `--item-id <id>` si nécessaire.
3. **Auto-contrôle et Test Contradictoire du Contrôle en Aveugle (*Zero-YAML Blind Exam Simulation*)** :
   - Lancez un sous-agent `research` isolé conformément à `.agents/skills/audit-curriculum/SKILL.md` Étape 3 :
     - **Temps 1 (en aveugle total, avant de lire `curriculum/` ou `content/`)** : le sous-agent rédige un vrai devoir surveillé de 10 questions / exercices-types sur le sujet pour la classe cible ;
     - **Temps 2 (confrontation)** : le sous-agent lit ensuite le thème rédigé (`summary.md`, `flashcards.yaml`, `quiz.yaml`) ainsi que `curriculum/` et lève un **`EXAM_COVERAGE_GAP` bloquant** pour toute notion, expérience ou méthode d'exercice absente ou insuffisamment traitée. Corrigez tout `EXAM_COVERAGE_GAP` avant de passer au point HITL.
4. **Point de contrôle HITL de fin de Phase 1** :
   - Présentez les aperçus d'illustrations et le résumé des notions couvertes à l'humain.
   - Après validation visuelle, passez `hitl_verified: true` sur chaque entrée de `assets.yaml`.
5. Exécutez l'audit de conformité et la validation hors-ligne de Phase 1 jusqu'à obtenir `needs_update: false` et `0` erreur :
   ```bash
   uv run osarai audit-themes --theme content/<cycle>/<matiere>/<theme_slug> --json
   uv run osarai validate --theme content/<cycle>/<matiere>/<theme_slug> --allow-empty-resources --json
   ```

---

## Phase 2 — Sélection des ressources externes (`resources.yaml`) sans retouche du cours

> **Règle d'immuabilité de Phase 2** : une fois la Phase 1 validée, **ne modifiez plus `summary.md`, `flashcards.yaml` ni `quiz.yaml`**.

1. Sélectionnez `3` à `6` liens externes complémentaires adaptés aux collégiens parmi les domaines autorisés dans `sources.yaml` (*Vikidia FR*, *Lumni*, *Lelivrescolaire.fr*, *CoopMaths*, *Sésamath*, ou vidéos des chaînes YouTube figurant dans `allowed_youtube_channel_urls` au format canonique `https://www.youtube.com/watch?v=<11-car>`).
2. Sondez les URL candidates via `probe-links` (qui ne lit que les en-têtes/`<title>` ou `oEmbed` sans exposer le corps des articles) :
   ```bash
   uv run osarai probe-links --url "https://..." --url "https://..." --json
   ```
   - Ne retenez que les liens vérifiés (`ok: true` et `status: 200`, ou confirmés par le mainteneur humain en cas de filtrage anti-robots `403`/`429` hors YouTube). Sur YouTube, reportez le `channel_url` exact retourné par `oEmbed`.
3. Renseignez uniquement `content/<cycle>/<matiere>/<theme_slug>/resources.yaml` (`3` à `6` ressources, avec `last_verified_at` à la date du jour `YYYY-MM-DD`).
4. Exécutez la validation complète finale et la compilation statique du portail :
   ```bash
   uv run osarai validate --theme content/<cycle>/<matiere>/<theme_slug> --json
   uv run osarai build-site --output dist --base-url ""
   ```
