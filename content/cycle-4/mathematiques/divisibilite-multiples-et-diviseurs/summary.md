## L'essentiel à retenir

Effectuer la **division euclidienne** d'un entier naturel \(a\) (le **dividende**) par un entier naturel non nul \(b\) (le **diviseur**), c'est trouver deux entiers uniques — le **quotient entier** \(q\) et le **reste** \(r\) — vérifiant **deux conditions indissociables** :

\[
a = b \times q + r \qquad \text{avec} \qquad 0 \le r < b
\]

La condition **\(r < b\)** (le reste est toujours **strictement inférieur** au diviseur) est essentielle : par exemple, l'égalité \(25 = 4 \times 5 + 5\) est arithmétiquement vraie, mais elle **ne traduit pas** la division euclidienne de \(25\) par \(4\) car \(5 \ge 4\) ; la division euclidienne correcte est \(25 = 4 \times 6 + 1\) (\(q = 6\), \(r = 1 < 4\)). On réinvestit aussi les tables de multiplication pour **factoriser** rapidement un entier (ex. \(21 = 3 \times 7\), \(56 = 7 \times 8\)).

Dans un **problème de partage ou de groupement**, il faut toujours interpréter concrètement \(q\) et \(r\) selon la question posée :
- **Combien de groupes pleins ?** → réponse : **\(q\)** (les \(r\) éléments restants ne suffisent pas pour former un groupe complet).
- **Combien de boîtes, de bus ou de tables au minimum pour tout ranger/transporter ?** → dès que \(r \neq 0\), il faut ajouter une unité pour loger les \(r\) éléments restants, donc **\(q + 1\)**.
- **Combien en manque-t-il pour compléter le dernier groupe ?** → il manque **\(b - r\)** éléments.

Lorsque le **reste de la division euclidienne est nul** (\(r = 0\), c'est-à-dire \(a = b \times q\)), quatre formulations sont strictement équivalentes :
- **\(a\) est un multiple de \(b\)** ;
- **\(a\) est divisible par \(b\)** ;
- **\(b\) est un diviseur de \(a\)** ;
- **\(b\) divise \(a\)**.

Pour dresser la **liste complète des diviseurs** d'un petit entier (par exemple \(36\)) sans en oublier, on teste les entiers à partir de \(1\) et on relève les **paires de diviseurs** (\(1 \times 36\), \(2 \times 18\), \(3 \times 12\), \(4 \times 9\), \(6 \times 6\)) jusqu'à ce que les facteurs se croisent.

Les **critères de divisibilité** permettent de tester sans poser la division si un entier est divisible par :
- **\(2\)** : son chiffre des unités est pair (\(0, 2, 4, 6\) ou \(8\)) ;
- **\(5\)** : son chiffre des unités est \(0\) ou \(5\) ;
- **\(10\)** : son chiffre des unités est \(0\) ;
- **\(3\)** : la **somme de ses chiffres** est un multiple de \(3\) ;
- **\(9\)** : la **somme de ses chiffres** est un multiple de \(9\).

Enfin, un **algorithme simple pas à pas** (au **tableur** ou par blocs sans conditionnelle) permet de vérifier une division euclidienne : si \(a\) est en `A2`, \(b\) en `B2` et le quotient entier \(q\) en `C2` (`=QUOTIENT(A2;B2)`), le reste s'obtient par la formule **`=A2-B2*C2`** (ou `=MOD(A2;B2)`). Si le résultat affiché est **`0`**, alors \(a\) est divisible par \(b\).

---

## Définitions clés

- **Division euclidienne** : opération associant à deux entiers \(a\) (dividende) et \(b \neq 0\) (diviseur) l'unique couple d'entiers \((q\,;\,r)\) tel que \(a = b \times q + r\) et \(0 \le r < b\).
- **Dividende, diviseur, quotient, reste** : dans \(17 = 5 \times 3 + 2\), \(17\) est le **dividende**, \(5\) le **diviseur**, \(3\) le **quotient entier** et \(2\) le **reste**.
- **Multiple** : un entier \(a\) est un **multiple** d'un entier \(b\) s'il existe un entier \(k\) tel que \(a = b \times k\) (ainsi \(0\) est multiple de tout entier non nul, et tout entier est multiple de \(1\) et de lui-même).
- **Diviseur** : un entier non nul \(b\) est un **diviseur** d'un entier \(a\) si le reste de la division euclidienne de \(a\) par \(b\) est égal à \(0\) (ainsi \(1\) divise tout entier, mais \(0\) ne divise aucun nombre car la division par \(0\) est impossible).
- **Critère de divisibilité** : règle rapide portant sur les chiffres d'un entier (dernier chiffre ou somme des chiffres) permettant de savoir sans poser la division s'il est divisible par \(2\), \(3\), \(5\), \(9\) ou \(10\).
- **Algorithme de calcul numérique** : suite finie et ordonnée d'instructions (sur tableur ou par blocs) calculant un résultat à partir de données d'entrée, par exemple le reste \(r = a - b \times q\).

---

## Méthodes et exercices-types résolus

### Exercice-type 1 — Résoudre un problème de partage et de groupement (bus, boîtes, manquants)

> **Énoncé** : *Un collège organise une sortie pour \(148\) élèves. Chaque car dispose de \(35\) places. 1. Combien de cars faut-il réserver au minimum ? 2. Combien de places resteront libres dans le dernier car ?*

1. **Poser la division euclidienne** de \(148\) par \(35\) :
   - \(35 \times 4 = 140\) et \(148 - 140 = 8\), avec \(0 \le 8 < 35\).
   - Égalité fondamentale :

   \[
   148 = 35 \times 4 + 8 \qquad (0 \le 8 < 35)
   \]

2. **Interpréter le quotient et le reste** :
   - \(4\) cars pleins transportent \(140\) élèves, mais il reste \(8\) élèves à transporter. Il faut donc \(q + 1 = 4 + 1 = 5\) cars au minimum.
   - Dans le \(5^{\text{e}}\) car qui contient \(8\) élèves, le nombre de places libres vaut \(b - r = 35 - 8 = 27\).
3. **Phrase-réponse** : il faut réserver au minimum **\(5\) cars**, et il restera **\(27\) places libres** dans le dernier car.

### Exercice-type 2 — Lister tous les diviseurs d'un entier par paires

> **Énoncé** : *Déterminer la liste complète des diviseurs de \(48\).*

1. **Tester les entiers successifs à partir de \(1\)** en associant chaque diviseur trouvé à son partenaire (quotient) :
   - \(48 = 1 \times 48\)
   - \(48 = 2 \times 24\) (car \(48\) est pair)
   - \(48 = 3 \times 16\) (car \(4 + 8 = 12\), multiple de \(3\))
   - \(48 = 4 \times 12\)
   - \(5\) ne divise pas \(48\) (ne finit ni par \(0\) ni par \(5\))
   - \(48 = 6 \times 8\)
   - \(7\) ne divise pas \(48\) (\(7 \times 7 = 49 > 48\) : on s'arrête car on a déjà atteint \(8\)).
2. **Rédiger la liste dans l'ordre croissant** : les \(10\) diviseurs de \(48\) sont **\(1, 2, 3, 4, 6, 8, 12, 16, 24\) et \(48\)**.

### Exercice-type 3 — Appliquer les critères de divisibilité et vérifier au tableur

> **Énoncé** : *1. Le nombre \(4\,725\) est-il divisible par \(2\), \(3\), \(5\), \(9\) et \(10\) ? Justifier chaque réponse. 2. Quelle formule saisir en `D2` d'un tableur si `A2` contient \(4\,725\), `B2` contient \(9\) et `C2` contient le quotient entier \(525\), afin de vérifier la divisibilité ?*

1. **Critères sur le chiffre des unités** (ici \(5\)) :
   - **Par \(2\)** : non, car \(5\) n'est pas pair.
   - **Par \(5\)** : oui, car son chiffre des unités est \(5\).
   - **Par \(10\)** : non, car son chiffre des unités n'est pas \(0\).
2. **Critères sur la somme des chiffres** : \(4 + 7 + 2 + 5 = 18\).
   - **Par \(9\)** : oui, car \(18 = 9 \times 2\) est un multiple de \(9\).
   - **Par \(3\)** : oui, car \(18 = 3 \times 6\) est un multiple de \(3\) (tout multiple de \(9\) est automatiquement multiple de \(3\)).
3. **Vérification au tableur** : en `D2`, on saisit **`=A2-B2*C2`**. Le tableur affiche \(4\,725 - 9 \times 525 = 0\), ce qui confirme un reste nul et donc la divisibilité par \(9\).

---

## Schémas et repères

### Tableau récapitulatif des critères de divisibilité (5ème)

| Diviseur | Critère à vérifier | Exemple divisible | Contre-exemple |
| :---: | :--- | :--- | :--- |
| **\(2\)** | Chiffre des unités égal à \(0, 2, 4, 6\) ou \(8\) | \(346\) (finit par \(6\)) | \(345\) (impair) |
| **\(5\)** | Chiffre des unités égal à \(0\) ou \(5\) | \(785\) et \(780\) | \(782\) |
| **\(10\)** | Chiffre des unités égal à \(0\) | \(1\,240\) | \(1\,245\) |
| **\(3\)** | Somme des chiffres multiple de \(3\) | \(516\) (\(5+1+6 = 12\)) | \(517\) (\(5+1+7 = 13\)) |
| **\(9\)** | Somme des chiffres multiple de \(9\) | \(657\) (\(6+5+7 = 18\)) | \(516\) (\(12\) non multiple de \(9\)) |

### Illustration — Représentation visuelle de la division euclidienne \(17 = 5 \times 3 + 2\)

![Schéma représentant 17 jetons bleus répartis en 3 colonnes complètes de 5 jetons et 2 jetons restants dans la quatrième colonne](assets/c4-maths-divisibilite-multiples-et-diviseurs--partage-euclidien.webp)

Sur cette figure, les **\(17\) jetons** (dividende \(a = 17\)) sont regroupés par paquets de **\(5\)** (diviseur \(b = 5\)) : on forme **\(3\) colonnes complètes** (quotient \(q = 3\)) et il reste **\(2\) jetons** isolés (reste \(r = 2 < 5\)), ce qui illustre directement l'égalité \(17 = 5 \times 3 + 2\). Pour former une \(4^{\text{e}}\) colonne complète, il manque \(b - r = 5 - 2 = 3\) jetons.

---

## Pièges fréquents au contrôle

- **Oublier la condition \(r < b\)** : écrire \(31 = 6 \times 4 + 7\) ne donne **pas** la division euclidienne de \(31\) par \(6\) car le reste \(7\) est supérieur ou égal au diviseur \(6\) (la bonne écriture est \(31 = 6 \times 5 + 1\)).
- **Confondre « multiple » et « diviseur »** : dans \(24 = 6 \times 4\), \(24\) est un **multiple** de \(6\) (plus grand ou égal, sauf \(0\)), tandis que \(6\) est un **diviseur** de \(24\) (plus petit ou égal). Dire que « \(6\) est un multiple de \(24\) » est faux !
- **Croire qu'un nombre divisible par \(3\) est divisible par \(9\)** : c'est l'inverse ! Tout multiple de \(9\) est multiple de \(3\), mais \(12\), \(15\) ou \(21\) sont divisibles par \(3\) sans être divisibles par \(9\).
- **Regarder uniquement le dernier chiffre pour tester la divisibilité par \(3\) ou \(9\)** : \(13\) et \(19\) se terminent par \(3\) et \(9\) mais ne sont divisibles ni par \(3\) ni par \(9\) ; il faut toujours faire la **somme de tous les chiffres**.
- **Répondre \(q\) au lieu de \(q + 1\) dans un problème de cars ou de boîtes** : si \(148 = 35 \times 4 + 8\), réserver seulement \(4\) cars laisserait \(8\) élèves sur le trottoir ! Relisez toujours la question pour savoir si l'on cherche les paquets **complets** (\(q\)) ou les contenants **nécessaires** (\(q + 1\)).
- **Oublier \(1\) et le nombre lui-même dans la liste des diviseurs** : tout entier \(n \ge 1\) admet toujours au moins \(1\) et \(n\) parmi ses diviseurs (ex. \(1\) et \(24\) pour \(24\)).
