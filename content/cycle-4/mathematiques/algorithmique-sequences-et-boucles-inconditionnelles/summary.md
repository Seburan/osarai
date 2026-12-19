## L'essentiel à retenir

Un **algorithme** est une suite finie et ordonnée d'instructions précises permettant de résoudre un problème ou de réaliser un tracé. Lorsqu'on écrit un algorithme dans un langage exécutable par un ordinateur (comme le langage par blocs **Scratch**), on obtient un **programme**.

Dans un programme par blocs, les instructions d'une **séquence linéaire** s'exécutent **strictement dans l'ordre**, du haut vers le bas, à partir d'un bloc déclencheur (ex. `quand le drapeau vert est cliqué`). La scène Scratch est munie d'un **repère orthogonal** de centre \((0\,;\,0)\) où l'abscisse \(x\) augmente vers la droite et l'ordonnée \(y\) vers le haut. Avant de lancer un tracé géométrique, il est indispensable d'**initialiser** le lutin : utiliser `relever le stylo` (pour déplacer le lutin sans laisser de trace, utile aussi pour les pointillés ou les figures séparées), replacer le lutin à sa position de départ `aller à x: 0 y: 0`, `effacer tout`, choisir sa direction `s'orienter à 90` vers la droite, puis poser le stylo `stylo en position d'écriture`.

Tout programme informatique transforme des **entrées** en **sorties** :
- **Entrée (en 5ème, lecture seule d'une saisie)** : le bloc `demander "Choisir un nombre" et attendre` invite l'utilisateur à saisir une valeur, qui est aussitôt accessible en lecture via le bloc **`réponse`**.
- **Sortie** : le résultat produit par le programme (un texte affiché par `dire ...`, une position finale ou une figure géométrique tracée à l'écran).

Pour **traduire une formule mathématique en blocs opérateurs**, l'emboîtement des blocs remplace les **parenthèses** : **le bloc le plus profondément emboîté est toujours calculé en premier** !
- Le programme « multiplier par \(3\), puis ajouter \(5\) » s'écrit en blocs : `( (réponse * 3) + 5 )`, ce qui correspond à \(3x + 5\).
- Le programme « ajouter \(5\), puis multiplier par \(3\) » s'écrit en blocs : `( (réponse + 5) * 3 )`, ce qui correspond à \(3(x + 5)\).

Lorsque la même séquence d'instructions doit être exécutée plusieurs fois de suite, on utilise une **boucle inconditionnelle** : le bloc **`répéter n fois`**. Le nombre d'itérations \(n\) est fixé à l'avance ; cette boucle raccourcit le script, limite les erreurs et facilite la modification des paramètres (longueur du côté, nombre de répétitions…). On peut également **imbriquer deux boucles inconditionnelles** (`répéter n fois` contenant `répéter p fois`) pour reproduire un polygone en frise ou en rosace : les instructions de la boucle intérieure s'exécutent alors **\(n \times p\) fois** (et jamais \(n + p\) fois !). Par exemple, une rosace de \(6\) carrés (`répéter 6 fois [répéter 4 fois [avancer de 50 ; tourner à gauche de 90°] ; tourner à gauche de 60°]`) exécute `avancer de 50` exactement \(6 \times 4 = 24\) fois.

L'application phare en 5ème est le **tracé d'un polygone régulier** à \(n\) côtés (tous les côtés de même longueur et tous les angles égaux). Quand le lutin arrive à un sommet, il regarde dans le **prolongement** du côté qu'il vient de tracer : pour tourner vers le côté suivant, il doit pivoter de l'**angle extérieur** (et non de l'angle intérieur !). Comme le lutin effectue un tour complet de \(360^\circ\) en parcourant les \(n\) sommets :

\[
\text{angle de rotation (extérieur)} = 180^\circ - \text{angle intérieur} = \frac{360^\circ}{n}
\]

Ainsi, pour tracer un **triangle équilatéral** (angles intérieurs de \(60^\circ\)), le lutin doit tourner de **\(180^\circ - 60^\circ = 120^\circ\)** (et jamais de \(60^\circ\) !).

---

## Définitions clés

- **Algorithme** : méthode générale composée d'une suite finie, ordonnée et non ambiguë d'étapes permettant d'obtenir un résultat.
- **Séquence d'instructions** : suite de blocs empilés exécutés **un par un dans l'ordre**, de haut en bas.
- **Entrée / Sortie** : une **entrée** est une donnée fournie au programme (ex. le nombre saisi dans `réponse`) ; une **sortie** est le résultat renvoyé (affichage `dire ...` ou tracé géométrique).
- **Blocs opérateurs imbriqués** : blocs mathématiques (`+`, `-`, `*`, `/`) emboîtés les uns dans les autres ; l'ordre d'emboîtement impose les priorités de calcul comme les parenthèses.
- **Boucle inconditionnelle (`répéter n fois`)** : structure de contrôle qui exécute exactement \(n\) fois de suite la séquence de blocs placée à l'intérieur (le nombre \(n\) est connu avant d'entrer dans la boucle).
- **Angle de rotation extérieur** : angle dont doit tourner le lutin par rapport à sa direction d'avancement ; il est toujours **supplémentaire** à l'angle intérieur du polygone (\(\text{angle extérieur} = 180^\circ - \text{angle intérieur}\)).

---

## Méthodes et exercices-types résolus

### Exercice-type 1 — Traduire une formule en blocs opérateurs et prévoir le résultat avant exécution

> **Énoncé** : *On considère le script Scratch suivant :*
> 1. `quand le drapeau vert est cliqué`
> 2. `demander "Choisir un nombre" et attendre`
> 3. `dire ( ( (réponse + 4) * 2 ) - 3 )`
>
> *1. Identifier l'entrée et la sortie de ce programme. 2. Écrire la formule mathématique correspondante pour un nombre de départ noté \(x\). 3. Prévoir le résultat affiché si l'utilisateur saisit \(x = 5\).*

1. **Entrée et sortie** : l'**entrée** est le nombre saisi par l'utilisateur (stocké en lecture dans le bloc `réponse`) ; la **sortie** est le nombre affiché à l'écran par le bloc `dire`.
2. **Traduction en formule mathématique** (de l'intérieur vers l'extérieur) :
   - Bloc le plus profond : `réponse + 4` \(\to x + 4\).
   - Bloc intermédiaire : `(réponse + 4) * 2` \(\to (x + 4) \times 2 = 2(x + 4)\).
   - Bloc extérieur : `((réponse + 4) * 2) - 3` \(\to 2(x + 4) - 3\).
3. **Prévision pour \(x = 5\)** :

   \[
   2 \times (5 + 4) - 3 = 2 \times 9 - 3 = 18 - 3 = 15
   \]

   Le lutin affiche **`15`**.

### Exercice-type 2 — Analyser un script de tracé et modifier ses paramètres

> **Énoncé** : *Un lutin est initialisé au point \((0\,;\,0)\), orienté vers la droite (`90°`), stylo posé. Il exécute :*
> - `répéter 3 fois :`
>   - `avancer de 80 pas`
>   - `tourner à gauche de 120 degrés`
>
> *1. Quelle figure géométrique obtient-on ? Préciser la longueur de son côté et son périmètre. 2. Que faut-il modifier dans le script pour tracer un **hexagone régulier** de même périmètre ?*

1. **Analyse du script** : la boucle s'exécute \(3\) fois en avançant de \(80\) pas et en tournant à chaque sommet de \(120^\circ\) (\(3 \times 120^\circ = 360^\circ\), soit un tour complet ; l'angle intérieur mesure \(180^\circ - 120^\circ = 60^\circ\)). On obtient un **triangle équilatéral** de côté **\(80\) pas** et de périmètre \(3 \times 80 = 240\) pas.
2. **Modification des paramètres pour un hexagone régulier (\(n = 6\) côtés) de périmètre \(240\) pas** :
   - Nombre de répétitions : remplacer `3` par **`6`**.
   - Longueur de chaque côté : \(\frac{240}{6} = 40\) pas (remplacer `80` par **`40`**).
   - Angle de rotation extérieur : \(\frac{360^\circ}{6} = 60^\circ\) (remplacer `120` par **`60`**).

### Exercice-type 3 — Utiliser une boucle inconditionnelle pour tracer un rectangle ou un motif répété

> **Énoncé** : *Écrire un script court utilisant une boucle `répéter ... fois` pour tracer un **rectangle** de longueur \(120\) pas et de largeur \(50\) pas.*

1. **Repérage du motif répété** : un rectangle possède \(4\) angles droits (donc angle de rotation extérieur \(= 180^\circ - 90^\circ = 90^\circ\)) et alterne deux fois le couple « longueur \(120\), largeur \(50\) ».
2. **Script factorisé avec boucle inconditionnelle** :
   - `répéter 2 fois :`
     - `avancer de 120 pas`
     - `tourner à gauche de 90 degrés`
     - `avancer de 50 pas`
     - `tourner à gauche de 90 degrés`
3. **Vérification** : le lutin trace \(2 \times 2 = 4\) côtés, tourne de \(2 \times 180^\circ = 360^\circ\) au total et revient exactement à son point et à sa direction de départ (périmètre \(= 2 \times (120 + 50) = 340\) pas).

---

## Schémas et repères

### Angles de rotation du lutin pour tracer les polygones réguliers usuels

| Polygone régulier | Nombre de côtés (`répéter n fois`) | Angle intérieur | Angle de rotation du lutin (\(\frac{360^\circ}{n} = 180^\circ - \text{intérieur}\)) |
| :--- | :---: | :---: | :---: |
| **Triangle équilatéral** | `3` | \(60^\circ\) | **\(120^\circ\)** |
| **Carré** | `4` | \(90^\circ\) | **\(90^\circ\)** |
| **Pentagone régulier** | `5` | \(108^\circ\) | **\(72^\circ\)** |
| **Hexagone régulier** | `6` | \(120^\circ\) | **\(60^\circ\)** |
| **Octogone régulier** | `8` | \(135^\circ\) | **\(45^\circ\)** |

### Orientation standard du lutin dans Scratch

| Valeur du bloc `s'orienter à ...` | Direction du déplacement du lutin |
| :---: | :--- |
| **`90`** | Vers la **droite** (direction par défaut au démarrage) |
| **`0`** | Vers le **haut** |
| **`-90`** | Vers la **gauche** |
| **`180`** | Vers le **bas** |

---

## Pièges fréquents au contrôle

- **Écrire `tourner de 60 degrés` au lieu de `120 degrés` pour tracer un triangle équilatéral** : le piège n° 1 de 5ème ! Le lutin tourne toujours de l'**angle extérieur** (\(180^\circ - 60^\circ = 120^\circ\)). S'il tourne de \(60^\circ\), il trace un demi-hexagone ouvert et jamais un triangle !
- **Confondre l'ordre d'emboîtement des blocs opérateurs** : `(réponse * 2) + 5` calcule \(2x + 5\), tandis que `(réponse + 5) * 2` calcule \(2(x + 5) = 2x + 10\). Lisez toujours **de l'intérieur vers l'extérieur**.
- **Oublier `stylo en position d'écriture` ou `effacer tout` à l'initialisation** : sans `stylo en position d'écriture`, le lutin se déplace sans laisser aucune trace ; sans `effacer tout`, le nouveau dessin se superpose à l'ancien.
- **Placer l'initialisation (ou `effacer tout`) à l'intérieur de la boucle `répéter n fois`** : si `effacer tout` est dedans, le programme efface chaque côté avant de tracer le suivant !
- **Compter un seul déplacement pour un rectangle dans `répéter 4 fois`** : un rectangle a deux dimensions différentes (\(L\) et \(l\)), donc on utilise **`répéter 2 fois`** avec les deux côtés (\(L\) puis \(l\)) à l'intérieur (et non `répéter 4 fois`, qui tracerait un carré ou ferait deux tours complets !).
- **Additionner au lieu de multiplier le nombre de répétitions de boucles imbriquées** : une boucle `répéter 4 fois` placée à l'intérieur d'une boucle `répéter 6 fois` exécute son contenu **\(6 \times 4 = 24\) fois** (et non \(6 + 4 = 10\) fois !).
- **Oublier de vérifier que la somme des rotations d'un polygone fermé vaut \(360^\circ\)** : pour tout polygone régulier fermé, `nombre de répétitions × angle de rotation` doit toujours égaler **\(360^\circ\)** (ex. \(5 \times 72^\circ = 360^\circ\)).
