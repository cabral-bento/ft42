# Python: classes e objectos

## o que é

Uma classe junta dados e as operações que lhes pertencem. É a `struct` do C com
as funções lá dentro — e com a vantagem de o `print`, o `==` e o `len` poderem
saber o que fazer com ela.

## como se escreve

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

## como funciona

**O `self` é explícito.** É o primeiro parâmetro de cada método e é o objecto
onde o método foi chamado. `p.distancia()` é açúcar para
`Ponto.distancia(p)` — e é por isso que o `self` aparece na definição e não na
chamada. Esquecê-lo dá `TypeError: takes 0 positional arguments but 1 was
given`, que é a mensagem mais confusa do Python para quem começa.

**Os atributos criam-se escrevendo neles.** `self.x = x` no `__init__` cria o
atributo. Não há declaração, e nada impede que um método crie outro mais tarde —
o que é prático e é também a razão de uma classe mal escrita ter objectos com
atributos diferentes uns dos outros.

**Os métodos com dois sublinhados de cada lado são o contrato da linguagem.**
`__str__` para o `print`, `__repr__` para o interpretador e para as listas,
`__eq__` para o `==`, `__len__` para o `len`, `__iter__` para o `for`. Não se
chamam à mão: define-se e a linguagem usa.

**`__str__` é para quem lê; `__repr__` é para quem programa.** O `print` usa o
primeiro e, se não houver, cai no segundo. Uma lista de objectos usa **sempre**
o `__repr__`, e é por isso que `print([p])` mostra `[Ponto(1, 2)]` e `print(p)`
mostra `(1, 2)`.

**Sem `__eq__`, o `==` compara identidade.** Dois objectos com os mesmos valores
são diferentes até se dizer o contrário — que é o oposto do que acontece com
listas e tuplos.

**A herança serve para «é um».** Um `Circulo` é um `Ponto`. Quando a relação é
«tem um» — um carro **tem** um motor — usa-se composição: um atributo com o
outro objecto. Hierarquias profundas de herança são a forma mais rápida de
tornar um programa difícil de seguir.

**`super()` chama a versão de cima.** No `__init__`, é obrigatório se a classe
de cima tiver estado para inicializar. Esquecê-lo dá objectos meio
construídos, e o erro aparece noutro método.

**`@property` transforma um método num atributo de leitura.** Serve para o que é
calculado mas se lê como um valor: `circulo.area` em vez de
`circulo.area()`.

**`@dataclass` escreve o `__init__`, o `__repr__` e o `__eq__` por ti.** Para
uma classe que é sobretudo dados, é menos código e menos sítios para errar.

## exemplos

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

Uma classe que se mede e se percorre:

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

Um atributo calculado:

    class Rectangulo:
        def __init__(self, largura, altura):
            self.largura = largura
            self.altura = altura

        @property
        def area(self):
            return self.largura * self.altura

    >>> Rectangulo(3, 4).area
    12

Herança, com `super`:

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

Uma dataclass, que é a `struct` com tudo feito:

    from dataclasses import dataclass

    @dataclass
    class Nota:
        aluno: str
        valor: int = 0

    >>> Nota("ana", 15)
    Nota(aluno='ana', valor=15)
    >>> Nota("ana", 15) == Nota("ana", 15)
    True

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `def metodo():` sem `self` | `TypeError` ao chamar | `def metodo(self):` |
| `x = 0` no corpo da classe, mutável | partilhado por **todas** as instâncias | `self.x = 0` no `__init__` |
| esquecer o `super().__init__()` | objecto meio construído | chamar sempre |
| `print(objecto)` sem `__str__` | `<__main__.Ponto object at 0x7f...>` | definir `__str__` |
| `a == b` sem `__eq__` | `False` com os mesmos valores | definir `__eq__` |
| `circulo.area()` com `@property` | `TypeError: 'int' object is not callable` | `circulo.area` |
| herança para reutilizar código | hierarquia que ninguém segue | composição |

## ver também

- **Python: funções** — o `self`, os argumentos e os valores por omissão
- **Python: excepções** — a excepção própria, que é uma classe
- **Python: listas, dicionários e conjuntos** — o que o `__len__` e o `__iter__` imitam
- **struct** — a mesma ideia em C, sem as funções lá dentro
- **C++: classes** — onde isto volta, com `public`, `private` e destrutores
