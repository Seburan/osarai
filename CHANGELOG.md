# Journal des Versions (Changelog) — Osarai

Toutes les évolutions notables de la plateforme **Osarai** (application web, outillage CLI Python et contenus pédagogiques du collège) sont documentées dans ce fichier.

Le format s'inspire de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le projet suit la [Gestion sémantique de version (SemVer)](https://semver.org/lang/fr/) :
- **Majeure (`X.0.0`)** : évolution d'architecture majeure ou rupture de schéma local (`osarai-backup`, répétition espacée, export Anki).
- **Mineure (`0.Y.0`)** : ajout d'une fonctionnalité utilisateur, d'une nouvelle matière (`curriculum/`) ou d'un nouveau thème complet (`content/`).
- **Corrective (`0.Y.Z`)** : amélioration ergonomique, accessibilité, outillage ou correction sur un thème existant mise en ligne.

---

## [0.4.1] - 2026-12-06

### Corrigé (Validation CLI & Contenus pédagogiques)
- **Rendu KaTeX des températures (`°C`) & Garde-fou `schemas.py`** : suite à un signalement élève (`osarai-feedback-v1`) sur `c4-svt-regimes-et-equilibre-alimentaire-q0012`, remplacement de toutes les séquences `\,^\circ\text{C}` (rejetées par KaTeX avec `Got group of unknown type: 'internal'` faute d'atome de base entre l'espace fine `\,` et l'exposant `^`) par `\,\text{°C}` sur `regimes-et-equilibre-alimentaire` (`c0012`, `q0012`) ainsi que sur `la-digestion` (`summary.md`, `c0006`, `q0003`, `q0004`), et ajout d'un contrôle bloquant hors-ligne dans `validate_latex_fragment` interdisant tout exposant ou indice placé immédiatement après un espacement LaTeX.
- **SVT 5ème (`regimes-et-equilibre-alimentaire`) — Suppression de l'ambiguïté chromatique sur `q0019` (`abaque-imc`)** : remplacement sur place de la lecture de la case *Corpulence Normale* (dont le vert clair `RGB 212,255,215` était visuellement trop proche de celui de *Maigreur* `RGB 231,255,236`) par une lecture croisée sur la 1re zone **blanche** univoque (*Dénutrition*, \(1,90\,\text{m}\) et \(55\,\text{kg}\)), en conservant l'identifiant permanent `q0019` et en renouvelant automatiquement son `content_hash` pour lever la quarantaine locale sur l'appareil de l'élève.

---

## [0.4.0] - 2026-12-05

### Contenus pédagogiques (`CC BY-SA 4.0`)
- **SVT Cycle 4 (5ème) — Nouveau thème dédié `regimes-et-equilibre-alimentaire` (*Régimes et équilibre alimentaire*)** : ajout d'une unité thématique autonome dans `curriculum/cycle-4/svt.yaml` (sans dérive des thèmes existants) et livraison complète en `schema_version: 2` d'une fiche de synthèse en 4 sections (constituants et rôles bâtisseur/énergétique/fonctionnel, besoins en \(\text{kJ}\)/\(\text{kcal}\) et rythme des repas, régimes du monde, végétarisme/végétalisme et régimes animaux, carences comme le scorbut ou l'anémie, surpoids/obésité et lecture d'étiquettes pour \(100\,\text{g}\) / Nutri-Score), de **`24` cartes mémoire** (`c0001`–`c0024`), **`24` questions QCM** (`q0001`–`q0024`), **`3` illustrations Wikimedia Commons** francophones vérifiées HITL (`grain-de-ble`, `abaque-imc`, `nutri-score`) et `6` ressources externes sondées.
- **SVT Cycle 4 (5ème) — Nouveau thème complet `nutrition-et-organisation-des-etres-vivants` (*La nutrition des animaux et des plantes chlorophylliennes*)** : livraison en `schema_version: 2` d'une fiche de synthèse complète en 4 sections (autotrophie vs hétérotrophie, poils absorbants et stomates, photosynthèse et stockage d'amidon, circulation des sèves brute et élaborée face aux systèmes circulatoires animaux, mycorhizes et nodosités), accompagnée de **`24` cartes mémoire** (`c0001`–`c0024`, `4` par notion clé, `70,8 %` essentielles), **`24` questions QCM** (`q0001`–`q0024`, `4` par notion clé), **`3` illustrations Wikimedia Commons** légères (`27` à `125 Ko`, masquées ou pointées et vérifiées HITL sur mobile Retina `800 px`) et `5` ressources externes sondées.
- **Physique-Chimie Cycle 3 (6ème) — Initialisation du programme officiel `curriculum/cycle-3/physique-chimie.yaml` (`BO n° 25 du 22 juin 2023`)** : enregistrement vérifié par empreinte `SHA-256` dans `curriculum/sources/bo_manifest.yaml` de l'annexe ministérielle *Sciences et technologie du cycle 3* (`Etalab-2.0`) et découpage de la colonne *Sixième* (incluant les liens officiels *Objets techniques*) en **`7` thèmes autonomes mono-niveau (`6eme`)** couvrant *États, changements d'état et propriétés des matériaux*, *Masse et volume*, *Mélanges, air, transformations chimiques et sécurité*, *Mouvements et vitesse*, *Lumière, ombres et mouvements de la Terre*, *Formes, ressources et conversions d'énergie* ainsi que *Circuits électriques à une boucle, capteurs et signaux*, chacun doté d'exclusions hors-programme explicites (`scope_exclusions`) vis-à-vis du Cycle 4 et du Lycée.
- **Physique-Chimie Cycle 4 (5ème, 4ème, 3ème) — Initialisation du programme officiel `curriculum/cycle-4/physique-chimie.yaml` (`BO n° 31 du 30 juillet 2020` & repères Éduscol)** : enregistrement vérifié par empreintes `SHA-256` dans `curriculum/sources/bo_manifest.yaml` du programme consolidé du Cycle 4 et du guide ministériel *Aide à la construction d'une progression en physique-chimie au cycle 4* (`Etalab-2.0`), et découpage complet des 4 macro-thèmes officiels (*Organisation et transformations de la matière*, *Mouvements et interactions*, *L'énergie, ses transferts et ses conversions*, *Des signaux pour observer et communiquer*, incluant tous les renforcements climat et énergie de juillet 2020) en **`15` thèmes mono-niveau** équilibrés à raison de `5` séquences par année (`5eme`, `4eme`, `3eme`) avec exclusions explicites (`scope_exclusions`) entre niveaux du collège et vis-à-vis du Lycée.

---

## [0.3.1] - 2026-12-05

### Ajouté (Outillage CLI & Compétences IA)
- **Nouvelle sous-commande CLI `uv run osarai audit-coverage` (`--cycle`, `--subject`, `--grade`, `--missing-only`, `--json`)** : inventorie instantanément sur l'ensemble de la matrice officielle du Collège (`7` disciplines au `cycle-3`, `8` disciplines au `cycle-4`) les programmes `curriculum/<cycle>/<matiere>.yaml` initialisés ou manquants ainsi que les thèmes publiés (`✅`), incomplets (`🚧`) ou restant à rédiger (`❌`), en affichant directement les chemins complets `content/<cycle>/<matiere>/<theme_slug>` prêts à copier-coller dans la compétence `/author-theme`.

---

## [0.3.0] - 2026-12-04

### Ajouté & Modifié (Outillage CLI, Schémas & Compétences IA)
- **Schéma de thème `schema_version: 2` — Calibrage proportionnel par `key_concept` (`3..5` cartes et `3..5` QCM)** : remplacement des anciennes bornes absolues de fichier (`20..50` cartes, `10..20` QCM) par un calibrage proportionnel exigeant **`3` à `5` cartes mémoire et `3` à `5` questions QCM par `concept_id`** (`< 3` bloquant, tolérance à `6` en avertissement `CONCEPT_DENSITY_WARNING`, `>= 7` bloquant invitant à scinder la notion), adapté aussi bien aux leçons synthétiques de 5ème qu'aux futurs chapitres denses de fin de Cycle 4 ou de Lycée.
- **Coexistence non cassante `v1` / `v2` & Détection de dérive du programme officiel (`curriculum_sha256`)** : les thèmes déjà publiés en `schema_version: 1` restent `100 %` valides en intégration continue (`THEME_SCHEMA_OUTDATED` émis en simple avertissement), tout nouveau thème doit adopter `schema_version: 2` (`NEW_THEME_MUST_USE_LATEST_SCHEMA`), et l'empreinte canonique `curriculum_sha256` dans `meta.yaml` signale automatiquement toute évolution ultérieure des attendus ou exclusions dans `curriculum/` (`CURRICULUM_DRIFT_WARNING`).
- **Nouvelle sous-commande CLI `uv run osarai audit-themes` (`--theme`, `--outdated-only`, `--json`)** : dresse instantanément l'inventaire de conformité de tous les thèmes publiés (`schema_version`, nombre de concepts, minimum/maximum de cartes et QCM par concept, statut `synced` / `drift` / `missing_hash` face au Bulletin Officiel et motifs précis de mise à niveau).
- **Nouvelle compétence portable HITL `update-theme` (`.agents/skills/update-theme/SKILL.md`)** : procédure guidée sans contexte préalable permettant de migrer un thème existant vers `schema_version: 2` ou de l'aligner sur une mise à jour de `curriculum/` sans jamais altérer ni réattribuer les identifiants permanents (`cNNNN` / `qNNNN`) déjà utilisés par les élèves, et mise à jour d'`author-theme` vers `schema_version: 2`.

### Contenus pédagogiques (`CC BY-SA 4.0`)
- **Histoire-Géographie Cycle 4 (5ème) — Migration en `schema_version: 2` de `repartition-de-la-richesse-et-de-la-pauvrete-dans-le-monde` et `la-croissance-demographique-et-ses-effets`** : enrichissement des deux questionnaires QCM de `12` à **`18` questions chacun** (`q0013`–`q0018`, soit exactement `3` QCM équilibrés `facile` / `moyen` / `difficile` et `4` cartes mémoire sur chacun des `6` concepts clés de chaque chapitre), sans aucune altération des identifiants permanents existants (`c0001`–`c0024`, `q0001`–`q0012`) et avec verrouillage de `curriculum_sha256` face au Bulletin Officiel.
- **SVT Cycle 4 (5ème) — Migration en `schema_version: 2` de `la-digestion` et `la-respiration`** : enrichissement des deux questionnaires QCM de `12` à **`18` questions chacun** (`q0013`–`q0018`, soit `3` QCM panachés `facile` / `moyen` / `difficile` et `4` cartes mémoire sur chacun des `6` concepts clés de chaque thème), préservation intégrale des identifiants existants et verrouillage de `curriculum_sha256` sur l'ensemble des `4` thèmes publiés du dépôt.

---

## [0.2.2] - 2026-12-03

### Modifié & Corrigé (Portail Web & Outillage)
- **Cartes mémoire — Rendu visuel explicite des textes à trous (`Cloze`)** : remplacement de l'ancien affichage ambigu `[indice]` (qui faisait disparaître les points de suspension et donnait l'impression qu'un synonyme remplaçait le mot à deviner) par un encadré à bordure pointillée et soulignement plein affichant **`[…]`** sans indice et **`… (sigle)`** / **`… (pourcentage)`** lorsqu'une méta-catégorie de format est précisée (compatible mode clair, mode sombre et *Forced Colors*).
- **Validation CLI — Garde-fou automatique `CLOZE_HINT_WARNING`** : `uv run osarai validate` détecte désormais automatiquement tout indice `{{cN::réponse::indice}}` qui ne relève pas d'une méta-catégorie de format attendue (`sigle`, `nombre`, `pourcentage`, `date`, `unité`, `formule`, `continent`, `pays`, ou choix binaire court `X ou Y ?`), empêchant l'introduction de synonymes ou de périphrases par un contributeur ou un agent IA.
- **Suivi des versions & GitHub Releases automatisées** : ajout de `CHANGELOG.md`, d'un lien direct `Notes de version` dans le pied de page `#app-version`, du contrôle de cohérence version/`CHANGELOG.md` dans `osarai validate`, et de la publication automatique des *GitHub Releases* (`vX.Y.Z`) après chaque déploiement réussi sur GitHub Pages.

### Contenus pédagogiques (`CC BY-SA 4.0`)
- **Harmonisation sur place des cartes `Cloze` des 4 thèmes de 5ème** (*Répartition de la richesse et de la pauvreté dans le monde*, *La croissance démographique et ses effets*, *La digestion*, *La respiration*) : suppression de tous les indices synonymes ou substituts au profit d'un contexte explicite rédigé directement dans la phrase autour du trou, avec conservation à `100 %` des identifiants permanents (`cNNNN`).

---

## [0.2.1] - 2026-12-02

### Contenus pédagogiques (`CC BY-SA 4.0`)
- **Géographie 5ème — Nouveau thème complet `repartition-de-la-richesse-et-de-la-pauvrete-dans-le-monde`** : fiche de synthèse structurée en 4 sections, `24` cartes mémoire (`c0001`–`c0024`), `12` questions QCM (`q0001`–`q0012`), `3` illustrations Wikimedia Commons vérifiées (`idh-monde`, `pib-habitant-monde`, `contraste-urbain-mumbai`) et sélection de ressources externes vérifiées.

### Ajouté & Corrigé (Portail Web & Outillage)
- **Portail Web — Vrai zoom panoramique mobile dans `#image-zoom-dialog`** : sous `840 px` de largeur (smartphones et tablettes en portrait), le bouton *« Agrandir le schéma »* agrandit désormais réellement les planisphères et schémas à **`800 CSS px`** dans une zone `.zoom-body` défilable au doigt et au clavier (`tabindex="0"`, `role="region"`), centrée automatiquement à l'ouverture sur la cible `?` sans aucun débordement horizontal de la page arrière (WCAG 1.4.10 intact, scores Lighthouse `100`).
- **Outil CLI `preview-occlusions` — Aperçus mobiles Retina `800 px`** : passage de `--mobile-320w.png` (`1x` non-Retina obsolète qui écrasait les légendes et le badge `?`) à **`<item_id>--mobile-800w.png`** (`2x` Retina mobile), avec redimensionnement LANCZOS de l'image source *avant* le tracé vectoriel des boîtes `target` / `mask` et des flèches `pointer`.
- **Suite de tests `pytest` — Tolérance du palier d'avertissement `150–300 Ko`** : les illustrations comprises entre la cible de `150 Ko` et le plafond de `300 Ko` (`ASSET_SIZE_WARNING`, ex. photographies riches en détails) passent désormais `pytest` et `osarai validate` au code `0`, tandis que le dépassement de `300 Ko` (`ASSET_TOO_LARGE`) et les avertissements de défauts pédagogiques demeurent bloquants.

---

## [0.2.0] - 2026-12-01

### Ajouté & Modifié (Retours Terrain d'Utilisation 5ème)
- **QCM — Bouton « Passer (pas encore vu) » et raccourci `S`** : permet à l'élève d'écarter immédiatement une notion non encore étudiée en classe sans dévoiler la réponse, sans pénaliser le score et sans l'ajouter dans `missed_ids` (*À revoir*), avec décompte dédié en fin de série et bouton optionnel *« Voir les questions passées (Z) »*.
- **Cartes mémoire — Ergonomie des boutons en 3 zones distinctes** : séparation nette entre la barre d'évaluation `.card-eval-bar` (`À revoir` à gauche | `Je connais` à droite, hauteur tactile `48 px`), la barre de navigation `.card-nav-bar` (`← Précédente` | `Suivante →`) et la ligne discrète `.study-flag-row` en retrait (`⚑ Signaler une erreur`) pour éliminer les erreurs de clic sur mobile.
- **Navigation d'étude — Recadrage automatique en haut de la question (`scrollStudyTop`)** : retour automatique du viewport en haut de l'énoncé lors du passage à la carte ou question suivante après un long texte ou un schéma (respectant `prefers-reduced-motion`).
- **Illustrations sans texte (`has_labels: false`) — Flèches vectorielles centrées `role: "pointer"`** : remplacement des masques rectangulaires opaques (qui cachaient le contour des pays sur les cartes muettes) par des flèches vectorielles pointant au **milieu géométrique** du pays ou de la zone à identifier, dotées d'un halo blanc `100 %` uniforme à angles arrondis, d'une loupe de contrôle `<item_id>--zoom.png` (`400 × 400 px`) et du garde-fou `UNLABELED_ASSET_MASK_WARNING`.
- **Outils d'étude & Traçabilité** : ajout des filtres de difficulté QCM (*Facile*, *Moyen*, *Difficile*), du bouton *Mélanger* (cartes et QCM), de la reprise directe *« Revoir mes erreurs »*, du support de la discipline **EMC** dans les schémas, et de l'affichage du numéro de version `#app-version` (`Osarai vX.Y.Z · build <sha>`) en pied de page.

---

## [0.1.0] - 2026-11-24

### Ajouté (MVP Initial — Jalons 1 à 4)
- **Socle Content-as-Code & Gouvernance de Double Licence** : architecture `100 %` statique gérée sous Git et Python (`>= 3.12` via `uv`), séparant le code applicatif sous licence **`Apache-2.0`** et les contenus pédagogiques sous licence libre **`CC BY-SA 4.0`**, avec pare-feu strict de provenance documentaire (`sources.yaml`), identifiants monotones immuables (`assign-ids`, `retired_ids`) et validation déterministe hors-ligne (`osarai validate`).
- **Outillage CLI filtré (`osarai`)** : synchronisation des programmes officiels Éduscol (`sync-bo`), extraction encyclopédique compatible `CC BY-SA` avec crédits *TASL* (`fetch-grounding`), import et conversion WebP `1280 px` depuis Wikimedia Commons avec grille graduée `0..100 %` (`fetch-commons`), génération d'aperçus d'occultation (`preview-occlusions`) et vérification des liens externes / `oEmbed` YouTube (`probe-links`, `check-urls`).
- **Portail Web statique accessible & sobre** : compilateur `Jinja2` (`build-site`) embarquant localement `KaTeX v0.16.21` (`0` requête réseau externe, `Content-Security-Policy` stricte, `0` cookie/traceur), recherche instantanée tolérante aux accents et ligatures, filtrage par niveau (`6ème`–`3ème`), thème clair/sombre, quarantaine locale des signalements (`osarai-feedback-v1`), sauvegarde/import JSON (`osarai-backup-v1`) et scores Lighthouse à `100` (*Accessibility*, *Best Practices*, *SEO*, *Agentic Browsing*).
- **Programmes Cycle 4 & 3 thèmes pilotes de 5ème validés HITL** : référentiels officiels *SVT* et *Histoire-Géographie* du Cycle 4, et publication des trois premiers thèmes complets (*La respiration*, *La digestion*, *La croissance démographique et ses effets*).
