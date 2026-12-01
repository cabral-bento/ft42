# Python : listes, dictionnaires et ensembles

## ce que c'est

Les quatre collections qui résolvent presque tout : **liste** (ordonnée,
mutable), **tuple** (ordonné, immuable), **dictionnaire** (paires clé-valeur) et
**ensemble** (sans ordre et sans doublons).

## comment on l'écrit

    [1, 2, 3]              list    ordenada, mutável
    (1, 2, 3)              tuple   ordenada, imutável
    {"a": 1, "b": 2}       dict    chave -> valor
    {1, 2, 3}              set     sem repetidos, sem ordem

    lista[0]               primeiro
    lista[-1]              último
    lista[1:3]             do 1 ao 2 (o fim não entra)
    lista[::-1]            ao contrário
    len(lista)             quantos
    x in lista             pertence?

## comment ça marche

**Une liste est un tableau de références qui grandit.** Le `append` est bon
marché, le `insert(0, x)` est cher (il pousse tout), et `x in lista` parcourt
toute la liste — pour une appartenance rapide on prend un ensemble ou un
dictionnaire.

**Les indices négatifs comptent depuis la fin.** `lista[-1]` est le dernier et
`lista[-2]` l'avant-dernier. En C ce serait `lista[len - 1]`, et `lista[-1]`
serait la mémoire de quelqu'un d'autre.

**Les tranches ne débordent jamais.** `lista[1:3]` donne une **nouvelle** liste
avec les éléments 1 et 2 — la fin est exclue, comme dans `range`. Et
`lista[5:99]` sur une liste de trois éléments donne `[]` au lieu d'une erreur.
Mais `lista[99]` lève **bien** `IndexError` : la tranche pardonne, l'indice non.

**Le tuple est la même chose sans changements.** On l'utilise pour ce qui ne
doit pas changer, et pour renvoyer plusieurs valeurs : `return x, y` renvoie un
tuple, et l'appelant écrit `a, b = f()`. C'est le dépaquetage, et c'est lui qui
fait que `a, b = b, a` échange deux variables en une ligne, sans variable
temporaire.

**Un dictionnaire est une table de hachage.** Chercher par clé est immédiat,
quelle que soit la taille — c'est la structure qui transforme une boucle de
recherche en une ligne. Les clés doivent être immuables (texte, nombre, tuple) ;
une liste ne peut pas être une clé. Depuis Python 3.7 l'ordre d'insertion est
conservé.

**`d[chave]` lève `KeyError` ; `d.get(chave, omissão)` non.** C'est la
différence entre « ça doit y être » et « si ce n'est pas là, je prends ça », et
mal choisir est l'erreur la plus fréquente avec les dictionnaires.

**Un ensemble n'a ni doublons ni ordre.** `set(lista)` est la façon la plus
courte de supprimer les doublons — et elle perd l'ordre. Les opérations sont
celles des mathématiques : `a | b` union, `a & b` intersection, `a - b`
différence.

**Affecter ne copie pas.** `b = a` donne un autre nom à la **même** liste :
toucher `b` change `a`. Pour copier, `a[:]` ou `list(a)` ; pour copier des
listes dans des listes, `copy.deepcopy`. C'est comme deux pointeurs C vers le
même bloc — sauf qu'ici aucun `*` ne te prévient.

## exemples

    >>> nomes = ["ana", "bo", "cid"]
    >>> nomes[0], nomes[-1]
    ('ana', 'cid')
    >>> nomes[1:]
    ['bo', 'cid']
    >>> nomes[::-1]
    ['cid', 'bo', 'ana']

Trier sans abîmer l'original, et trier en l'abîmant :

    >>> sorted(nomes)          # devolve uma lista nova
    ['ana', 'bo', 'cid']
    >>> nomes.sort()           # muda a lista e devolve None
    >>> nomes
    ['ana', 'bo', 'cid']

Compter les occurrences avec un dictionnaire :

    contagem = {}
    for palavra in texto.split():
        contagem[palavra] = contagem.get(palavra, 0) + 1

Parcourir un dictionnaire par valeur, la plus grande d'abord :

    for chave, valor in sorted(contagem.items(), key=lambda par: -par[1]):
        print(chave, valor)

Supprimer les doublons, avec et sans l'ordre :

    >>> list(set([3, 1, 3, 2]))        # rápido, ordem perdida
    [1, 2, 3]
    >>> dict.fromkeys([3, 1, 3, 2])    # ordem preservada
    {3: None, 1: None, 2: None}

L'aliasing, l'erreur qui ne lève aucune erreur :

    >>> a = [1, 2]
    >>> b = a
    >>> b.append(3)
    >>> a
    [1, 2, 3]

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `lista = lista.sort()` | `lista` devient `None` | `lista.sort()` seul, ou `sorted(lista)` |
| `lista.append([1, 2])` pour en joindre deux | met la liste **dedans** | `lista.extend([1, 2])` |
| `b = a` puis toucher `b` | `a` change aussi | `b = a[:]` |
| `d["x"]` sans savoir si ça existe | `KeyError` | `d.get("x", 0)` |
| `for x in lista: lista.remove(x)` | saute des éléments | construire une nouvelle liste |
| `{}` en attendant un ensemble vide | c'est un **dictionnaire** vide | `set()` |
| `lista[len(lista)]` | `IndexError` | `lista[-1]` |

## voir aussi

- **Python : types, nombres et vérité** — pourquoi `if lista:` veut dire « non vide »
- **Python : compréhensions** — la façon courte de construire listes et dictionnaires
- **Python : contrôle** — parcourir avec `for`, `enumerate` et `zip`
- **les tableaux en C** — le même indice, sans le filet
- **listes chaînées** — ce qu'un dictionnaire utilise dessous en cas de collision
