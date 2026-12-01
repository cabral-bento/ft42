# Python : modules et bibliothèque standard

## ce que c'est

Un module est un fichier `.py`. L'importer l'exécute une fois et donne accès à
ce qu'il définit. La bibliothèque standard, ce sont les modules livrés avec
Python — et la raison pour laquelle on n'a presque jamais besoin d'installer
quoi que ce soit.

## comment on l'écrit

    import math                    o módulo todo
    math.sqrt(9)

    from math import sqrt          um nome só
    sqrt(9)

    import collections as c        com outro nome
    c.Counter("aba")

    if __name__ == "__main__":     só corre quando é o programa principal
        main()

    python3 -m modulo              correr um módulo como programa

## comment ça marche

**Importer exécute le fichier, une fois.** À la première importation le module
est exécuté de haut en bas ; ensuite il vient du cache (`sys.modules`). C'est
pourquoi un `print` en haut d'un module n'apparaît qu'une fois — et pourquoi du
code à effets au niveau du module est une mauvaise idée.

**Le `__name__` dit comment le fichier a été appelé.** Lancé directement
(`python3 x.py`), il vaut `"__main__"` ; importé, il vaut `"x"`. Le
`if __name__ == "__main__":` est ce qui rend un fichier utile des deux façons :
une bibliothèque qu'on importe et un programme qu'on lance.

**Ce qu'on importe est un nom, pas une copie.** `from m import f` te donne la
même fonction ; la changer d'un côté se voit de l'autre.

**L'ordre de recherche est `sys.path` :** le dossier du script d'abord, puis
ceux du système. Un fichier à toi appelé `json.py` devient le module `json` — et
le programme casse à des endroits qui n'ont rien à voir.

**Un import circulaire casse ou donne un demi-module.** Si `a` importe `b` et
`b` importe `a`, l'un des deux reçoit l'autre en pleine initialisation. La sortie
est de déplacer le commun dans un troisième module.

**La bibliothèque standard est énorme, et voici les modules qu'on utilise
vraiment :**

| module | pour |
|---|---|
| `sys` | `argv`, `stdin`, `stdout`, `stderr`, `exit` |
| `os` | environnement, processus, opérations fichiers bas niveau |
| `pathlib` | les chemins, comme objets |
| `math` | `sqrt`, `floor`, `ceil`, `pi`, `inf` |
| `random` | l'aléatoire — avec `seed` pour le rendre répétable |
| `collections` | `Counter`, `defaultdict`, `deque`, `namedtuple` |
| `itertools` | `chain`, `combinations`, `product`, `groupby` |
| `re` | les expressions régulières |
| `json` / `csv` | les formats de données |
| `datetime` / `time` | dates et horloges |
| `argparse` | les arguments de la ligne de commande, avec l'aide offerte |
| `subprocess` | lancer d'autres programmes |
| `unittest` | les tests, sans rien installer |

**Le `Counter` est le dictionnaire de comptage déjà écrit.**
`Counter(palavras)` compte tout en une ligne, et `.most_common(3)` donne les
trois plus fréquents, triés.

**Le `defaultdict` crée la valeur manquante.** `defaultdict(list)` supprime le
`if chave not in d: d[chave] = []` de tous les regroupements.

**Une expression régulière est un langage dans le langage.** `re.search`
trouve, `re.findall` trouve tout, `re.sub` remplace. On l'écrit avec `r"..."`
pour que les barres ne soient pas interprétées deux fois.

## exemples

Un fichier qui sert de bibliothèque et de programme :

    def dobro(n):
        return n * 2

    if __name__ == "__main__":
        print(dobro(21))

Compter sans écrire la boucle :

    >>> from collections import Counter
    >>> Counter("abracadabra").most_common(2)
    [('a', 5), ('b', 2)]

Regrouper sans le `if` de la première fois :

    >>> from collections import defaultdict
    >>> por_letra = defaultdict(list)
    >>> for nome in ["ana", "bo", "ava"]:
    ...     por_letra[nome[0]].append(nome)
    >>> dict(por_letra)
    {'a': ['ana', 'ava'], 'b': ['bo']}

De l'aléatoire répétable, ce dont un test a besoin :

    >>> import random
    >>> random.seed(42)
    >>> random.randint(1, 100)
    82

Combiner et enchaîner :

    >>> from itertools import combinations, chain
    >>> list(combinations("abc", 2))
    [('a', 'b'), ('a', 'c'), ('b', 'c')]
    >>> list(chain([1, 2], [3]))
    [1, 2, 3]

Les expressions régulières, le minimum utile :

    >>> import re
    >>> re.findall(r"\d+", "tem 3 gatos e 12 caes")
    ['3', '12']
    >>> re.sub(r"\s+", " ", "muito    espaco")
    'muito espaco'
    >>> bool(re.fullmatch(r"[a-z]+@[a-z]+\.[a-z]{2,}", "ana@exemplo.pt"))
    True

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| un fichier à toi appelé `json.py` | cache le module du système | un autre nom |
| du code libre en haut d'un module | s'exécute à l'import | dans le `if __name__` |
| `from m import *` | remplit l'espace de noms sans qu'on sache de quoi | des noms explicites |
| `import a` dans `b` et `import b` dans `a` | `ImportError` à mi-chemin | un troisième module |
| `random` sans `seed` dans un test | le test échoue de temps en temps | `random.seed(n)` |
| `re.match` en croyant chercher | il ne matche qu'au **début** | `re.search` |
| `re` pour découper un CSV | une regex qui grandit sans fin | le module `csv` |

## voir aussi

- **Python : fichiers et chemins** — le `pathlib`, le `json` et le `csv`
- **Python : tests automatiques** — le `unittest`, qui est aussi un module
- **Python : environnements virtuels et paquets** — quoi faire quand ça ne vient **pas** d'origine
- **Python : compréhensions** — l'alternative à la moitié d'`itertools`
- **les expressions régulières** — le même langage, dans `grep -E` et `sed`
