## L'essentiel à retenir

Les **probabilités** permettent de mesurer mathématiquement les chances qu'un évènement se réalise lors d'une **expérience aléatoire** (une expérience dont on connaît tous les résultats possibles, mais dont on ne peut pas prévoir le résultat à l'avance : lancer une pièce, lancer un dé, tirer une boule sans regarder dans une urne opaque).

Il est essentiel de distinguer la **situation réelle** (une pièce ou un dé fabriqué matériellement) du **modèle probabiliste** utilisé pour la décrire (on modélise un dé bien fabriqué par un « dé équilibré » dont toutes les faces ont la même chance de sortir).

Une probabilité est toujours un nombre compris entre **\(0\) et \(1\)** :

\[
0 \le P(E) \le 1
\]

On peut l'exprimer de **trois manières équivalentes** et la relier au langage courant :
- **En fraction** : \(\frac{1}{4}\) (« une chance sur quatre ») ;
- **En écriture décimale** : \(0{,}25\) ;
- **En pourcentage** : \(25\,\%\).

Deux **propriétés fondamentales** permettent toujours de contrôler ses calculs :
1. Une probabilité ne peut **jamais** être négative ni strictement supérieure à \(1\) (ou à \(100\,\%\)).
2. La **somme des probabilités de toutes les issues élémentaires** d'une expérience aléatoire est toujours égale à **\(1\)** (ou \(100\,\%\)).

Lorsque toutes les issues d'une expérience aléatoire ont **exactement la même probabilité** de se produire, on parle de situation d'**équiprobabilité**. L'équiprobabilité est une **hypothèse de modélisation** que l'on justifie par un **argument de symétrie** (pièce homogène, dé cubique équilibré, boules indiscernables au toucher, roue partagée en secteurs identiques). En situation d'équiprobabilité, la probabilité d'un évènement \(E\) vaut :

\[
P(E) = \frac{\text{nombre d'issues favorables à } E}{\text{nombre total d'issues possibles}}
\]

Enfin, lorsqu'on **répète matériellement** une expérience aléatoire (par exemple \(20\) ou \(50\) lancers de dé), on relève les résultats dans un **tableau d'effectifs et de fréquences**. La **fréquence observée** d'une issue lors d'une série de lancers est généralement **différente** de sa probabilité théorique (à cause du hasard), tout en restant un nombre compris entre \(0\) et \(1\).

---

## Définitions clés

- **Expérience aléatoire** : expérience dont on peut lister à l'avance tous les résultats possibles, mais dont l'issue ne peut pas être prévue avec certitude avant de la réaliser.
- **Issue** : chacun des résultats élémentaires possibles d'une expérience aléatoire (par exemple, pour un dé classique à \(6\) faces : \(1, 2, 3, 4, 5\) ou \(6\)).
- **Évènement** : condition portant sur le résultat de l'expérience, réalisée par une ou plusieurs issues (ex. « obtenir un nombre pair » est réalisé par les issues \(2, 4\) et \(6\)).
- **Évènement impossible** : évènement qui ne peut jamais se produire ; sa probabilité vaut **\(0\)** (ex. obtenir \(7\) avec un dé standard numéroté de \(1\) à \(6\)).
- **Évènement certain** : évènement qui se produit obligatoirement à chaque essai ; sa probabilité vaut **\(1\)** (ex. obtenir un nombre inférieur ou égal à \(6\) avec un dé standard).
- **Équiprobabilité** : situation dans laquelle toutes les issues élémentaires ont exactement la **même probabilité** (s'il y a \(n\) issues équiprobables, chacune a une probabilité égale à \(\frac{1}{n}\)).

---

## Méthodes et exercices-types résolus

### Exercice-type 1 — Calculer des probabilités dans une urne (équiprobabilité)

> **Énoncé** : *Une urne opaque contient \(12\) boules indiscernables au toucher : \(5\) boules bleues, \(3\) boules rouges et \(4\) boules vertes. On tire une boule au hasard. 1. Justifier que la situation relève de l'équiprobabilité. 2. Calculer la probabilité de tirer une boule rouge, puis l'exprimer sous forme fractionnaire, décimale et en pourcentage. 3. Calculer la probabilité de l'évènement \(A\) : « tirer une boule bleue ou verte ». 4. Vérifier que la somme des probabilités des trois couleurs vaut \(1\).*

1. **Modèle d'équiprobabilité** : les \(12\) boules sont indiscernables au toucher et le tirage se fait au hasard dans une urne opaque ; par argument de symétrie, chaque boule a la même probabilité \(\frac{1}{12}\) d'être tirée.
2. **Probabilité de tirer une boule rouge** : il y a \(3\) boules rouges sur \(12\) boules au total :

   \[
   P(\text{rouge}) = \frac{3}{12} = \frac{1}{4} = 0{,}25 = 25\,\%
   \]

   Cela correspond à « **une chance sur quatre** ».
3. **Probabilité de l'évènement \(A\) (« bleue ou verte »)** : on compte les issues favorables : \(5 + 4 = 9\) boules conviennent sur \(12\) :

   \[
   P(A) = \frac{9}{12} = \frac{3}{4} = 0{,}75 = 75\,\%
   \]

4. **Vérification de la somme** :

   \[
   P(\text{bleue}) + P(\text{rouge}) + P(\text{verte}) = \frac{5}{12} + \frac{3}{12} + \frac{4}{12} = \frac{12}{12} = 1
   \]

### Exercice-type 2 — Placer des évènements sur l'échelle de probabilité et passer du langage courant au calcul

> **Énoncé** : *Ranger du moins probable au plus probable les cinq évènements suivants en précisant leur position sur l'échelle de probabilité de \(0\) à \(1\) :*
> - *\(E_1\) : obtenir \(10\) fois de suite le chiffre \(1\) en lançant un dé équilibré ;*
> - *\(E_2\) : obtenir un nombre pair en lançant un dé équilibré ;*
> - *\(E_3\) : obtenir le chiffre \(8\) en lançant un dé équilibré à \(6\) faces ;*
> - *\(E_4\) : ne pas obtenir la bonne combinaison en jouant une grille au loto ;*
> - *\(E_5\) : obtenir un entier compris entre \(1\) et \(6\) en lançant un dé à \(6\) faces.*

1. **Analyse des probabilités** :
   - \(E_3\) est **impossible** : \(P(E_3) = 0\).
   - \(E_1\) est **quasi impossible** : sa probabilité est strictement positive mais extrêmement proche de \(0\).
   - \(E_2\) a \(3\) issues favorables (\(2, 4, 6\)) sur \(6\) : \(P(E_2) = \frac{3}{6} = \frac{1}{2} = 0{,}5\) (**une chance sur deux**).
   - \(E_4\) est **très probable** (quasi certain) : sa probabilité est très proche de \(1\) sans être égale à \(1\).
   - \(E_5\) est **certain** : \(P(E_5) = 1\).
2. **Classement croissant des probabilités sur l'échelle de \(0\) à \(1\)** :

   \[
   P(E_3) = 0 \;<\; P(E_1) \;<\; P(E_2) = 0{,}5 \;<\; P(E_4) \;<\; P(E_5) = 1
   \]

### Exercice-type 3 — Relever effectifs et fréquences lors d'une répétition matérielle

> **Énoncé** : *On lance \(40\) fois une pièce de monnaie et on obtient \(17\) fois « Pile » et \(23\) fois « Face ». 1. Dresser le tableau des effectifs et des fréquences (en fraction, en écriture décimale et en pourcentage). 2. La fréquence observée de « Pile » est-elle égale à la probabilité théorique du modèle d'une pièce équilibrée ? Cela prouve-t-il que la pièce est truquée ?*

1. **Tableau d'effectifs et de fréquences** (effectif total \(= 40\)) :
   - « Pile » : effectif \(17\), fréquence \(\frac{17}{40} = 0{,}425 = 42{,}5\,\%\).
   - « Face » : effectif \(23\), fréquence \(\frac{23}{40} = 0{,}575 = 57{,}5\,\%\).
   - Contrôle : \(17 + 23 = 40\) et \(0{,}425 + 0{,}575 = 1\) (\(42{,}5\,\% + 57{,}5\,\% = 100\,\%\)).
2. **Comparaison avec le modèle théorique** : pour une pièce équilibrée, la probabilité théorique de « Pile » est \(P(\text{Pile}) = \frac{1}{2} = 0{,}5 = 50\,\%\). La fréquence observée (\(42{,}5\,\%\)) s'en écarte, ce qui est tout à fait normal sur seulement \(40\) lancers : **non**, un tel écart ne prouve pas que la pièce est truquée, car le hasard produit naturellement des fluctuations d'un échantillon à l'autre.

---

## Schémas et repères

### Échelle de probabilité de \(0\) à \(1\) et correspondances usuelles

| Position sur l'échelle | Valeur (fraction / décimal / \(\%\)) | Qualificatif usuel | Exemple de référence (5ème) |
| :---: | :---: | :--- | :--- |
| **\(0\)** | \(0 = 0\,\%\) | **Impossible** | Obtenir \(7\) avec un dé équilibré à \(6\) faces |
| **Proche de \(0\)** | Ex. \(\approx 0{,}000\,000\,02\) | **Quasi impossible** | Obtenir \(10\) fois de suite « \(1\) » avec un dé équilibré |
| **Entre \(0\) et \(0{,}5\)** | Ex. \(\frac{1}{6} \approx 0{,}17\) · \(\frac{1}{4} = 0{,}25 = 25\,\%\) | **Peu probable** | Obtenir « \(6\) » au dé ; « une chance sur quatre » |
| **\(0{,}5\)** | \(\frac{1}{2} = 0{,}5 = 50\,\%\) | **Une chance sur deux** | Obtenir « Pile » avec une pièce équilibrée |
| **Entre \(0{,}5\) et \(1\)** | Ex. \(\frac{3}{4} = 0{,}75 = 75\,\%\) | **Probable / très probable** | Tirer une boule bleue ou verte (ex. 1) ; ne pas gagner au loto (très proche de \(1\)) |
| **\(1\)** | \(1 = 100\,\%\) | **Certain** | Obtenir un nombre entre \(1\) et \(6\) avec un dé standard |

### Modèle probabiliste vs expérience réelle

| Aspect | Expérience réelle (matérielle) | Modèle probabiliste (mathématique) |
| :--- | :--- | :--- |
| **Grandeur mesurée** | **Fréquence observée** \(f = \frac{\text{effectif}}{\text{nombre d'essais}}\) | **Probabilité théorique** \(P(E)\) |
| **Comportement** | Varie d'une série de lancers à l'autre (fluctuations du hasard) | Nombre fixe défini par le modèle (ex. \(\frac{1}{6}\) par symétrie) |
| **Règle commune** | Toujours entre \(0\) et \(1\) ; somme des fréquences \(= 1\) | Toujours entre \(0\) et \(1\) ; somme des probabilités des issues \(= 1\) |

---

## Pièges fréquents au contrôle

- **Donner une probabilité supérieure à \(1\) ou négative** : si vous trouvez \(P(E) = 1{,}2\) ou \(P(E) = \frac{7}{6}\), c'est obligatoirement une erreur (vous avez probablement inversé numérateur et dénominateur !).
- **Appliquer la formule d'équiprobabilité sans vérifier que les issues sont équiprobables** : dans une urne contenant \(3\) boules rouges et \(1\) boule verte, les deux couleurs « rouge » et « verte » ne sont **pas** équiprobables (\(P(\text{rouge}) = \frac{3}{4}\) et \(P(\text{verte}) = \frac{1}{4}\), et non \(\frac{1}{2}\) chacune !). Ce sont les **\(4\) boules individuelles** qui sont équiprobables.
- **Confondre « quasi impossible » et « impossible »** : gagner au loto ou obtenir \(10\) fois de suite « \(1\) » au dé a une probabilité très proche de \(0\), mais **pas égale à \(0\)** ; l'évènement n'est pas impossible.
- **Confondre probabilité et fréquence observée** : si on lance \(10\) fois une pièce équilibrée et qu'on obtient \(7\) fois « Pile », la **fréquence** est \(0{,}7\), mais la **probabilité** d'obtenir « Pile » au lancer suivant reste **\(\frac{1}{2} = 0{,}5\)** (la pièce n'a pas de mémoire).
- **Oublier de simplifier la fraction ou confondre écriture décimale et pourcentage** : \(\frac{1}{4} = 0{,}25 = 25\,\%\) (et non \(0{,}25\,\%\) !).
- **Mal lire les inégalités strictes ou larges dans un énoncé de dé** : « obtenir un nombre **strictement** supérieur à \(4\) » correspond aux issues \(5\) et \(6\) (\(2\) issues), alors que « supérieur **ou égal** à \(4\) » correspond aux issues \(4\), \(5\) et \(6\) (\(3\) issues).
