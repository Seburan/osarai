## L'essentiel à retenir

Une **expression littérale** est une expression mathématique contenant une ou plusieurs **lettres** qui désignent des nombres variables (par exemple la longueur \(c\) d'un côté, le rang \(n\) d'un motif géométrique, ou un nombre choisi \(x\)). Le calcul littéral permet de **produire des formules générales** (double \(2n\), triple \(3n\), successeur \(n + 1\), prédécesseur \(n - 1\), périmètre \(4c\), aire \(L \times \ell\)) et de décrire une **suite de motifs évolutifs** pour n'importe quelle étape \(n\).

Pour alléger l'écriture, on applique les **conventions de simplification du signe \(\times\)** :
- On peut supprimer le signe \(\times\) **devant une lettre** ou **devant une parenthèse** : \(3 \times x = 3x\), \(a \times b = ab\), \(4 \times (x + 2) = 4(x + 2)\).
- Le nombre s'écrit toujours **devant la lettre** : \(x \times 5 = 5x\).
- Cas particuliers : **\(1 \times x = x\)**, **\(0 \times x = 0\)**, **\(x \times x = x^2\)** et **\(x \times x \times x = x^3\)**.
- On ne supprime **jamais** le signe \(\times\) entre **deux chiffres** (\(3 \times 5 = 15 \neq 35\) !).

Pour **calculer la valeur numérique d'une expression par substitution**, on **rétablit tous les signes \(\times\) sous-entendus**, on remplace la lettre par le nombre donné, puis on applique les priorités opératoires : pour \(x = 5\), \(3x + 2 = 3 \times 5 + 2 = 15 + 2 = 17\) (et non \(35 + 2\)).

Pour **tester si une égalité est vraie ou fausse** pour une valeur donnée (par exemple \(4x + 1 = 2x + 9\) pour \(x = 4\)), on calcule **séparément** :
1. le **membre de gauche** (\(4 \times 4 + 1 = 17\)) ;
2. le **membre de droite** (\(2 \times 4 + 9 = 17\)) ;
3. on **compare** les deux résultats pour conclure (ici \(17 = 17\), donc l'égalité est vraie pour \(x = 4\)).

La **distributivité simple** relie les **produits** (dernière opération : \(\times\), ex. \(3(x + 2)\)) aux **sommes ou différences** (dernière opération : \(+\) ou \(-\), ex. \(3x + 6\)) dans les deux sens :
- **Développer** (transformer un produit en somme/différence) : \(k(a + b) = ka + kb\) et \(k(a - b) = ka - kb\) (ex. \(3(x + 4) = 3x + 12\)).
- **Factoriser** (transformer une somme/différence en produit grâce à un facteur commun) : \(ka + kb = k(a + b)\) (ex. \(5x + 15 = 5(x + 3)\)).
- **Réduire** une expression consiste à regrouper les termes de même nature (les termes en \(x\) entre eux, et les nombres seuls entre eux) : \(3x + 5x = (3 + 5)x = 8x\), et \(4x + 7 + 2x - 3 = 6x + 4\). En revanche, une somme comme **\(3x + 2\) ne se réduit pas davantage**.

Le calcul littéral permet de **démontrer une propriété générale** (vraie pour *tous* les nombres, là où des essais au tableur ou par blocs ne donnent qu'une **conjecture**), tandis qu'**un seul contre-exemple** suffit pour **réfuter** une affirmation fausse.

Enfin, la lettre peut jouer le statut d'**inconnue** dans une **équation élémentaire**, que l'on résout en 5ème par **opération inverse** :

\[
x + b = c \implies x = c - b \qquad \text{et} \qquad ax = c \implies x = \frac{c}{a} \quad (a \neq 0)
\]

La solution d'une équation \(ax = c\) s'exprime toujours sous sa **forme exacte** (entier, décimal ou **fraction exacte** comme \(3x = 7 \implies x = \frac{7}{3}\)).

---

## Définitions clés

- **Expression littérale** : calcul contenant une ou plusieurs lettres représentant des nombres variables.
- **Substitution** : remplacement d'une lettre par une valeur numérique donnée dans une expression littérale pour en calculer le résultat.
- **Égalité (membres de gauche et de droite)** : écriture de la forme \(A = B\) affirmant que deux expressions ont la même valeur ; elle peut être vraie pour certaines valeurs de la variable, pour toutes (identité) ou pour aucune.
- **Développer / Factoriser / Réduire** : **développer** transforme un produit en somme ou différence (\(k(a + b) = ka + kb\)) ; **factoriser** transforme une somme ou différence en produit ; **réduire** regroupe les termes semblables (\(ax + bx = (a + b)x\)).
- **Conjecture, démonstration et contre-exemple** : une **conjecture** est une affirmation supposée vraie d'après des essais (ex. au tableur) ; une **démonstration littérale** la prouve pour toutes les valeurs ; un **contre-exemple** est une valeur unique prouvant qu'une affirmation générale est fausse.
- **Équation et solution** : égalité comportant une **inconnue** (souvent notée \(x\)) ; une **solution** est une valeur de l'inconnue qui rend l'égalité vraie.

---

## Méthodes et exercices-types résolus

### Exercice-type 1 — Produire une formule sur une suite de motifs et substituer

> **Énoncé** : *On construit une ligne de carrés accolés avec des allumettes : l'étape \(1\) utilise \(4\) allumettes, l'étape \(2\) utilise \(7\) allumettes, l'étape \(3\) utilise \(10\) allumettes. 1. Exprimer le nombre d'allumettes nécessaires à l'étape \(n\) en fonction de \(n\). 2. Combien d'allumettes faut-il pour l'étape \(25\) ?*

1. **Repérer la régularité** : on part d'\(1\) allumette verticale à gauche, puis chaque nouveau carré ajoute \(3\) allumettes (haut, droite, bas) :
   - Étape \(1\) : \(1 + 3 \times 1 = 4\) ; étape \(2\) : \(1 + 3 \times 2 = 7\) ; étape \(3\) : \(1 + 3 \times 3 = 10\).
   - Pour l'étape \(n\) : **\(3n + 1\)** allumettes (on peut aussi trouver \(4 + 3(n - 1) = 4 + 3n - 3 = 3n + 1\)).
2. **Calcul par substitution pour \(n = 25\)** :
   - On rétablit le signe \(\times\) : \(3 \times 25 + 1 = 75 + 1 = 76\).
3. **Phrase-réponse** : il faut **\(3n + 1\)** allumettes à l'étape \(n\), soit **\(76\) allumettes** à l'étape \(25\).

### Exercice-type 2 — Tester une égalité puis démontrer ou réfuter une propriété

> **Énoncé** : *1. L'égalité \(5x - 3 = 2x + 9\) est-elle vraie pour \(x = 2\), puis pour \(x = 4\) ? 2. Léo affirme : « Pour tout nombre \(x\), \(3(x + 2) + 2x\) est égal à \(5x + 6\) ». A-t-il raison ? 3. Mia affirme : « Pour tout nombre \(x\), \(2x + 3 = 5x\) ». A-t-elle raison ?*

1. **Test de l'égalité \(5x - 3 = 2x + 9\)** (toujours calculer séparément les deux membres) :
   - Pour \(x = 2\) : membre de gauche \(= 5 \times 2 - 3 = 7\) ; membre de droite \(= 2 \times 2 + 9 = 13\). Comme \(7 \neq 13\), l'égalité est **fausse** pour \(x = 2\).
   - Pour \(x = 4\) : membre de gauche \(= 5 \times 4 - 3 = 17\) ; membre de droite \(= 2 \times 4 + 9 = 17\). Comme \(17 = 17\), l'égalité est **vraie** pour \(x = 4\).
2. **Démonstration générale pour Léo** (par développement et réduction) :

   \[
   3(x + 2) + 2x = 3x + 6 + 2x = (3 + 2)x + 6 = 5x + 6
   \]

   L'égalité est démontrée pour **tout** nombre \(x\) : Léo a **raison**.
3. **Réfutation par contre-exemple pour Mia** : pour \(x = 2\), \(2 \times 2 + 3 = 7\) alors que \(5 \times 2 = 10\) (\(7 \neq 10\)). Ce seul contre-exemple prouve que Mia a **tort**.

### Exercice-type 3 — Modéliser et résoudre des équations élémentaires \(x + b = c\) et \(ax = c\)

> **Énoncé** : *Résoudre les équations : 1. \(x + 14 = 31\) ; 2. \(7x = 25\). 3. Un rectangle de largeur \(6\,\text{cm}\) a une aire de \(21\,\text{cm}^2\). Quelle est sa longueur \(L\) ?*

1. **Équation \(x + 14 = 31\)** (opération inverse de l'addition : soustraction) :
   - \(x = 31 - 14 = 17\). Vérification : \(17 + 14 = 31\).
2. **Équation \(7x = 25\)** (opération inverse de la multiplication : division) :

   \[
   x = \frac{25}{7}
   \]

   *(On laisse la valeur exacte sous forme fractionnaire car \(25 \div 7\) n'est pas un décimal exact.)*
3. **Modélisation du rectangle** : l'aire vaut \(6 \times L = 21\), soit l'équation \(6L = 21\).
   - \(L = \frac{21}{6} = \frac{7}{2} = 3{,}5\). Vérification : \(6 \times 3{,}5 = 21\).
   - La longueur du rectangle mesure **\(3{,}5\,\text{cm}\)**.

---

## Schémas et repères

### Tableau des conventions d'écriture simplifiée en calcul littéral

| Écriture développée | Écriture simplifiée | Règle appliquée |
| :--- | :---: | :--- |
| \(3 \times x\) ou \(x \times 3\) | \(3x\) | Le nombre se place devant la lettre ; \(\times\) supprimé |
| \(1 \times x\) | \(x\) | Le facteur \(1\) disparaît devant une lettre |
| \(0 \times x\) | \(0\) | Multiplier par \(0\) donne toujours \(0\) |
| \(x \times x\) | \(x^2\) | Produit de \(2\) facteurs égaux à \(x\) |
| \(5 \times (x + 2)\) | \(5(x + 2)\) | \(\times\) supprimé devant une parenthèse |
| \(3 \times 5\) | \(3 \times 5 = 15\) | On ne supprime **jamais** \(\times\) entre deux chiffres |

### Tableau de résolution des équations élémentaires de 5ème

| Type d'équation | Opération inverse | Solution exacte | Exemple résolu |
| :--- | :--- | :---: | :--- |
| \(x + b = c\) | Soustraire \(b\) | \(x = c - b\) | \(x + 8 = 15 \implies x = 15 - 8 = 7\) |
| \(ax = c\) (\(a \neq 0\)) | Diviser par \(a\) | \(x = \frac{c}{a}\) | \(3x = 11 \implies x = \frac{11}{3}\) |

---

## Pièges fréquents au contrôle

- **Remplacer \(3x\) par \(35\) lorsque \(x = 5\)** : \(3x\) signifie \(3 \times x\) (et jamais « le chiffre \(3\) collé au chiffre \(5\) »). Pour \(x = 5\), \(3x = 3 \times 5 = 15\) !
- **Réduire une somme qui ne peut pas se réduire** : **\(3x + 2 \neq 5x\)** ! On ne peut pas additionner des termes en \(x\) avec des nombres sans \(x\) (pour \(x = 1\), \(3x + 2 = 5\), mais pour \(x = 2\), \(3x + 2 = 8 \neq 5 \times 2 = 10\)).
- **Confondre \(x + x\) et \(x \times x\)** : \(x + x = 2x\) (somme de deux termes), alors que \(x \times x = x^2\) (produit de deux facteurs).
- **Écrire le signe « \(=\) » dès la première ligne lors d'un test d'égalité** : pour tester si \(4x + 1 = 2x + 9\) est vraie pour \(x = 3\), n'écrivez **jamais** \(4 \times 3 + 1 = 2 \times 3 + 9\) avant de savoir si c'est vrai ! Calculez le membre de gauche **puis** le membre de droite séparément.
- **Oublier de distribuer au second terme** : \(4(x + 3) = 4x + 12\) (et non \(4x + 3\)).
- **Croire que quelques exemples numériques démontrent une propriété générale** : vérifier une formule au tableur sur \(10\) valeurs permet seulement d'émettre une **conjecture** ; seule une **démonstration littérale** prouve qu'elle est vraie pour *tous* les nombres.
- **Remplacer une solution fractionnaire exacte par un arrondi** : pour \(3x = 7\), la solution exacte est \(x = \frac{7}{3}\) (et non \(2{,}33\), qui n'est qu'une valeur approchée car \(3 \times 2{,}33 = 6{,}99 \neq 7\)).
