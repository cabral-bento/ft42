# Python: listas, dicionários e conjuntos

## o que é

As quatro colecções que resolvem quase tudo: **lista** (ordenada e mutável),
**tuplo** (ordenada e imutável), **dicionário** (pares chave-valor) e
**conjunto** (sem ordem e sem repetidos).

## como se escreve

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

## como funciona

**Uma lista é um array de referências que cresce.** O `append` é barato, o
`insert(0, x)` é caro (empurra tudo), e `x in lista` percorre a lista toda —
para pertença rápida usa-se um conjunto ou um dicionário.

**Os índices negativos contam do fim.** `lista[-1]` é o último e `lista[-2]` o
penúltimo. Em C seria `lista[len - 1]`, e `lista[-1]` seria memória de outra
pessoa.

**As fatias nunca estouram.** `lista[1:3]` dá uma lista **nova** com os
elementos 1 e 2 — o fim não entra, como em `range`. E `lista[5:99]` numa lista
de três elementos dá `[]` em vez de um erro. Mas `lista[99]` **dá**
`IndexError`: a fatia perdoa, o índice não.

**O tuplo é a mesma coisa sem mudanças.** Usa-se para o que não deve mudar e
para devolver vários valores de uma função: `return x, y` devolve um tuplo, e
quem chama escreve `a, b = f()`. É o desempacotamento, e é ele que faz
`a, b = b, a` trocar duas variáveis numa linha, sem variável auxiliar.

**Um dicionário é uma tabela de dispersão.** Procurar por chave é imediato,
independentemente do tamanho — é a estrutura que transforma um ciclo de
pesquisa numa linha. As chaves têm de ser imutáveis (texto, número, tuplo);
uma lista não pode ser chave. Desde o Python 3.7, a ordem de inserção é
preservada.

**`d[chave]` levanta `KeyError`; `d.get(chave, omissão)` não.** É a diferença
entre «tem de estar lá» e «se não estiver, uso isto», e escolher mal é o erro
mais comum com dicionários.

**Um conjunto não tem repetidos nem ordem.** `set(lista)` é a forma mais curta
de remover duplicados — e perde a ordem. As operações são as da matemática:
`a | b` união, `a & b` intersecção, `a - b` diferença.

**Atribuir não copia.** `b = a` dá outro nome à **mesma** lista: mexer em `b`
muda `a`. Para copiar, `a[:]` ou `list(a)`; para copiar listas dentro de
listas, `copy.deepcopy`. É o mesmo que em C com dois ponteiros para o mesmo
bloco — a diferença é que aqui não há `*` a avisar-te.

## exemplos

    >>> nomes = ["ana", "bo", "cid"]
    >>> nomes[0], nomes[-1]
    ('ana', 'cid')
    >>> nomes[1:]
    ['bo', 'cid']
    >>> nomes[::-1]
    ['cid', 'bo', 'ana']

Ordenar sem estragar o original, e ordenar estragando-o:

    >>> sorted(nomes)          # devolve uma lista nova
    ['ana', 'bo', 'cid']
    >>> nomes.sort()           # muda a lista e devolve None
    >>> nomes
    ['ana', 'bo', 'cid']

Contar ocorrências com um dicionário:

    contagem = {}
    for palavra in texto.split():
        contagem[palavra] = contagem.get(palavra, 0) + 1

Percorrer um dicionário por ordem de valor, maior primeiro:

    for chave, valor in sorted(contagem.items(), key=lambda par: -par[1]):
        print(chave, valor)

Remover repetidos, com e sem ordem:

    >>> list(set([3, 1, 3, 2]))        # rápido, ordem perdida
    [1, 2, 3]
    >>> dict.fromkeys([3, 1, 3, 2])    # ordem preservada
    {3: None, 1: None, 2: None}

Aliasing, o erro que não dá erro:

    >>> a = [1, 2]
    >>> b = a
    >>> b.append(3)
    >>> a
    [1, 2, 3]

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `lista = lista.sort()` | `lista` fica `None` | `lista.sort()` sozinho, ou `sorted(lista)` |
| `lista.append([1, 2])` para juntar duas | mete a lista **dentro** | `lista.extend([1, 2])` |
| `b = a` e mexer em `b` | `a` também muda | `b = a[:]` |
| `d["x"]` sem saber se existe | `KeyError` | `d.get("x", 0)` |
| `for x in lista: lista.remove(x)` | salta elementos | construir uma lista nova |
| `{}` esperando um conjunto vazio | é um **dicionário** vazio | `set()` |
| `lista[len(lista)]` | `IndexError` | `lista[-1]` |

## ver também

- **Python: tipos, números e verdade** — porque `if lista:` significa «não vazia»
- **Python: compreensões** — a forma curta de construir listas e dicionários
- **Python: controlo** — percorrer colecções com `for`, `enumerate` e `zip`
- **arrays em C** — o mesmo índice, sem a rede de segurança
- **listas ligadas** — o que um dicionário usa por baixo quando há colisões
