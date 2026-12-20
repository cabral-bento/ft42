# Python: módulos e biblioteca padrão

## o que é

Um módulo é um ficheiro `.py`. Importá-lo corre-o uma vez e dá acesso ao que ele
define. A biblioteca padrão são os módulos que já vêm instalados — e são a razão
pela qual quase nunca é preciso instalar nada.

## como se escreve

    import math                    o módulo todo
    math.sqrt(9)

    from math import sqrt          um nome só
    sqrt(9)

    import collections as c        com outro nome
    c.Counter("aba")

    if __name__ == "__main__":     só corre quando é o programa principal
        main()

    python3 -m modulo              correr um módulo como programa

## como funciona

**Importar corre o ficheiro, uma vez.** Na primeira importação, o módulo é
executado de cima a baixo; nas seguintes, vem da cache (`sys.modules`). É por
isso que um `print` no topo de um módulo aparece uma vez só — e é por isso que
código com efeitos ao nível do módulo é má ideia.

**O `__name__` diz como o ficheiro foi chamado.** Corrido directamente
(`python3 x.py`), vale `\"__main__\"`; importado, vale `\"x\"`. O
`if __name__ == \"__main__\":` é o que torna um ficheiro útil das duas formas: uma
biblioteca que se importa e um programa que corre.

**O que se importa é um nome, não uma cópia.** `from m import f` dá-te a mesma
função; mudá-la num sítio vê-se no outro.

**A ordem de procura é `sys.path`:** a pasta do script primeiro, depois as do
sistema. Um ficheiro teu chamado `json.py` passa a ser o módulo `json` — e o
programa rebenta em sítios que não têm nada a ver.

**Um `import` circular rebenta ou dá meio módulo.** Se `a` importa `b` e `b`
importa `a`, um dos dois recebe o outro a meio da inicialização. A saída é mover
o que é comum para um terceiro módulo.

**A biblioteca padrão é enorme, e estes são os módulos que se usam a sério:**

| módulo | para |
|---|---|
| `sys` | `argv`, `stdin`, `stdout`, `stderr`, `exit` |
| `os` | ambiente, processos, operações de ficheiros de baixo nível |
| `pathlib` | caminhos, como objectos |
| `math` | `sqrt`, `floor`, `ceil`, `pi`, `inf` |
| `random` | aleatórios — com `seed` para serem repetíveis |
| `collections` | `Counter`, `defaultdict`, `deque`, `namedtuple` |
| `itertools` | `chain`, `combinations`, `product`, `groupby` |
| `re` | expressões regulares |
| `json` / `csv` | formatos de dados |
| `datetime` / `time` | datas e relógios |
| `argparse` | argumentos de linha de comandos, com `--ajuda` de graça |
| `subprocess` | correr outros programas |
| `unittest` | testes, sem instalar nada |

**O `Counter` é o dicionário de contagem já feito.** `Counter(palavras)` conta
tudo numa linha, e `.most_common(3)` dá os três mais frequentes, ordenados.

**O `defaultdict` cria o valor em falta.** `defaultdict(list)` dispensa o
`if chave not in d: d[chave] = []` de todos os agrupamentos.

**Uma expressão regular é uma linguagem dentro da linguagem.** `re.search` acha,
`re.findall` acha todos, `re.sub` substitui. Escreve-se com `r\"...\"` para as
barras não serem interpretadas duas vezes.

## exemplos

Um ficheiro que serve de biblioteca e de programa:

    def dobro(n):
        return n * 2

    if __name__ == "__main__":
        print(dobro(21))

Contar sem escrever o ciclo:

    >>> from collections import Counter
    >>> Counter("abracadabra").most_common(2)
    [('a', 5), ('b', 2)]

Agrupar sem o `if` da primeira vez:

    >>> from collections import defaultdict
    >>> por_letra = defaultdict(list)
    >>> for nome in ["ana", "bo", "ava"]:
    ...     por_letra[nome[0]].append(nome)
    >>> dict(por_letra)
    {'a': ['ana', 'ava'], 'b': ['bo']}

Aleatórios repetíveis, que é o que um teste precisa:

    >>> import random
    >>> random.seed(42)
    >>> random.randint(1, 100)
    82

Combinar e encadear:

    >>> from itertools import combinations, chain
    >>> list(combinations("abc", 2))
    [('a', 'b'), ('a', 'c'), ('b', 'c')]
    >>> list(chain([1, 2], [3]))
    [1, 2, 3]

Expressões regulares, o mínimo útil:

    >>> import re
    >>> re.findall(r"\d+", "tem 3 gatos e 12 caes")
    ['3', '12']
    >>> re.sub(r"\s+", " ", "muito    espaco")
    'muito espaco'
    >>> bool(re.fullmatch(r"[a-z]+@[a-z]+\.[a-z]{2,}", "ana@exemplo.pt"))
    True

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| um ficheiro teu chamado `json.py` | esconde o módulo do sistema | outro nome |
| código solto no topo de um módulo | corre ao importar | dentro do `if __name__` |
| `from m import *` | enche o espaço de nomes, sem se saber com o quê | nomes explícitos |
| `import a` em `b` e `import b` em `a` | `ImportError` a meio | um terceiro módulo |
| `random` sem `seed` num teste | o teste falha de vez em quando | `random.seed(n)` |
| `re.match` à espera de procurar | só casa no **início** | `re.search` |
| `re` para partir um CSV | regex a crescer sem fim | o módulo `csv` |

## ver também

- **Python: ficheiros e caminhos** — o `pathlib`, o `json` e o `csv`
- **Python: testes automáticos** — o `unittest`, que também é um módulo
- **Python: ambientes virtuais e pacotes** — o que fazer quando **não** vem de origem
- **Python: compreensões** — a alternativa a metade do `itertools`
- **expressões regulares** — a mesma linguagem, no `grep -E` e no `sed`
