# Python: classes and objects

## what it is

A class puts together data and the operations that belong to it. It is C's
`struct` with the functions inside — and with the advantage that `print`, `==`
and `len` can know what to do with it.

## how you write it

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

## how it works

**`self` is explicit.** It is the first parameter of every method and it is the
object the method was called on. `p.distancia()` is sugar for
`Ponto.distancia(p)` — which is why `self` appears in the definition and not in
the call. Forgetting it gives `TypeError: takes 0 positional arguments but 1 was
given`, Python's most confusing message for beginners.

**Attributes are created by writing to them.** `self.x = x` in `__init__`
creates the attribute. There is no declaration, and nothing stops a method from
creating another one later — which is handy, and is also why a badly written
class ends up with objects that have different attributes from each other.

**The methods with double underscores on both sides are the language's
contract.** `__str__` for `print`, `__repr__` for the interpreter and for lists,
`__eq__` for `==`, `__len__` for `len`, `__iter__` for `for`. You do not call
them by hand: you define them and the language uses them.

**`__str__` is for the reader; `__repr__` is for the programmer.** `print` uses
the first and, if there is none, falls back to the second. A list of objects
**always** uses `__repr__`, which is why `print([p])` shows `[Ponto(1, 2)]` and
`print(p)` shows `(1, 2)`.

**Without `__eq__`, `==` compares identity.** Two objects with the same values
are different until you say otherwise — the opposite of what happens with lists
and tuples.

**Inheritance is for "is a".** A `Circulo` is a `Ponto`. When the relationship
is "has a" — a car **has** an engine — you use composition: an attribute holding
the other object. Deep inheritance hierarchies are the fastest way to make a
program hard to follow.

**`super()` calls the version above.** In `__init__` it is mandatory if the
class above has state to initialise. Forgetting it gives half-built objects, and
the error shows up in another method.

**`@property` turns a method into a read-only attribute.** It is for what is
computed but reads like a value: `circulo.area` instead of `circulo.area()`.

**`@dataclass` writes `__init__`, `__repr__` and `__eq__` for you.** For a class
that is mostly data, it is less code and fewer places to get wrong.

## examples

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

A class that can be measured and walked:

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

A computed attribute:

    class Rectangulo:
        def __init__(self, largura, altura):
            self.largura = largura
            self.altura = altura

        @property
        def area(self):
            return self.largura * self.altura

    >>> Rectangulo(3, 4).area
    12

Inheritance, with `super`:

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

A dataclass, which is the `struct` with everything done:

    from dataclasses import dataclass

    @dataclass
    class Nota:
        aluno: str
        valor: int = 0

    >>> Nota("ana", 15)
    Nota(aluno='ana', valor=15)
    >>> Nota("ana", 15) == Nota("ana", 15)
    True

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `def metodo():` with no `self` | `TypeError` when calling | `def metodo(self):` |
| `x = 0` in the class body, mutable | shared by **every** instance | `self.x = 0` in `__init__` |
| forgetting `super().__init__()` | half-built object | always call it |
| `print(objecto)` with no `__str__` | `<__main__.Ponto object at 0x7f...>` | define `__str__` |
| `a == b` with no `__eq__` | `False` with the same values | define `__eq__` |
| `circulo.area()` with `@property` | `TypeError: 'int' object is not callable` | `circulo.area` |
| inheritance to reuse code | a hierarchy nobody follows | composition |

## see also

- **Python: functions** — `self`, the arguments and the default values
- **Python: exceptions** — your own exception, which is a class
- **Python: lists, dictionaries and sets** — what `__len__` and `__iter__` imitate
- **struct** — the same idea in C, without the functions inside
- **C++: classes** — where this comes back, with `public`, `private` and destructors
