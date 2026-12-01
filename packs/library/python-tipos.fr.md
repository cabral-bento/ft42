# Python : types, nombres et vérité

## ce que c'est

En Python tout est un objet et chaque objet a un type. Tu ne déclares pas le
type — il vient de la valeur — mais il existe, et c'est lui qui décide ce que
fait chaque opération.

## comment on l'écrit

    42          int      entier, sans limite de taille
    3.14        float    virgule flottante sur 64 bits
    "ola"       str      texte, immuable
    True False  bool     un int en dessous : True == 1
    None        NoneType « il n'y a pas de valeur »

    int("42")     42        texte -> entier
    float("3.5")  3.5       texte -> réel
    str(42)       "42"      n'importe quoi -> texte
    int(3.9)      3         tronque, n'arrondit pas

## comment ça marche

**Le type vient de la valeur, pas d'une déclaration.** `x = 42` fait de `x` un
`int` ; `x = "42"` en fait un `str`. La même variable peut changer de type, et
ce n'est pas une erreur — c'est le langage.

**Ce qui ne se mélange pas lève une erreur, et c'est une qualité.** `"2" + 2`
lève `TypeError` au lieu d'inventer un résultat. En C rien n'avertit quand on
additionne des choses incompatibles ; ici le programme s'arrête et te dit où.

**Il y a deux divisions.** Le `/` donne toujours un `float`, même quand la
division est exacte : `4 / 2` vaut `2.0`. Le `//` donne la division entière,
arrondie **vers le bas** : `7 // 2` vaut `3` et `-7 // 2` vaut `-4`, pas `-3`.
En C, `-7 / 2` vaut `-3` : le C tronque vers zéro et Python arrondit vers le
bas. C'est ce qui piège ceux qui viennent du C.

**Le `%` suit la même règle** et le reste prend donc le signe du diviseur :
`-7 % 2` vaut `1`. En C c'est `-1`.

**Les entiers ne débordent pas.** `2 ** 1000` est un nombre exact de 302
chiffres. Pas de `long long`, pas de limite, pas de comportement indéfini —
seulement de la mémoire.

**Les réels sont binaires, donc ils mentent un peu.** `0.1 + 0.2` donne
`0.30000000000000004`, exactement comme en C : `0.1` n'existe pas en binaire,
comme `1/3` n'existe pas en décimal. On compare avec une marge, jamais avec
`==`.

**La vérité n'est pas seulement `True`.** Dans un `if`, ces valeurs sont
fausses : `False`, `None`, `0`, `0.0`, `""`, `[]`, `{}`, `()`. Tout le reste est
vrai. C'est pourquoi `if liste:` veut dire « si la liste n'est pas vide ».

**`==` compare les valeurs, `is` compare l'identité.** `is` répond « est-ce le
même objet ? ». On l'utilise avec `None` (`if x is None`) et presque avec rien
d'autre.

## exemples

    >>> 7 / 2
    3.5
    >>> 7 // 2
    3
    >>> 7 % 2
    1
    >>> -7 // 2
    -4
    >>> 2 ** 10
    1024
    >>> divmod(7, 2)
    (3, 1)

Formater un réel avec deux décimales, ce qu'on veut presque toujours afficher :

    >>> preco = 2 / 3
    >>> f"{preco:.2f}"
    '0.67'

Convertir ce qui vient de l'extérieur, sans danger :

    texto = input()
    if texto.strip().lstrip("-").isdigit():
        numero = int(texto)
    else:
        print("não é um inteiro")

Les caractères sont des nombres, comme en C :

    >>> ord("A")
    65
    >>> chr(97)
    'a'

Et les bases :

    >>> bin(10), hex(255), oct(8)
    ('0b1010', '0xff', '0o10')
    >>> int("ff", 16)
    255

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `"2" + 2` | `TypeError` | `int("2") + 2` |
| `media = soma / 2` en attendant un entier | on obtient `2.0`, avec le `.0` visible | `soma // 2`, ou un formatage |
| `int("3.5")` | `ValueError` | `int(float("3.5"))` |
| `if 0.1 + 0.2 == 0.3:` | n'entre jamais | `abs(a - b) < 1e-9` |
| `if x == None:` | marche, mais lent et fragile | `if x is None:` |
| `-7 % 2` en attendant `-1` | donne `1` | c'est la règle de Python, pas un bug |
| `5 / 0` | `ZeroDivisionError` | tester le diviseur avant |

## voir aussi

- **Python : syntaxe et structures de données** — où ça s'insère
- **Python : texte et formatage** — les f-strings et les méthodes de `str`
- **les types en C** — la même idée, avec la déclaration en vue
- **entiers et débordement** — pourquoi ça fait mal en C et pas ici
