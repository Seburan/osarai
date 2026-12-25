# ADR 0001 — Architecture *Content-as-Code*, Double Licence et Pare-feu de Sources

- **Statut** : Acceptée
- **Date** : 2026-11-15 (formalisée en ADR le 2026-12-25)

## Contexte
Osarai vise à produire un bien commun éducatif francophone durable pour le collège, réutilisable librement par les élèves, parents et enseignants, tout en gardant un code source facilement réutilisable et contribuable. De nombreuses ressources scolaires en ligne sont propriétaires (*Lumni*, manuels commerciaux) ou sous licence non commerciale (`CC BY-NC-SA`, ex. *Lelivrescolaire.fr*), juridiquement incompatible avec la diffusion libre sous `CC BY-SA 4.0`.

## Décision
1. Stocker l'intégralité des programmes (`curriculum/`), cours, cartes mémoire, QCM et métadonnées médias (`content/`) en fichiers texte clair **YAML 1.2** et **Markdown** versionnés sous Git (*Content-as-Code*).
2. Appliquer une **double licence stricte** :
   - Code source, tests, gabarits, compétences et CI sous **`Apache-2.0`** ([`LICENSE`](../../LICENSE)), hors KaTeX sous `MIT`.
   - Contenus pédagogiques (`curriculum/`, `content/`, `docs/guide/`) sous **`CC BY-SA 4.0`** ([`LICENSE-CONTENT`](../../LICENSE-CONTENT)), par dérogation expresse à la section 5 d'`Apache-2.0` confirmée dans [`CONTRIBUTING.md`](../../CONTRIBUTING.md) et le gabarit de PR.
3. Imposer un **pare-feu déclaratif (`sources.yaml`)** exécuté par la CLI Python : seuls les domaines `allow_grounding: true` (*Éduscol* `Etalab-2.0`, *Vikidia FR* `CC-BY-SA-3.0`, *Wikipédia FR* `CC-BY-SA-4.0`) peuvent alimenter la rédaction (avec crédits *TASL*), tandis que les domaines `outbound_only_sources` ne peuvent apparaître que comme liens sortants vérifiés dans `resources.yaml`.

## Alternatives écartées
- Base de données ou CMS hébergé (perte de l'historique Git, coût serveur, complexité de contribution).
- Licence unique `Apache-2.0` pour tout le dépôt (inadaptée aux contenus pédagogiques dérivés de *Vikidia*/*Wikipédia* qui exigent le *ShareAlike*).

## Conséquences
- Zéro risque de contamination juridique des fiches par des contenus propriétaires ou `CC BY-NC-SA`.
- Toute contribution externe manuelle ou assistée par IA passe par une revue de `git diff` transparente et reproductible.
