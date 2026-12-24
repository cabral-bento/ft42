# Python : fonctions

## ce que c'est

Une fonction est un bloc nommé qui reçoit des valeurs et en renvoie une. En
Python c'est aussi une **valeur** : elle peut être rangée dans une variable,
passée à une autre fonction et renvoyée par une — et c'est ce qui la distingue
d'une fonction en C.

## comment on l'écrit

    def soma(a, b):
        return a + b

    def saudar(nome, saudacao="ola"):      argumento por omissão
        return f"{saudacao}, {nome}"

    def total(*numeros):                   quantos quiseres, num tuplo
        return sum(numeros)

    def configurar(**opcoes):              pares nome=valor, num dicionário
        return opcoes

    # annotations : ce qu'elle reçoit et ce qu'elle renvoie
    def divide(a: int, b: int) -> tuple[int, int]:
        return a // b, a % b

    q, r = divide(7, 2)                    desempacota os dois

    lambda x: x * 2                        função sem nome, de uma expressão

## comment ça marche

**Sans `return`, elle renvoie `None`.** Ce n'est pas une erreur : c'est la
valeur « il n'y a pas de valeur ». Une fonction qui devrait renvoyer quelque
chose et qui n'a pas de `return` sur un chemin renvoie `None` par ce chemin, et
l'erreur apparaît plus tard et ailleurs.

**Les arguments sont passés par référence à l'objet.** Avec un nombre ou un
texte — immuables — rien de ce que fait la fonction ne se voit dehors. Avec une
liste ou un dictionnaire, la fonction touche l'original. La règle qui évite les
surprises : soit la fonction **change** ce qu'elle reçoit et ne renvoie rien,
soit elle **renvoie** quelque chose de neuf sans toucher à ce qu'elle a reçu.

**La valeur par défaut est évaluée une fois.** À la définition, pas à chaque
appel. C'est pourquoi `def f(lista=[])` est le piège classique : la même liste
est partagée par tous les appels, et elle grandit. Ce qu'on écrit, c'est
`def f(lista=None)` et, dans le corps, `if lista is None: lista = []`.

**`*args` ramasse les arguments restants dans un tuple ; `**kwargs` ramasse les
nommés dans un dictionnaire.** Et à l'appel, les mêmes symboles font l'inverse :
`f(*lista)` étale la liste sur les paramètres, `f(**dicionario)` étale les
paires.

**Les arguments peuvent se passer par nom.** `saudar(nome="ana")` est plus clair
que `saudar("ana")` quand il y en a trois ou quatre. Un `*` seul dans la liste
des paramètres force tout ce qui suit à être passé par nom.

**Une fonction est un objet.** `f` est la fonction ; `f()` est l'appeler. Passer
`f` sans les parenthèses est ce qui rend possibles `sorted(dados, key=len)` et
les décorateurs.

**Une fonction définie dans une autre voit les variables du dehors.** C'est une
*closure*, et c'est ce qui fait marcher un décorateur. Pour **changer** une
variable du dehors il faut le dire : `nonlocal` pour la fonction englobante,
`global` pour le module. Avoir besoin de `global` est presque toujours le signe
que la fonction devrait renvoyer la valeur au lieu de la ranger à côté.

**La première ligne peut être une description.** Une *docstring* entre triples
guillemets vit dans `funcao.__doc__` et c'est ce que `help()` montre. Ce n'est
pas un commentaire : c'est de la documentation que le programme emporte avec lui.

**Les annotations disent les types.** Dans `def divide(a: int, b: int) -> tuple[int, int]`,
`a: int` est le type du paramètre et ce qui suit `->` est celui du résultat ; une
fonction qui ne renvoie rien écrit `-> None`. Elles servent au lecteur et à `mypy` :
Python ne les vérifie pas quand le programme tourne.

Avec une valeur par défaut, le type vient avant le `=` : `saudacao: str = "ola"`.
Dans `*numeros: int`, `int` est le type de **chaque** argument. `list[int] | None`
veut dire « une liste d'entiers ou `None` ».

## exemples

    >>> def divide(a, b):
    ...     return a // b, a % b
    >>> q, r = divide(7, 2)
    >>> q, r
    (3, 1)

Le piège de l'argument mutable, et la correction :

    def mal(item, lista=[]):        # a MESMA lista em todas as chamadas
        lista.append(item)
        return lista

    def bem(item, lista=None):
        if lista is None:
            lista = []
        lista.append(item)
        return lista

Autant d'arguments qu'on veut, et étaler une liste :

    >>> def total(*numeros):
    ...     return sum(numeros)
    >>> total(1, 2, 3)
    6
    >>> total(*[1, 2, 3])
    6

Une fonction qui reçoit une autre fonction :

    def aplicar(funcao, dados):
        return [funcao(x) for x in dados]

    >>> aplicar(abs, [-1, 2, -3])
    [1, 2, 3]

Une closure, c'est-à-dire une fonction avec mémoire :

    def contador():
        total = 0
        def incrementar():
            nonlocal total
            total += 1
            return total
        return incrementar

    >>> c = contador()
    >>> c(), c(), c()
    (1, 2, 3)

Un décorateur, c'est-à-dire une fonction qui en emballe une autre :

    def duplicado(funcao):
        def embrulho(*args, **kwargs):
            return funcao(*args, **kwargs) * 2
        return embrulho

    @duplicado
    def cinco():
        return 5

    >>> cinco()
    10

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `def f(lista=[])` | la liste est partagée entre les appels | `def f(lista=None)` |
| oublier le `return` | la fonction renvoie `None` | un `return` sur **tous** les chemins |
| `sorted(d, key=len())` | `TypeError` : on a appelé la fonction | `key=len`, sans parenthèses |
| `f` quand on voulait `f()` | on garde la fonction, pas le résultat | `f()` |
| `global` pour renvoyer une valeur | état caché, difficile à tester | `return` |
| `def f(a, b=1, c)` | `SyntaxError` | les valeurs par défaut à la fin |
| une fonction qui change **et** renvoie | l'appelant ne sait jamais lequel est lequel | en choisir une des deux |

## voir aussi

- **Python : compréhensions et fonctions anonymes** — quand un `lambda` suffit
- **Python : listes, dictionnaires et ensembles** — pourquoi changer l'argument se voit
- **Python : types, nombres et vérité** — le `None` et le `is None`
- **les fonctions en C** — le prototype, le type de retour et le passage par valeur
- **les pointeurs de fonction** — passer un nom ici, toute une déclaration là-bas
