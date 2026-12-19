## L'essentiel à retenir

En **statistiques**, on recueille des **données** sur une population (par exemple les élèves d'une classe, les températures d'une semaine ou les modes de transport) et on les organise dans un **tableau d'effectifs** pour les analyser plus facilement.

L'**effectif** d'une valeur est le nombre de fois où cette valeur apparaît dans la série. L'**effectif total** \(N\) est la somme de tous les effectifs. La **fréquence** d'une valeur mesure sa proportion dans l'ensemble de la série :

\[
f = \frac{\text{effectif de la valeur}}{\text{effectif total}}
\]

Une fréquence peut s'écrire sous **trois formes équivalentes** : une **fraction** (ex. \(\frac{6}{24} = \frac{1}{4}\)), un **nombre décimal** (\(0{,}25\)) ou un **pourcentage** (\(25\,\%\), obtenu en multipliant la fréquence décimale par \(100\)). Exprimer les données en fréquences permet notamment de **comparer deux groupes dont les effectifs totaux sont différents** (par exemple deux classes de \(24\) et \(30\) élèves). Deux contrôles permettent de vérifier immédiatement ses calculs :
- Toute fréquence vérifie toujours **\(0 \le f \le 1\)** (soit entre \(0\,\%\) et \(100\,\%\)).
- La **somme de toutes les fréquences** d'une série est toujours égale à **\(1\)** (ou **\(100\,\%\)**).

Pour communiquer visuellement des données, on choisit un **graphique adapté** :
- **Diagramme en barres** : idéal pour comparer des effectifs ou des fréquences de catégories (hauteurs proportionnelles aux effectifs).
- **Graphique cartésien** (courbe) : idéal pour suivre l'**évolution** d'une grandeur au cours du temps (température, population…).
- **Diagramme circulaire** : idéal pour montrer la **répartition** d'un tout en parts. L'angle au centre de chaque secteur est proportionnel à l'effectif (et donc à la fréquence), pour un total de **\(360^\circ\)** :

\[
\text{angle (en degrés)} = \text{fréquence} \times 360^\circ = \frac{\text{effectif}}{\text{effectif total}} \times 360^\circ
\]

Pour lire un graphique avec **esprit critique**, on vérifie toujours qu'il n'est pas **trompeur** : un **axe vertical tronqué** (qui ne part pas de \(0\)), une **échelle irrégulière** ou un **effet de perspective 3D** peuvent exagérer visuellement des écarts en réalité faibles.

Au **tableur**, toute formule commence obligatoirement par le signe **`=`** : on utilise notamment `=SOMME(B2:B6)` pour calculer un effectif total et `=MOYENNE(B2:B6)` pour calculer automatiquement une moyenne.

Enfin, la **moyenne simple** d'une série de \(n\) données numériques est le quotient de la **somme de toutes les valeurs** par le **nombre total de valeurs** :

\[
\text{moyenne} = \frac{\text{somme de toutes les valeurs}}{\text{nombre de valeurs}}
\]

La moyenne est toujours **encadrée par la plus petite valeur (minimum) et la plus grande valeur (maximum)** de la série :

\[
\text{minimum} \le \text{moyenne} \le \text{maximum}
\]

Elle correspond à la valeur unique qu'aurait chaque donnée si l'on partageait la somme totale équitablement.

---

## Définitions clés

- **Effectif** : nombre d'apparitions d'une valeur (ou d'une catégorie) dans une série statistique.
- **Effectif total** : nombre total de données recueillies, égal à la somme de tous les effectifs.
- **Fréquence** : quotient de l'effectif d'une valeur par l'effectif total (\(0 \le f \le 1\)) ; exprimée en pourcentage, elle s'obtient en multipliant par \(100\).
- **Diagramme circulaire** : disque découpé en secteurs angulaires proportionnels aux effectifs (total de \(360^\circ\) pour le disque complet ; \(180^\circ\) pour un diagramme semi-circulaire).
- **Graphique trompeur** : représentation qui déforme la perception des proportions (axe des ordonnées tronqué ne démarrant pas à \(0\), graduations irrégulières ou effet 3D inclinant le disque).
- **Moyenne simple** : quotient de la somme de toutes les valeurs d'une série par le nombre de valeurs de cette série.

---

## Méthodes et exercices-types résolus

### Exercice-type 1 — Compléter un tableau d'effectifs, de fréquences et d'angles pour un diagramme circulaire

> **Énoncé** : *On demande aux \(24\) élèves d'une classe de 5ème leur moyen de transport principal : \(12\) viennent à pied, \(6\) en bus, \(3\) à vélo et les autres en voiture. 1. Calculer l'effectif des élèves venant en voiture. 2. Calculer la fréquence (en fraction simplifiée, décimal et pourcentage) et l'angle du diagramme circulaire pour chaque catégorie. 3. Vérifier la cohérence des totaux.*

1. **Effectif manquant (voiture)** : \(24 - (12 + 6 + 3) = 24 - 21 = 3\) élèves.
2. **Fréquences et angles** (effectif total \(= 24\), angle \(= \text{fréquence} \times 360^\circ\)) :
   - **À pied** : \(f = \frac{12}{24} = \frac{1}{2} = 0{,}5 = 50\,\%\) ; angle \(= 0{,}5 \times 360^\circ = 180^\circ\).
   - **Bus** : \(f = \frac{6}{24} = \frac{1}{4} = 0{,}25 = 25\,\%\) ; angle \(= 0{,}25 \times 360^\circ = 90^\circ\).
   - **Vélo** : \(f = \frac{3}{24} = \frac{1}{8} = 0{,}125 = 12{,}5\,\%\) ; angle \(= 0{,}125 \times 360^\circ = 45^\circ\).
   - **Voiture** : \(f = \frac{3}{24} = \frac{1}{8} = 0{,}125 = 12{,}5\,\%\) ; angle \(= 0{,}125 \times 360^\circ = 45^\circ\).
3. **Contrôles de cohérence** :
   - Somme des effectifs : \(12 + 6 + 3 + 3 = 24\).
   - Somme des fréquences : \(0{,}5 + 0{,}25 + 0{,}125 + 0{,}125 = 1\) (soit \(50\,\% + 25\,\% + 12{,}5\,\% + 12{,}5\,\% = 100\,\%\)).
   - Somme des angles : \(180^\circ + 90^\circ + 45^\circ + 45^\circ = 360^\circ\).

### Exercice-type 2 — Calculer, contrôler et utiliser la moyenne simple d'une série

> **Énoncé** : *Un élève a obtenu les \(5\) notes suivantes en mathématiques : \(11\) ; \(15\) ; \(13\) ; \(17\) ; \(14\). 1. Calculer sa moyenne simple et contrôler son encadrement. 2. Quelle note doit-il obtenir au \(6\)e contrôle pour atteindre une moyenne exacte de \(14{,}5\) ?*

1. **Calcul de la moyenne** :

   \[
   \text{moyenne} = \frac{11 + 15 + 13 + 17 + 14}{5} = \frac{70}{5} = 14
   \]

   **Contrôle d'encadrement** : le minimum est \(11\) et le maximum est \(17\) ; on a bien \(11 \le 14 \le 17\).
2. **Recherche de la \(6\)e note** : pour avoir une moyenne de \(14{,}5\) sur \(6\) notes, la somme totale des \(6\) notes doit valoir :

   \[
   14{,}5 \times 6 = 87
   \]

   Les \(5\) premières notes totalisent déjà \(70\) points, donc la \(6\)e note doit être :

   \[
   87 - 70 = 17
   \]

### Exercice-type 3 — Utiliser les formules de tableur

> **Énoncé** : *Dans une feuille de tableur, les nombres de livres lus par \(4\) classes de 5ème sont saisis dans les cellules `B2` (\(42\)), `B3` (\(50\)), `B4` (\(38\)) et `B5` (\(46\)). 1. Quelle formule saisir en `B6` pour obtenir le total ? 2. Quelle formule saisir en `B7` pour calculer la moyenne par classe ? 3. Quelle formule saisir en `C2` pour calculer la fréquence de la classe de `B2` ?*

1. **Total en `B6`** : `=SOMME(B2:B5)` (affiche \(176\)).
2. **Moyenne en `B7`** : `=MOYENNE(B2:B5)` (affiche \(\frac{176}{4} = 44\)).
3. **Fréquence en `C2`** : `=B2/B6` (ou `=B2/176`, qui affiche environ \(0{,}239\), soit \(23{,}9\,\%\)).

---

## Schémas et repères

### Choix du graphique adapté aux données

| Type de graphique | Quand le choisir ? | Règle de construction |
| :--- | :--- | :--- |
| **Diagramme en barres** | Comparer des effectifs ou fréquences de catégories distinctes | Barres de même largeur, axe vertical **démarrant à \(0\)** |
| **Graphique cartésien** | Observer l'**évolution** d'une grandeur dans le temps | Abscisse (horizontal) : temps ; ordonnée (vertical) : valeur |
| **Diagramme circulaire** | Visualiser des **parts d'un tout** (répartition sur \(100\,\%\)) | Secteur d'angle \(\text{fréquence} \times 360^\circ\), **en 2D à plat** |

### Illustration — Pourquoi un diagramme circulaire en 3D est trompeur

![Comparaison entre un diagramme circulaire incliné en 3D à gauche et le même diagramme circulaire à plat en 2D à droite montrant les parts exactes 42 %, 42 %, 11 % et 5 %](assets/c4-maths-statistiques-effectifs-frequences-et-moyenne--diagramme-circulaire-3d-trompeur.webp)

À gauche, l'inclinaison en **3D** grossit artificiellement le secteur **bleu** placé au premier plan (qui ne représente pourtant que **\(5\,\%\)**) et écrase le secteur **noir** au fond (qui représente pourtant **\(11\,\%\)**, soit plus du double !). Le diagramme **à plat en 2D** à droite restitue fidèlement les proportions réelles (\(42\,\% + 42\,\% + 11\,\% + 5\,\% = 100\,\%\)).

---

## Pièges fréquents au contrôle

- **Oublier le signe `=` au début d'une formule de tableur** : écrire `SOMME(B2:B5)` sans `=` affiche simplement du texte ; il faut toujours écrire `=SOMME(B2:B5)` ou `=MOYENNE(B2:B5)`.
- **Trouver une fréquence supérieure à \(1\) (ou à \(100\,\%\))** : c'est impossible ! Si cela arrive, vous avez probablement divisé l'effectif total par l'effectif partiel au lieu de l'inverse.
- **Confondre fréquence décimale et pourcentage** : une fréquence de \(0{,}35\) vaut **\(35\,\%\)** (on multiplie par \(100\)), jamais \(0{,}35\,\%\).
- **Trouver une moyenne hors de l'intervalle \([\text{min}\,;\,\text{max}]\)** : si vos notes vont de \(8\) à \(16\) et que vous trouvez une moyenne de \(25{,}33\), il y a forcément une erreur (souvent l'oubli de parenthèses sur la calculatrice : `8+12+16/3` calcule \(8 + 12 + \frac{16}{3} \approx 25{,}33\) car seule la note `16` est divisée par `3` !).
- **Se faire piéger par un axe vertical tronqué** : si l'axe d'un diagramme en barres démarre à \(90\) au lieu de \(0\), une barre à \(100\) paraît deux fois plus haute qu'une barre à \(95\), alors que l'écart réel n'est que de \(5\) unités !
- **Multiplier par \(100\) au lieu de \(360^\circ\) pour un diagramme circulaire** : l'angle d'un secteur vaut \(\text{fréquence} \times 360^\circ\) (ou \(\frac{\text{pourcentage}}{100} \times 360^\circ\), soit \(\text{pourcentage} \times 3{,}6^\circ\)).
