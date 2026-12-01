# Python: compreensões e funções anónimas

## o que é

Uma compreensão é um ciclo que **constrói** uma colecção, escrito numa
expressão. Diz o que se quer no fim, em vez de descrever os passos para lá
chegar.

## como se escreve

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

## como funciona

**Lê-se do meio para fora.** `[int(x) for x in linha.split()]` é «para cada `x`
no que o `split` deu, põe `int(x)` na lista». A parte que se escreve primeiro —
o `int(x)` — é a que se lê em segundo.

**O `if` filtra; o `if/else` escolhe.** `[x for x in d if x > 0]` deixa cair
elementos. `[x if x > 0 else 0 for x in d]` mantém todos e troca uns por outros.
São sítios diferentes na expressão e fazem coisas diferentes, e confundi-los é o
erro mais comum.

**Dois ciclos escrevem-se na ordem em que se encaixariam.**
`[x for linha in m for x in linha]` é o `for linha` por fora e o `for x` por
dentro — a mesma ordem de dois `for` normais, numa linha.

**Com parêntesis em vez de rectos, não se constrói nada.** `(x * x for x in d)`
é um **gerador**: produz um valor de cada vez, à medida que alguém pede. Para
`sum`, `any`, `all`, `max` e um `for`, é o que se quer — poupa a lista
intermédia inteira. Para percorrer duas vezes, não serve: um gerador esgota-se.

**O `lambda` é uma função de uma expressão, sem nome.** Existe para o `key=` do
`sorted`, para o `map`/`filter` e para pouco mais. Se precisa de um `if`, de uma
variável ou de duas linhas, escreve-se um `def` — que tem nome e aparece nos
diagnósticos de erro.

**O `key=` ordena por um valor derivado.** `sorted(nomes, key=len)` ordena por
comprimento; `sorted(pares, key=lambda p: p[1])` pela segunda coluna; e um tuplo
ordena por vários critérios de uma vez: `key=lambda p: (-p[1], p[0])` é «pela
contagem, maior primeiro, e por nome em caso de empate».

**Uma compreensão não substitui todos os ciclos.** Se o corpo tem duas
instruções, se há um `break`, ou se o que interessa é o efeito e não o
resultado, o ciclo normal é mais claro. Encaixar três compreensões uma na outra
é escrever código que nem quem o escreveu lê na semana seguinte.

## exemplos

    >>> numeros = [1, -2, 3, -4]
    >>> [x * 2 for x in numeros]
    [2, -4, 6, -8]
    >>> [x for x in numeros if x > 0]
    [1, 3]
    >>> [x if x > 0 else 0 for x in numeros]
    [1, 0, 3, 0]

Converter uma linha de números, que é a primeira coisa que se faz a uma entrada:

    numeros = [int(x) for x in input().split()]

Dicionário a partir de duas listas, e dicionário invertido:

    >>> dict(zip(["a", "b"], [1, 2]))
    {'a': 1, 'b': 2}
    >>> precos = {"pao": 1, "leite": 2}
    >>> {valor: chave for chave, valor in precos.items()}
    {1: 'pao', 2: 'leite'}

Uma matriz de verdade, e porque é que a forma curta está errada:

    >>> [[0] * 3 for _ in range(2)]       # duas listas independentes
    [[0, 0, 0], [0, 0, 0]]
    >>> m = [[0] * 3] * 2                 # a MESMA lista, duas vezes
    >>> m[0][0] = 9
    >>> m
    [[9, 0, 0], [9, 0, 0]]

Transpor, com `zip` e desempacotamento:

    >>> list(zip(*[[1, 2, 3], [4, 5, 6]]))
    [(1, 4), (2, 5), (3, 6)]

Somar sem construir a lista do meio:

    >>> sum(x * x for x in range(1000000))
    333332833333500000

Ordenar por contagem, maior primeiro, e por nome em caso de empate:

    for palavra, quantas in sorted(contagem.items(), key=lambda p: (-p[1], p[0])):
        print(palavra, quantas)

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `[x for x in d if x > 0 else 0]` | `SyntaxError` | `[x if x > 0 else 0 for x in d]` |
| `[[0] * 3] * 2` | duas referências à mesma linha | `[[0] * 3 for _ in range(2)]` |
| `g = (x for x in d)` e percorrer duas vezes | a segunda vez dá nada | `list(...)`, se for para repetir |
| `[print(x) for x in d]` | funciona, e deixa uma lista de `None` | um `for` normal |
| `sorted(d, key=lambda p: p[1])` numa lista de números | `TypeError` | `sorted(d)` |
| `lambda` com três linhas de lógica | ilegível, sem nome no erro | um `def` |
| `[f(x) for x in d]` para só um efeito | constrói a lista por nada | um `for` normal |

## ver também

- **Python: listas, dicionários e conjuntos** — o que uma compreensão constrói
- **Python: condições e ciclos** — a forma longa da mesma coisa
- **Python: funções** — quando o `lambda` tem de ser um `def`
- **Python: iteradores e geradores** — o que o `(...)` devolve, por dentro
