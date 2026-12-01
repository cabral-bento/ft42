# Python : conditions et boucles

## ce que c'est

Les deux décisions de tout programme : **si** faire quelque chose (`if`) et
**combien de fois** le faire (`for`, `while`). En Python le bloc est défini par
l'indentation, pas par des accolades — ce que le compilateur C ne vérifie jamais
est ici la syntaxe elle-même.

## comment on l'écrit

    if condicao:
        ...
    elif outra:
        ...
    else:
        ...

    for item in colecao:        # percorre os elementos
        ...

    for i in range(5):          # 0 1 2 3 4
        ...

    for i in range(2, 10, 3):   # 2 5 8   (início, fim, passo)
        ...

    while condicao:
        ...

    break        sai do ciclo
    continue     salta para a próxima volta
    else:        no fim de um for/while: corre se NÃO houve break

## comment ça marche

**Le `for` parcourt les éléments, pas les indices.** `for palavra in lista:` te
donne les mots. Quand il te faut l'indice **et** la valeur, `enumerate` ; quand
il te faut deux collections à la fois, `zip`. Le `for i in range(len(x))`
existe mais ce n'est presque jamais ce qu'on veut : c'est la marque de celui qui
écrit du C en Python.

**`range(fim)` n'inclut pas la fin.** `range(5)` donne 0 à 4 — cinq valeurs,
soit la taille de la chose. C'est la convention des tranches, et c'est pourquoi
`range(len(lista))` couvre exactement la liste.

**`range` ne construit pas la liste.** `range(10 ** 9)` est instantané et ne
coûte pas de mémoire : il génère les nombres au fur et à mesure. Pour voir la
liste, `list(range(5))`.

**Il n'y a pas de `do...while`.** On l'écrit avec `while True:` et un `break` à
la fin quand la condition tombe. Plus long à écrire, plus facile à lire.

**Il n'y a pas de `switch`.** On enchaîne des `elif`, ou on utilise un
dictionnaire d'actions. Le `match` existe depuis la 3.10, mais il sert aux
motifs, pas à remplacer le `switch` du C.

**Le `else` d'une boucle est la partie que personne ne connaît.** Il s'exécute
quand la boucle s'est terminée **sans** `break`. C'est la réponse exacte à
« j'ai cherché et je n'ai pas trouvé », sans variable drapeau.

**Le `and`/`or` fait des courts-circuits**, et c'est ce qui rend
`if lista and lista[0] == 1:` sûr — avec une liste vide, le second test ne
s'exécute jamais.

**L'indentation est le bloc.** Quatre espaces, toujours, et mélanger
tabulations et espaces donne `TabError`. En C une ligne mal indentée est une
erreur de lecture humaine ; ici c'est une erreur de programme — ce qui, en
pratique, est plus sûr.

## exemples

    >>> for i, nome in enumerate(["ana", "bo"]):
    ...     print(i, nome)
    0 ana
    1 bo

    >>> for nome, idade in zip(["ana", "bo"], [30, 25]):
    ...     print(nome, idade)
    ana 30
    bo 25

Chercher et savoir qu'on n'a pas trouvé, sans drapeau :

    for n in numeros:
        if n < 0:
            print("tem negativo")
            break
    else:
        print("todos positivos")

Lire jusqu'à une sentinelle, le `do...while` qui n'existe pas :

    while True:
        linha = input()
        if linha == "fim":
            break
        print(linha)

Deux questions sur une collection entière :

    >>> any(n < 0 for n in [1, -2, 3])
    True
    >>> all(n < 0 for n in [1, -2, 3])
    False

Une matrice, par lignes et par colonnes :

    for linha in matriz:
        for valor in linha:
            print(valor, end=" ")
        print()

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `for i in range(len(l)): print(l[i])` | ça marche, mais c'est du C déguisé | `for item in l:` |
| `while x < 10:` sans toucher au `x` | boucle infinie | incrémenter dans la boucle |
| `for x in lista: lista.remove(x)` | saute des éléments | itérer une copie, `lista[:]` |
| `if x = 1:` | `SyntaxError` | `if x == 1:` |
| `range(1, 10)` en attendant le 10 | s'arrête à 9 | `range(1, 11)` |
| indenter avec tabulations et espaces | `TabError` | quatre espaces, toujours |
| `if lista[0] and lista:` | `IndexError` sur une liste vide | échanger les deux tests |

## voir aussi

- **Python : listes, dictionnaires et ensembles** — ce que les boucles parcourent
- **Python : compréhensions** — la boucle qui construit une liste, en une ligne
- **Python : types, nombres et vérité** — ce qui est faux dans un `if`
- **les boucles en C** — la même chose avec les indices à la main
- **les conditions en C** — et le `switch` qui n'existe pas ici
