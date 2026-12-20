# Python : classes et objets

## ce que c'est

Une classe réunit des données et les opérations qui leur appartiennent. C'est la
`struct` du C avec les fonctions dedans — et avec l'avantage que `print`, `==`
et `len` peuvent savoir quoi en faire.

## comment on l'écrit

    class Ponto:
        def __init__(self, x, y):      o construtor
            self.x = x                 atributos de instância
            self.y = y

        def distancia(self):           método: o self vem sempre primeiro
            return (self.x ** 2 + self.y ** 2) ** 0.5

        def __str__(self):             o que o print mostra
            return f"({self.x}, {self.y})"

        def __repr__(self):            o que o interpretador mostra
            return f"Ponto({self.x}, {self.y})"

        def __eq__(self, outro):       o que o == compara
            return (self.x, self.y) == (outro.x, outro.y)

    p = Ponto(1, 2)
    p.x                                ler um atributo
    p.distancia()                       chamar um método

    class Circulo(Ponto):              herança
        def __init__(self, x, y, raio):
            super().__init__(x, y)     chama o construtor de cima
            self.raio = raio

    from dataclasses import dataclass
    @dataclass
    class Par:                         __init__, __repr__ e __eq__ de graça
        a: int
        b: int = 0

## comment ça marche

**Le `self` est explicite.** C'est le premier paramètre de chaque méthode et
c'est l'objet sur lequel la méthode a été appelée. `p.distancia()` est du sucre
pour `Ponto.distancia(p)` — et c'est pourquoi le `self` apparaît dans la
définition et pas dans l'appel. L'oublier donne `TypeError: takes 0 positional
arguments but 1 was given`, le message le plus déroutant de Python pour un
débutant.

**Les attributs se créent en écrivant dedans.** `self.x = x` dans `__init__`
crée l'attribut. Il n'y a pas de déclaration, et rien n'empêche une méthode d'en
créer un autre plus tard — ce qui est pratique, et explique aussi qu'une classe
mal écrite finisse avec des objets qui n'ont pas les mêmes attributs.

**Les méthodes à double soulignement des deux côtés sont le contrat du
langage.** `__str__` pour le `print`, `__repr__` pour l'interpréteur et pour les
listes, `__eq__` pour le `==`, `__len__` pour le `len`, `__iter__` pour le
`for`. On ne les appelle pas à la main : on les définit et le langage les
utilise.

**`__str__` est pour qui lit ; `__repr__` est pour qui programme.** Le `print`
utilise le premier et, s'il n'y en a pas, retombe sur le second. Une liste
d'objets utilise **toujours** le `__repr__`, et c'est pourquoi `print([p])`
montre `[Ponto(1, 2)]` et `print(p)` montre `(1, 2)`.

**Sans `__eq__`, le `==` compare l'identité.** Deux objets avec les mêmes
valeurs sont différents jusqu'à ce qu'on dise le contraire — l'inverse de ce qui
se passe avec les listes et les tuples.

**L'héritage sert au « est un ».** Un `Circulo` est un `Ponto`. Quand la
relation est « a un » — une voiture **a** un moteur — on utilise la
composition : un attribut qui contient l'autre objet. Les hiérarchies profondes
sont la façon la plus rapide de rendre un programme illisible.

**`super()` appelle la version du dessus.** Dans `__init__`, c'est obligatoire
si la classe du dessus a un état à initialiser. L'oublier donne des objets à
moitié construits, et l'erreur apparaît dans une autre méthode.

**`@property` transforme une méthode en attribut en lecture seule.** Elle sert à
ce qui est calculé mais se lit comme une valeur : `circulo.area` au lieu de
`circulo.area()`.

**`@dataclass` écrit le `__init__`, le `__repr__` et le `__eq__` pour toi.**
Pour une classe qui est surtout des données, c'est moins de code et moins
d'endroits où se tromper.

## exemples

    >>> class Ponto:
    ...     def __init__(self, x, y):
    ...         self.x, self.y = x, y
    ...     def __str__(self):
    ...         return f"({self.x}, {self.y})"
    ...     def __eq__(self, outro):
    ...         return (self.x, self.y) == (outro.x, outro.y)
    >>> p = Ponto(1, 2)
    >>> print(p)
    (1, 2)
    >>> p == Ponto(1, 2)
    True

Une classe qui se mesure et se parcourt :

    class Turma:
        def __init__(self, alunos):
            self.alunos = alunos

        def __len__(self):
            return len(self.alunos)

        def __iter__(self):
            return iter(self.alunos)

    >>> t = Turma(["ana", "bo"])
    >>> len(t)
    2
    >>> for aluno in t:
    ...     print(aluno)

Un attribut calculé :

    class Rectangulo:
        def __init__(self, largura, altura):
            self.largura = largura
            self.altura = altura

        @property
        def area(self):
            return self.largura * self.altura

    >>> Rectangulo(3, 4).area
    12

L'héritage, avec `super` :

    class Animal:
        def __init__(self, nome):
            self.nome = nome

        def fala(self):
            return "..."

    class Cao(Animal):
        def fala(self):
            return "woof"

    >>> [a.fala() for a in [Animal("x"), Cao("rex")]]
    ['...', 'woof']

Une dataclass, c'est-à-dire la `struct` avec tout de fait :

    from dataclasses import dataclass

    @dataclass
    class Nota:
        aluno: str
        valor: int = 0

    >>> Nota("ana", 15)
    Nota(aluno='ana', valor=15)
    >>> Nota("ana", 15) == Nota("ana", 15)
    True

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `def metodo():` sans `self` | `TypeError` à l'appel | `def metodo(self):` |
| `x = 0` dans le corps de la classe, mutable | partagé par **toutes** les instances | `self.x = 0` dans `__init__` |
| oublier le `super().__init__()` | objet à moitié construit | toujours l'appeler |
| `print(objecto)` sans `__str__` | `<__main__.Ponto object at 0x7f...>` | définir `__str__` |
| `a == b` sans `__eq__` | `False` avec les mêmes valeurs | définir `__eq__` |
| `circulo.area()` avec `@property` | `TypeError: 'int' object is not callable` | `circulo.area` |
| l'héritage pour réutiliser du code | une hiérarchie que personne ne suit | la composition |

## voir aussi

- **Python : fonctions** — le `self`, les arguments et les valeurs par défaut
- **Python : exceptions** — sa propre exception, qui est une classe
- **Python : listes, dictionnaires et ensembles** — ce que `__len__` et `__iter__` imitent
- **struct** — la même idée en C, sans les fonctions dedans
- **C++ : classes** — là où ça revient, avec `public`, `private` et destructeurs
