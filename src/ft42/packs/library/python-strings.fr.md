# Python : texte et formatage

## ce que c'est

Une `str` est une séquence **immuable** de caractères. Tout ce qui semble
changer un texte renvoie un texte neuf — et c'est la différence qui piège le
plus ceux qui viennent du C, où un `char *` se modifie sur place.

## comment on l'écrit

    "ola"  'ola'           as duas aspas valem o mesmo
    """três
    linhas"""              texto com mudanças de linha dentro

    f"{nome} tem {idade}"  f-string: a expressão vai dentro das chaves
    f"{x:.2f}"             duas casas decimais
    f"{x:5d}"              inteiro alinhado à direita em 5 colunas
    f"{s:<10}"             texto alinhado à esquerda em 10 colunas
    f"{n:,}"               1234567 -> 1,234,567

    s.upper()  s.lower()  s.strip()  s.replace(a, b)
    s.split(",")  ",".join(lista)
    s.find("x")   -> índice, ou -1
    s.startswith("ab")  s.endswith(".c")
    s[0]  s[-1]  s[1:3]  s[::-1]
    len(s)  "x" in s

## comment ça marche

**Le texte ne change pas.** `s.upper()` renvoie un autre texte ; le `s` reste
identique. Il n'y a pas de `s[0] = "A"` — ça lève `TypeError`. Pour changer un
caractère, on construit un texte neuf : `"A" + s[1:]`.

Ça paraît du gaspillage et c'est une protection : un texte peut être clé de
dictionnaire et être partagé par la moitié du programme sans que personne ait à
le copier par précaution.

**Le `+` colle, le `join` assemble.** Coller dans une boucle (`s += x`) crée un
texte neuf à chaque tour, et mille tours font mille textes. Le `join` parcourt
la liste une fois et alloue une fois : `"".join(partes)`.

**Le `split()` sans argument est spécial.** Il coupe sur n'importe quelle suite
d'espaces, tabulations et retours à la ligne, et ignore ceux des extrémités :
`"  a  b "` donne `['a', 'b']`. Avec un argument (`split(",")`) il coupe
exactement sur ce séparateur, et `"a,,b".split(",")` donne `['a', '', 'b']` — le
champ vide compte.

**Le `strip()` n'enlève pas que des espaces.** `strip(".,")` enlève n'importe
lequel de ces caractères aux deux extrémités, tant qu'il y en a. Ce n'est pas un
`replace` : il ne touche que les bords.

**Le `find` renvoie `-1` ; le `index` lève `ValueError`.** La différence est
« ça peut ne pas y être » contre « ça doit y être », la même qu'entre `get` et
`[]` sur les dictionnaires.

**Les f-strings sont la façon actuelle.** Le vieux `%` (`"%d" % n`) et le
`.format()` marchent encore, mais la f-string met l'expression là où on la lit.
Et ce qui suit les deux-points est le même mini-langage que `printf` : `:.2f`,
`:5d`, `:<10`, `:>10`, `:^10`, `:08.3f`.

**Un caractère est un texte de longueur 1.** Il n'y a pas de type `char`.
`s[0]` renvoie une `str`, et pour le nombre on utilise `ord()`.

**`len()` compte des caractères, pas des octets.** `len("ção")` vaut 3, et
`len("ção".encode())` vaut 5 — parce qu'en UTF-8 le `ç` et le `ã` prennent deux
octets chacun. En C, `strlen` compte des octets et un `ç` compte deux fois.

## exemples

    >>> nome, idade = "ana", 30
    >>> f"{nome} tem {idade}"
    'ana tem 30'
    >>> f"{nome:>8}|"
    '     ana|'
    >>> f"{3.14159:.2f}"
    '3.14'

Couper et assembler, c'est la moitié du travail sur le texte :

    >>> "a,b,c".split(",")
    ['a', 'b', 'c']
    >>> "-".join(["a", "b", "c"])
    'a-b-c'
    >>> " ola  mundo ".split()
    ['ola', 'mundo']

Nettoyer une ligne lue dans un fichier :

    linha = linha.strip()            # tira a mudança de linha e os espaços
    campos = [c.strip() for c in linha.split(",")]

Chercher sans tout casser :

    >>> "ficheiro.c".find(".")
    8
    >>> "ficheiro.c".find("z")
    -1
    >>> "ficheiro.c".endswith(".c")
    True

Construire du texte dans une boucle, de la bonne façon :

    partes = []
    for linha in linhas:
        partes.append(linha.upper())
    resultado = "\n".join(partes)

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `s[0] = "A"` | `TypeError` | `s = "A" + s[1:]` |
| `s.upper()` en attendant que `s` change | le `s` reste pareil | `s = s.upper()` |
| `s += x` dans une grande boucle | lent, beaucoup d'allocations | `"".join(partes)` |
| `s.strip(".c")` pour enlever l'extension | enlève des **lettres**, pas le suffixe | `s[:-2]`, ou `removesuffix(".c")` |
| `"a,,b".split(",")` en attendant 2 champs | en donne 3, dont un vide | filtrer les vides |
| `s.index("z")` sans garantie | `ValueError` | `s.find("z")` et tester `-1` |
| `print("c:\novo")` | le `\n` est un retour à la ligne | `r"c:\novo"` |
| `str(lista)` pour afficher une liste | montre les guillemets et les virgules | `" ".join(lista)` |

## voir aussi

- **Python : types, nombres et vérité** — les conversions et le `:.2f`
- **Python : listes, dictionnaires et ensembles** — ce que `split` renvoie
- **Python : compréhensions** — transformer chaque mot en une ligne
- **les chaînes en C** — le `'\0'`, le `strlen`, et pourquoi tout ça fait mal
- **ft_printf** — le même mini-langage de formatage, écrit à la main
