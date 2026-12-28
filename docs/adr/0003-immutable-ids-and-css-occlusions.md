# ADR 0003 — Identifiants Permanents Monotones et Masques CSS Non Destructifs

- **Statut** : Acceptée
- **Date** : 2026-11-15 (révisée en `v0.2.0` et `v0.3.0`, formalisée le 2026-12-25)

## Contexte
Deux contraintes critiques conditionnent la pérennité d'Osarai :
1. Préserver l'historique d'apprentissage des élèves (progression locale, future répétition espacée FSRS dans le navigateur et futurs paquets Anki `.apkg`) lorsque des cartes ou QCM sont corrigés, complétés ou retirés.
2. Permettre des questions visuelles en sciences et en géographie à partir d'illustrations Wikimedia Commons dont la plupart comportent déjà des légendes imprimées ou sont des fonds muets nécessitant un pointage précis.

## Décision
1. **Identifiants permanents monotones** (`<c3|c4>-<subj>-<slug>-c<NNNN>` / `-q<NNNN>`), attribués uniquement par `uv run osarai assign-ids` et contrôlés face à Git (`--against-ref origin/main`) :
   - Interdiction absolue de renommer, réattribuer ou supprimer silencieusement un `id`, ou de changer le `type` (`basic` ↔ `cloze`) d'une carte publiée.
   - Retrait propre exclusivement par ajout dans `meta.yaml -> retired_ids` sans jamais décrémenter `last_card_seq` / `last_quiz_seq`.
   - Nommage plat des médias (`<cycle_code>-<subj>-<slug>--<asset_id>.<webp|png>`) prêt sans migration pour `collection.media/` d'Anki.
2. **Illustrations non destructives en deux modes** :
   - Schémas légendés (`has_labels: true`) : masques CSS opaques en pourcentage (`role: "target"` / `"mask"`, `{x, y, w, h}`).
   - Cartes/schémas muets (`has_labels: false`) : flèches vectorielles SVG à halo blanc uniforme (`role: "pointer"`, `{x, y, from_x, from_y}`).
   - Verrouillage CSS `aspect-ratio: var(--asset-w) / var(--asset-h)` sans `object-fit` et fond `#ffffff` y compris en mode sombre, avec contrôle visuel HITL obligatoire via `uv run osarai preview-occlusions` (`--full`, `--mobile-800w`, `--zoom`).

## Alternatives écartées
- Numérotation séquentielle par position dans le fichier YAML (casse l'historique SRS et Anki à chaque insertion/suppression).
- Édition destructive des images PNG/WebP pour effacer les légendes (perte de la source réversible et duplication de fichiers).
- Génération d'images anatomiques ou cartographiques par IA générative (risque élevé d'erreurs scientifiques ou géographiques).

## Conséquences
- La migration vers la répétition espacée FSRS (`v0.10.0`) et la compilation `.apkg` (`v0.13.0`) s'appuient directement sur les `id` et images existants sans aucune migration de contenu.
