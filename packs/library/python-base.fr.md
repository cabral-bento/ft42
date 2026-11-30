# Python : syntaxe et structures de données

## Ce qui disparaît quand tu viens du C

    print("salut")

Il n'y a pas de `#include`, pas de `main`, pas de compilation, pas de
point-virgule, pas d'accolades et pas de déclaration de types. Le fichier est le
programme :

    python3 salut.py

Ça ne veut pas dire que Python soit du « C plus facile ». Ça veut dire qu'il
échange du contrôle contre de la vitesse d'écriture, et les deux ont leur place.

## L'indentation est la syntaxe

    if n > 0:
        print("positif")
        print("encore dans le if")
    print("dehors")

Là où le C utilise des accolades, Python utilise le **retrait**. Ce n'est pas une
convention : c'est la grammaire. Un retrait faux est une erreur de syntaxe ou,
pire, un programme qui fait autre chose.

Utilise quatre espaces. Ne mélange jamais tabulations et espaces dans le même
fichier — en Python 3 c'est une erreur.

## Les types existent, mais ne se déclarent pas

    n = 42          int
    x = 3.14        float
    s = "salut"     str
    b = True        bool
    rien = None     NoneType

La variable n'a pas de type ; la **valeur** en a un. `n = 42` puis `n = "salut"`
est légal, et c'est une source de bugs que le C n'a pas.

L'`int` de Python ne déborde pas : il n'y a pas d'`INT_MAX`. Un entier grandit
jusqu'à épuiser la mémoire. C'est une vraie différence avec le C, et une bonne.

## Les quatre structures

| structure | s'écrit | est |
|---|---|---|
| liste | `[1, 2, 3]` | ordonnée, modifiable |
| tuple | `(1, 2, 3)` | ordonné, **non** modifiable |
| dictionnaire | `{"a": 1}` | clé → valeur |
| ensemble | `{1, 2, 3}` | sans doublons, sans ordre |

La liste est ce qui en C serait un tableau dynamique qui gère la mémoire pour toi.
Le dictionnaire est une table de hachage, et c'est la structure la plus utilisée
du langage.

## Le découpage, qui n'existe pas en C

    s = "abcdef"
    s[0]        'a'
    s[-1]       'f'       ← depuis la fin
    s[1:3]      'bc'      ← de 1 à 3, sans inclure le 3
    s[:3]       'abc'
    s[2:]       'cdef'
    s[::-1]     'fedcba'  ← à l'envers

Ça marche sur les listes, les tuples et les chaînes. `sys.argv[1:]` — les
arguments sans le nom du programme — est le découpage que tu utiliseras le plus.

Un indice hors des limites lève `IndexError` ; un **découpage** hors des limites
renvoie ce qu'il y a. `"ab"[5:]` vaut `""`, pas une erreur.

## Les chaînes ne se modifient pas

    s = "salut"
    s[0] = "S"      TypeError

Comme un `char *s = "salut"` en C, mais avec une erreur claire au lieu d'un
segfault. Pour la changer, on en construit une autre : `"S" + s[1:]`.

## Parcourir

    for item in liste:
        print(item)

    for i, item in enumerate(liste):
        print(i, item)

    for cle in dictionnaire:
        print(cle, dictionnaire[cle])

Le `for` de Python est le `for each` — il parcourt les éléments, pas les indices.
Quand tu as besoin de l'indice, l'`enumerate` te donne les deux.

Itérer un dictionnaire donne les **clés**, pas les paires. C'est la confusion la
plus courante.

## Ce qu'il n'y a pas

**Il n'y a pas de `++`.** On écrit `n += 1`.

**Il n'y a pas de `switch`** jusqu'au 3.10, qui a amené le `match`. Une suite de
`if` ou un dictionnaire de fonctions fait l'affaire.

**Il n'y a pas de pointeurs.** Mais les listes et les dictionnaires se passent
par **référence** : une fonction qui fait `liste.append(1)` modifie la liste de
l'appelant. Les nombres et les chaînes non, parce qu'ils ne se modifient pas.
