# Contenus « Content-as-Code » et Schémas de Données (`YAML 1.2`)

Ce document spécifie l'organisation des répertoires `curriculum/` et `content/`, les modèles Pydantic de [`src/osarai/schemas.py`](../../src/osarai/schemas.py) et les invariants contrôlés hors-ligne par [`src/osarai/validator.py`](../../src/osarai/validator.py).

---

## 1. Arborescence des Programmes et des Thèmes

```text
curriculum/
├── sources/
│   └── bo_manifest.yaml                        # URL officielles Éduscol/MEN + SHA-256 vérifiés (Etalab-2.0)
├── cycle-3/                                    # Niveau 6ème (7 matières attendues)
│   └── physique-chimie.yaml
└── cycle-4/                                    # Niveaux 5ème, 4ème, 3ème (8/8 matières initialisées)
    ├── anglais.yaml
    ├── emc.yaml
    ├── francais.yaml
    ├── histoire-geographie.yaml
    ├── mathematiques.yaml
    ├── physique-chimie.yaml
    ├── svt.yaml
    └── technologie.yaml

content/
└── cycle-4/
    └── <subject>/
        └── <theme_slug>/                       # Unité thématique autonome (jamais de dossier Chapitre_1)
            ├── meta.yaml                       # Métadonnées, key_concepts (v2), compteurs d'IDs, retired_ids, TASL
            ├── summary.md                      # Fiche de synthèse Markdown + KaTeX + Méthodes résolues
            ├── assets.yaml                     # Inventaire des illustrations (licences libres + dimensions)
            ├── assets/
            │   └── <cycle_code>-<subj>-<slug>--<asset_id>.<webp|png>
            ├── flashcards.yaml                 # Cartes mémoire (`basic` et `cloze`)
            ├── quiz.yaml                       # Questions QCM à 4 choix
            └── resources.yaml                  # Liens sortants vérifiés (Lumni, Vikidia, YouTube autorisé...)
```

### Matrice disciplinaire canonique (`EXPECTED_SUBJECTS_BY_CYCLE`)
- **Cycle 3 (`c3`, `6eme`)** : `svt`, `histoire-geographie`, `emc`, `mathematiques`, `physique-chimie`, `francais`, `anglais` (`7` matières).
- **Cycle 4 (`c4`, `5eme`, `4eme`, `3eme`)** : mêmes `7` matières + `technologie` (`8` matières).
- **Codes courts (`SUBJECT_CODE_MAP`)** : `svt`, `hg`, `emc`, `maths`, `pc`, `fr`, `en`, `techno`.

---

## 2. Schéma des Programmes Officiels (`curriculum/<cycle>/<subject>.yaml`)

Modèle `CurriculumFile` (`schema_version: 1`) :
- En-tête : `cycle`, `subject`, `subject_code`, `subject_label`, `bo_sources[]` (`title`, `producer`, `publication_date`, `url`, `license_spdx: "Etalab-2.0"`, `license_url`, `sha256`).
- Liste `themes[]` (`CurriculumTheme`) :
  - `theme_slug` : slug URL unique en minuscules sans accent.
  - `title` : intitulé élève clair.
  - `macro_theme_bo` : grand thème officiel du BO.
  - `reperes_levels` : liste non vide triée de niveaux (`["5eme"]`, `["5eme", "4eme"]`, etc.).
  - `attendus_bo` : liste ordonnée des attendus officiels et opératoires évalués en contrôle (`1..N`).
  - `scope_exclusions` : bornes hors-programme (Lycée, Cycle précédent, exclusions explicites du BO ou renvoi nominatif à un `theme_slug` frère).
  - `related_themes` *(optionnel, par défaut `[]`)* : slugs de chapitres frères dans la même matière. Validé contre l'auto-référence et les slugs inconnus, et **exclu volontairement** de `compute_curriculum_theme_sha256()` afin de pouvoir enrichir le maillage sans provoquer de fausse dérive sur les thèmes publiés.

---

## 3. Schéma des Thèmes Publiés (`schema_version: 2`)

Tout nouveau thème ou thème migré utilise **`schema_version: 2`** dans `meta.yaml` (`NEW_THEME_MUST_USE_LATEST_SCHEMA` bloquant face à Git, `SCHEMA_VERSION_DOWNGRADED` bloquant toute rétrogradation `2 → 1`).

### A. `meta.yaml` (`ThemeMeta`)
- Identité & alignement BO : `cycle`, `subject`, `subject_code`, `theme_slug`, `title`, `reperes_levels`, `curriculum_sha256` (empreinte canonique SHA-256 de l'entrée correspondante dans `curriculum/`), `scope_exclusions`.
- **`key_concepts` (`3..15` entrées)** : chaque concept déclare `concept_id`, `label`, `reperes_level` et **`attendus_indices: list[int]`** (`1..len(attendus_bo)`). L'union des `attendus_indices` doit couvrir **`100 %`** des `attendus_bo` du programme officiel (`UNCOVERED_ATTENDU_BO` bloquant), complétée par un contrôle de cohérence lexicale (`ATTENDU_LEXICAL_GAP_WARNING`).
- **Compteurs monotones & retrait** : `last_card_seq`, `last_quiz_seq`, `retired_ids`.
- **Traçabilité éditoriale (`sources_used`)** : crédits *TASL* complets (Éduscol `Etalab-2.0`, Vikidia `CC-BY-SA-3.0`, Wikipédia `CC-BY-SA-4.0`) + `last_reviewed`.

### B. Quotas Proportionnels par Notion Clé (`schema_version: 2`)
Pour chaque `concept_id` déclaré dans `meta.yaml` :
- **Plancher bloquant** : `< 3` cartes mémoire (`CONCEPT_TOO_FEW_CARDS`) ou `< 3` QCM (`CONCEPT_TOO_FEW_QUIZ`).
- **Plage cible** : **`3` à `5` cartes mémoire** et **`3` à `5` QCM** par concept clé.
- **Tolérance en avertissement** : `6` cartes ou `6` QCM (`CONCEPT_DENSITY_WARNING`).
- **Plafond bloquant** : `>= 7` cartes (`CONCEPT_TOO_MANY_CARDS`) ou `>= 7` QCM (`CONCEPT_TOO_MANY_QUIZ`).

### C. `summary.md` — Structure Obligatoire
Sections attendues (vérifiées par `validator.py` et `id_manager.py`) :
1. `## L'essentiel à retenir`
2. `## Définitions clés`
3. **`## Méthodes et exercices-types résolus`** : `1` à `3` exercices-types de contrôle résolus pas à pas (bloquant sur tout nouveau thème via `NEW_THEME_MISSING_METHODS_SECTION`, avertissement `SUMMARY_MISSING_METHODS_WARNING` sur les thèmes v2 existants qui en seraient dépourvus).
4. `## Schémas et repères`
5. `## Pièges fréquents au contrôle`
6. *(Si `key_concepts` couvre plusieurs niveaux)* `## Pour aller plus loin (Approfondissement)` (`SUMMARY_MISSING_APPROFONDISSEMENT`).

---

## 4. Immuabilité des Identifiants (Contrat Phase 1 ↔ Phase 2 SRS & Anki)

1. **Format canonique** :
   - Carte mémoire : `<c3|c4>-<subject_code>-<theme_slug>-c<NNNN>` (ex. `c4-svt-la-respiration-c0001`).
   - Question QCM : `<c3|c4>-<subject_code>-<theme_slug>-q<NNNN>`.
   - Sous-item Cloze compilé dans le portail : `<card_id>::c<k>` (`k = 1..K`).
2. **Attribution automatisée** : les auteurs omettent `id` lors de l'ajout, puis exécutent `uv run osarai assign-ids --theme <chemin>`.
3. **Invariants vérifiés face à Git (`--against-ref origin/main`)** :
   - Aucun dossier de thème publié ne peut être supprimé.
   - Aucun `id` existant ne peut être renommé, réattribué ni supprimé silencieusement.
   - Le `type` (`basic` ↔ `cloze`) d'une carte existante ne peut jamais changer.
   - Pour retirer un élément : le supprimer de `flashcards.yaml` / `quiz.yaml` et inscrire son `id` dans `meta.yaml -> retired_ids` **sans jamais décrémenter** `last_card_seq` ni `last_quiz_seq`.

---

## 5. Contrat LaTeX / KaTeX, Cartes Cloze et Illustrations

### A. Parité stricte LaTeX / KaTeX (hors-ligne)
- Délimiteurs uniques : `\(...\)` en ligne (partout) et `\[...\]` en bloc (réservé à `summary.md`, **obligatoirement entouré d'une ligne vide avant et après**).
- Bloqués par `validator.py` : macro `\ce{...}`, commandes LaTeX oubliées hors délimiteurs, HTML brut hors spans de code, exposant/indice directement après un espacement LaTeX sans atome de base (écrire `\(37\,\text{°C}\)`, jamais `\(37\,^\circ\text{C}\)`), exposant/indice tronqué ou doublé sans accolades (`x^{2^3}`), `\left`/`\right` ou `\begin`/`\end` non appariés, et délimiteurs altérés par le parseur Markdown (`*_MATH_NOT_RENDERED`).
- En YAML entre guillemets doubles (`"..."`), doubler les antislashs (`"\\(\\text{CO}_2\\)"`) ou utiliser des guillemets simples (`'...'`).

### B. Cartes à trous `type: "cloze"`
- `back: ""` obligatoire ; `asset_role: "front_occluded"` interdit (compatibilité Anki).
- Indices `{{c1::...}}..{{cK::...}}` contigus de `1` à `K`.
- **Zéro synonyme dans `::indice`** (`CLOZE_HINT_WARNING`) : utiliser `{{cN::réponse}}` sans indice (`[…]`, contexte explicite dans la phrase), et réserver `::indice` exclusivement aux méta-catégories de format (`sigle`, `nombre`, `pourcentage`, `date`, `unité`, `formule`, `continent`, `pays`, ou choix binaire `X ou Y ?`).
- Ne jamais couper un délimiteur `\(...\)` par une balise Cloze ; insérer un espace avant `}}` si la réponse se termine par `}`.

### C. Illustrations, Masques et Flèches (`assets.yaml`)
- Nommage plat imposé : `<code-cycle>-<subject_code>-<theme_slug>--<asset_id>.<webp|png>`.
- Poids cible `<= 150 Ko` (`ASSET_SIZE_WARNING` entre `150` et `300 Ko`), plafond bloquant `> 300 Ko` (`ASSET_TOO_LARGE`).
- Deux modes géométriques selon `has_labels` :
  - **`has_labels: true`** (schéma légendé) : rectangles 100 % opaques `role: "target"` / `"mask"` (`{x, y, w, h}` en pourcentage `0..100`).
  - **`has_labels: false`** (carte ou schéma muet) : flèches vectorielles SVG `role: "pointer"` (`{x, y, from_x, from_y}` sans `w`/`h`) visant le milieu géométrique de la zone.
- Passage à `hitl_verified: true` uniquement après inspection visuelle humaine des 3 aperçus (`--full.png`, `--mobile-800w.png`, `--zoom.png`) générés hors Git dans `.osarai_tmp/previews/`.
