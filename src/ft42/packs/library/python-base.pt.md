# Python: sintaxe e estruturas de dados

## O que desaparece quando vens do C

    print("ola")

Não há `#include`, não há `main`, não há compilação, não há ponto e vírgula, não
há chaves e não há declaração de tipos. O ficheiro é o programa:

    python3 ola.py

Isso não quer dizer que Python seja "C mais fácil". Quer dizer que troca
controlo por velocidade de escrita, e as duas coisas têm o seu lugar.

## A indentação é a sintaxe

    if n > 0:
        print("positivo")
        print("ainda dentro do if")
    print("fora")

Onde o C usa chaves, o Python usa o **recuo**. Não é convenção: é a gramática. Um
recuo errado é um erro de sintaxe ou, pior, um programa que faz outra coisa.

Usa quatro espaços. Nunca mistures tabs e espaços no mesmo ficheiro — em Python 3
é um erro.

## Os tipos existem, mas não se declaram

    n = 42          int
    x = 3.14        float
    s = "ola"       str
    b = True        bool
    nada = None     NoneType

A variável não tem tipo; o **valor** tem. `n = 42` e depois `n = "ola"` é legal,
e é uma fonte de bugs que o C não tem.

O `int` do Python não transborda: não há `INT_MAX`. Um inteiro cresce até a
memória acabar. É uma diferença real com o C, e boa.

## As quatro estruturas

| estrutura | escreve-se | é |
|---|---|---|
| lista | `[1, 2, 3]` | ordenada, alterável |
| tuplo | `(1, 2, 3)` | ordenada, **não** alterável |
| dicionário | `{"a": 1}` | chave → valor |
| conjunto | `{1, 2, 3}` | sem repetidos, sem ordem |

A lista é o que em C seria um array dinâmico que te gere a memória. O dicionário
é uma tabela de dispersão, e é a estrutura mais usada da linguagem.

## O corte, que não existe em C

    s = "abcdef"
    s[0]        'a'
    s[-1]       'f'       ← do fim
    s[1:3]      'bc'      ← de 1 a 3, sem incluir o 3
    s[:3]       'abc'
    s[2:]       'cdef'
    s[::-1]     'fedcba'  ← ao contrário

Funciona em listas, tuplos e strings. `sys.argv[1:]` — os argumentos sem o nome
do programa — é o corte que vais usar mais.

Um índice fora dos limites levanta `IndexError`; um **corte** fora dos limites
devolve o que houver. `"ab"[5:]` é `""`, não um erro.

## As strings não se alteram

    s = "ola"
    s[0] = "O"      TypeError

Como um `char *s = "ola"` em C, mas com um erro claro em vez de um segfault. Para
mudar, constrói-se outra: `"O" + s[1:]`.

## Percorrer

    for item in lista:
        print(item)

    for i, item in enumerate(lista):
        print(i, item)

    for chave in dicionario:
        print(chave, dicionario[chave])

O `for` do Python é o `for each` — percorre os elementos, não os índices. Quando
precisas do índice, o `enumerate` dá os dois.

Iterar um dicionário dá as **chaves**, não os pares. É a confusão mais comum.

## O que não há

**Não há `++`.** Escreve-se `n += 1`.

**Não há `switch`** até ao 3.10, que trouxe o `match`. Uma cadeia de `if` ou um
dicionário de funções resolve.

**Não há ponteiros.** Mas as listas e os dicionários passam-se por **referência**:
uma função que faz `lista.append(1)` altera a lista do chamador. Os números e as
strings não, porque não se alteram.
