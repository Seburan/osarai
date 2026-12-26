# Guide Enseignant — Programmes officiels, partage et réutilisation libre

Ce guide présente l'alignement d'Osarai avec les programmes du ministère de l'Éducation nationale et la manière dont les enseignants peuvent recommander ou réutiliser librement ses contenus en classe.

## 1. Alignement sur le Bulletin Officiel

Chaque discipline d'Osarai repose directement sur les textes officiels en vigueur publiés sur **Éduscol** (*Licence Ouverte Etalab 2.0*) :
- **Programmes actualisés** : *Mathématiques* et *Français* Cycle 4 (BO n° 10 du 5 mars 2026), *Anglais LV1* (BO n° 22 du 29 mai 2025), *EMC* (BO n° 24 du 13 juin 2024), *Technologie* (BO n° 9 du 29 février 2024), *Physique-Chimie*, *SVT* et *Histoire-Géographie* (BO n° 31 du 30 juillet 2020 et BO Cycle 3 du 22 juin 2023).
- **Respect de la liberté pédagogique de Cycle 4** : pour les disciplines scientifiques et technologiques (*Physique-Chimie*, *SVT*, *Technologie*), les thèmes sont organisés en unités autonomes sans numérotation rigide `Chapitre 1, 2, 3`, afin de s'adapter à la progression choisie par chaque équipe enseignante.
- **Transparence de la couverture** : sur chaque page matière, l'ensemble des chapitres du programme officiel apparaît dans l'ordre du BO (chapitres disponibles + chapitres encore *À venir* clairement grisés).

## 2. Partager un lien précis avec une classe (ENT / Pronote)

Chaque matière et chaque chapitre dispose d'une **adresse web stable et dédiée** (par exemple `/cycle-4/svt/la-respiration/`) :
- Vous pouvez coller directement le lien d'un chapitre dans votre cahier de textes numérique (*Pronote*, *ÉcoleDirecte*, *ENT*) avant une évaluation.
- Les pages disposent de métadonnées d'aperçu explicites (titre du chapitre et résumé court) lors du partage.
- Les élèves accèdent immédiatement à la fiche, aux cartes mémoire et au QCM **sans créer de compte** et sans publicité, aussi bien sur les postes informatiques du collège que sur téléphone ou tablette à la maison.
- Les chapitres complémentaires sont reliés entre eux en haut de page via le bandeau **Chapitres liés**.

## 3. Sources libres, illustrations vérifiées et crédits

- **Transparence complète des sources** : chaque fiche de synthèse et chaque illustration affiche ses références exactes (titre, auteur, lien d'origine et licence sous forme **TASL**).
- **Illustrations libres uniquement** : les schémas et cartes proviennent de *Wikimedia Commons* sous licences libres compatibles (`CC0`, domaine public, `CC BY`, `CC BY-SA`), accompagnés de masques de légendes ou de flèches de pointage non destructifs.
- **Ressources externes sélectionnées** : l'onglet *Ressources* renvoie vers des supports institutionnels ou éducatifs gratuits reconnus (*Lumni*, *Vikidia*, *MathALÉA*, chaînes éducatives sélectionnées) sans jamais copier de manuels propriétaires ou non commerciaux.

## 4. Réutiliser, adapter et partager (`CC BY-SA 4.0`)

Tous les découpages de programmes et contenus pédagogiques d'Osarai (fiches de cours, exercices-types résolus, cartes mémoire et QCM) sont publiés sous licence libre **[Creative Commons Attribution - Partage dans les Mêmes Conditions 4.0 International (`CC BY-SA 4.0`)](https://creativecommons.org/licenses/by-sa/4.0/deed.fr)** :
- **Vous pouvez librement** imprimer une fiche, projeter des cartes ou QCM au tableau, adapter un exercice pour vos élèves ou redistribuer une version modifiée, à condition de citer **Osarai** (avec un lien vers la page source) et de partager vos adaptations sous la même licence `CC BY-SA 4.0`.
- **Signaler une imprécision en 10 secondes** : le bouton **Signaler une erreur** présent sur chaque carte et chaque QCM permet de remonter une formulation ambiguë, une erreur scientifique ou un décalage de niveau vers le dépôt public du projet.

## 5. Sources ouvertes (`Markdown` & `YAML`) et contributions sur GitHub

### Des fichiers texte structurés réutilisables pour vos projets d'enseignement
L'intégralité des contenus pédagogiques d'Osarai est directement accessible et téléchargeable dans le **[dépôt public GitHub (`Seburan/osarai`)](https://github.com/Seburan/osarai)** dans des formats texte ouverts, lisibles et exploitables sans logiciel propriétaire :

| Fichier ouvert | Format | Contenu directement réutilisable |
| :--- | :---: | :--- |
| `curriculum/<cycle>/<matiere>.yaml` | `YAML` | Découpages complets conformes au BO, attendus officiels, bornes de programme et liens entre chapitres |
| `summary.md` | `Markdown` | Fiche de cours structurée, définitions, méthodes et exercices-types résolus (formules mathématiques en LaTeX) |
| `flashcards.yaml` | `YAML` | Banque structurée de cartes mémoire (questions/réponses, textes à trous et coordonnées de masques sur schémas) |
| `quiz.yaml` | `YAML` | Banque de QCM à 4 choix avec niveau, difficulté, réponse attendue et explication pédagogique |
| `assets.yaml` & `resources.yaml` | `YAML` | Métadonnées complètes *TASL* des illustrations Wikimedia Commons et sélection vérifiée de ressources externes |

Ces formats ouverts facilitent la réutilisation dans tout projet lié à l'enseignement : génération de polycopiés ou fiches PDF/LaTeX, import ou conversion vers des outils de classe (*Moodle*, *H5P*, *Anki*, *ENT*), création d'exercices différenciés, applications éducatives d'établissement ou projets de recherche, dans le respect de la licence **`CC BY-SA 4.0`** (le code source de la plateforme étant quant à lui libre sous licence **`Apache-2.0`**).

### Contribuer aux contenus et aux fonctionnalités
Osarai est construit comme un commun éducatif ouvert aux contributions :
- **Proposer un chapitre, une amélioration pédagogique ou une nouvelle fonctionnalité** : ouvrez une suggestion sur les **[Issues GitHub d'Osarai](https://github.com/Seburan/osarai/issues)** (par exemple pour demander en priorité un chapitre, suggérer un exercice-type ou proposer une évolution de l'interface).
- **Contribuer directement aux fichiers** : vous pouvez corriger une fiche, enrichir des cartes/QCM ou soumettre une évolution technique via une *Pull Request* en suivant le **[Guide de contribution (`CONTRIBUTING.md`)](https://github.com/Seburan/osarai/blob/main/CONTRIBUTING.md)** — y compris directement depuis l'interface web de GitHub, sans installation locale ni abonnement payant requis.
