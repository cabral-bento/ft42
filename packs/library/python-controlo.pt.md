# Python: condições e ciclos

## o que é

As duas decisões de qualquer programa: **se** fazer (`if`) e **quantas vezes**
fazer (`for`, `while`). Em Python o bloco é definido pela indentação, não por
chaves — o que o compilador do C não verifica, aqui é a própria sintaxe.

## como se escreve

    if condicao:
        ...
    elif outra:
        ...
    else:
        ...

    for item in colecao:        # percorre os elementos
        ...

    for i in range(5):          # 0 1 2 3 4
        ...

    for i in range(2, 10, 3):   # 2 5 8   (início, fim, passo)
        ...

    while condicao:
        ...

    break        sai do ciclo
    continue     salta para a próxima volta
    else:        no fim de um for/while: corre se NÃO houve break

## como funciona

**O `for` percorre elementos, não índices.** `for palavra in lista:` dá as
palavras. Quando precisas do índice **e** do valor, `enumerate`; quando
precisas de duas colecções ao mesmo tempo, `zip`. O `for i in range(len(x))`
existe mas quase nunca é o que se quer, e é a marca de quem está a escrever C
em Python.

**`range(fim)` não inclui o fim.** `range(5)` dá 0 a 4 — cinco valores, que é o
tamanho da coisa. É a mesma convenção das fatias, e é por isso que
`range(len(lista))` cobre a lista exactamente.

**O `range` não constrói a lista.** `range(10 ** 9)` é imediato e não gasta
memória: gera os números à medida. Para ver a lista, `list(range(5))`.

**Não há `do...while`.** Faz-se com `while True:` e um `break` no fim quando a
condição falha. É mais longo a escrever e mais fácil de ler.

**Não há `switch`.** Faz-se com `elif` em cadeia ou com um dicionário de
acções. O `match` existe desde o 3.10, mas é para padrões, não para substituir
o `switch` do C.

**O `else` de um ciclo é a parte que ninguém conhece.** Corre quando o ciclo
acabou **sem** `break`. É a resposta exacta para «procurei e não encontrei»,
sem variável de bandeira.

**O `and`/`or` em condições faz curto-circuito**, e é isso que torna seguro
`if lista and lista[0] == 1:` — com a lista vazia, o segundo teste nunca corre.

**A indentação é o bloco.** Quatro espaços, sempre, e misturar tabulações com
espaços é `TabError`. Em C, uma linha mal indentada é um erro de leitura
humana; aqui é um erro de programa — o que, na prática, é mais seguro.

## exemplos

    >>> for i, nome in enumerate(["ana", "bo"]):
    ...     print(i, nome)
    0 ana
    1 bo

    >>> for nome, idade in zip(["ana", "bo"], [30, 25]):
    ...     print(nome, idade)
    ana 30
    bo 25

Procurar e saber que não se encontrou, sem bandeira:

    for n in numeros:
        if n < 0:
            print("tem negativo")
            break
    else:
        print("todos positivos")

Ler até uma sentinela, que é o `do...while` que não existe:

    while True:
        linha = input()
        if linha == "fim":
            break
        print(linha)

Duas perguntas sobre uma colecção inteira:

    >>> any(n < 0 for n in [1, -2, 3])
    True
    >>> all(n < 0 for n in [1, -2, 3])
    False

Uma matriz, por linhas e por colunas:

    for linha in matriz:
        for valor in linha:
            print(valor, end=" ")
        print()

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `for i in range(len(l)): print(l[i])` | funciona, mas é C disfarçado | `for item in l:` |
| `while x < 10:` sem mexer no `x` | ciclo infinito | incrementar dentro do ciclo |
| `for x in lista: lista.remove(x)` | salta elementos | iterar uma cópia, `lista[:]` |
| `if x = 1:` | `SyntaxError` | `if x == 1:` |
| `range(1, 10)` esperando o 10 | para no 9 | `range(1, 11)` |
| indentar com tabulação e espaços | `TabError` | quatro espaços, sempre |
| `if lista[0] and lista:` | `IndexError` com lista vazia | trocar a ordem dos testes |

## ver também

- **Python: listas, dicionários e conjuntos** — o que os ciclos percorrem
- **Python: compreensões** — o ciclo que constrói uma lista, numa linha
- **Python: tipos, números e verdade** — o que é falso num `if`
- **ciclos em C** — o mesmo com índices à mão
- **condições em C** — e o `switch` que aqui não existe
