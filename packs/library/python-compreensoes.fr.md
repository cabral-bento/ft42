# Python : compréhensions et fonctions anonymes

## ce que c'est

Une compréhension est une boucle qui **construit** une collection, écrite en une
seule expression. Elle dit ce qu'on veut à la fin, au lieu de décrire les étapes
pour y arriver.

## comment on l'écrit

    [f(x) for x in dados]                  lista
    [f(x) for x in dados if cond(x)]       lista, filtrada
    {k: v for k, v in pares}               dicionário
    {f(x) for x in dados}                  conjunto
    (f(x) for x in dados)                  gerador: não constrói nada

    [a if cond else b for x in dados]      escolha dentro da compreensão
    [f(x) for linha in m for x in linha]   dois ciclos, de fora para dentro

    lambda x: x * 2                        função sem nome, de uma expressão
    sorted(dados, key=lambda p: p[1])      ordenar por um campo
    sum(x * x for x in dados)              gerador como argumento

## comment ça marche

**On la lit du milieu vers l'extérieur.** `[int(x) for x in linha.split()]` veut
dire « pour chaque `x` dans ce que `split` a donné, mets `int(x)` dans la
liste ». La partie écrite en premier — le `int(x)` — est celle qu'on lit en
second.

**Le `if` filtre ; le `if/else` choisit.** `[x for x in d if x > 0]` laisse
tomber des éléments. `[x if x > 0 else 0 for x in d]` les garde tous et en
échange certains. Ils occupent des places différentes dans l'expression et font
des choses différentes : les confondre est l'erreur la plus fréquente.

**Deux boucles s'écrivent dans l'ordre où elles s'emboîteraient.**
`[x for linha in m for x in linha]` a le `for linha` dehors et le `for x`
dedans — le même ordre que deux `for` normaux, sur une ligne.

**Avec des parenthèses au lieu de crochets, rien n'est construit.**
`(x * x for x in d)` est un **générateur** : il produit une valeur à la fois, à
mesure qu'on la demande. Pour `sum`, `any`, `all`, `max` et un `for`, c'est ce
qu'on veut — ça économise toute la liste intermédiaire. Pour parcourir deux
fois, ça ne sert pas : un générateur s'épuise.

**Le `lambda` est une fonction d'une seule expression, sans nom.** Il existe
pour le `key=` du `sorted`, pour `map`/`filter` et pour presque rien d'autre.
S'il lui faut un `if`, une variable ou deux lignes, on écrit un `def` — qui a un
nom et qui apparaît dans les traces d'erreur.

**Le `key=` trie selon une valeur dérivée.** `sorted(nomes, key=len)` trie par
longueur ; `sorted(pares, key=lambda p: p[1])` par la deuxième colonne ; et un
tuple trie selon plusieurs critères d'un coup : `key=lambda p: (-p[1], p[0])`
veut dire « par compte, le plus grand d'abord, et par nom en cas d'égalité ».

**Une compréhension ne remplace pas toutes les boucles.** Si le corps a deux
instructions, s'il y a un `break`, ou si ce qui compte est l'effet et non le
résultat, la boucle normale est plus claire. Emboîter trois compréhensions, c'est
écrire du code que même son auteur ne relira pas la semaine suivante.

## exemples

    >>> numeros = [1, -2, 3, -4]
    >>> [x * 2 for x in numeros]
    [2, -4, 6, -8]
    >>> [x for x in numeros if x > 0]
    [1, 3]
    >>> [x if x > 0 else 0 for x in numeros]
    [1, 0, 3, 0]

Convertir une ligne de nombres, la première chose qu'on fait à une entrée :

    numeros = [int(x) for x in input().split()]

Un dictionnaire à partir de deux listes, et un dictionnaire inversé :

    >>> dict(zip(["a", "b"], [1, 2]))
    {'a': 1, 'b': 2}
    >>> precos = {"pao": 1, "leite": 2}
    >>> {valor: chave for chave, valor in precos.items()}
    {1: 'pao', 2: 'leite'}

Une vraie matrice, et pourquoi la forme courte est fausse :

    >>> [[0] * 3 for _ in range(2)]       # duas listas independentes
    [[0, 0, 0], [0, 0, 0]]
    >>> m = [[0] * 3] * 2                 # a MESMA lista, duas vezes
    >>> m[0][0] = 9
    >>> m
    [[9, 0, 0], [9, 0, 0]]

Transposer, avec `zip` et le dépaquetage :

    >>> list(zip(*[[1, 2, 3], [4, 5, 6]]))
    [(1, 4), (2, 5), (3, 6)]

Sommer sans construire la liste du milieu :

    >>> sum(x * x for x in range(1000000))
    333332833333500000

Trier par compte, le plus grand d'abord, et par nom en cas d'égalité :

    for palavra, quantas in sorted(contagem.items(), key=lambda p: (-p[1], p[0])):
        print(palavra, quantas)

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `[x for x in d if x > 0 else 0]` | `SyntaxError` | `[x if x > 0 else 0 for x in d]` |
| `[[0] * 3] * 2` | deux références à la même ligne | `[[0] * 3 for _ in range(2)]` |
| `g = (x for x in d)` parcouru deux fois | la deuxième fois ne donne rien | `list(...)`, si c'est pour répéter |
| `[print(x) for x in d]` | ça marche, et ça laisse une liste de `None` | un `for` normal |
| `sorted(d, key=lambda p: p[1])` sur une liste de nombres | `TypeError` | `sorted(d)` |
| un `lambda` avec trois lignes de logique | illisible, sans nom dans l'erreur | un `def` |
| `[f(x) for x in d]` juste pour l'effet | construit la liste pour rien | un `for` normal |

## voir aussi

- **Python : listes, dictionnaires et ensembles** — ce qu'une compréhension construit
- **Python : conditions et boucles** — la forme longue de la même chose
- **Python : fonctions** — quand le `lambda` doit devenir un `def`
- **Python : itérateurs et générateurs** — ce que le `(...)` renvoie, dessous
