# Python: funções

## o que é

Uma função é um bloco com nome que recebe valores e devolve um. Em Python é
também um **valor**: pode ser guardada numa variável, passada a outra função e
devolvida por uma — e é isso que a torna diferente de uma função em C.

## como se escreve

    def soma(a, b):
        return a + b

    def saudar(nome, saudacao="ola"):      argumento por omissão
        return f"{saudacao}, {nome}"

    def total(*numeros):                   quantos quiseres, num tuplo
        return sum(numeros)

    def configurar(**opcoes):              pares nome=valor, num dicionário
        return opcoes

    # anotações: o que recebe e o que devolve
    def divide(a: int, b: int) -> tuple[int, int]:
        return a // b, a % b

    q, r = divide(7, 2)                    desempacota os dois

    lambda x: x * 2                        função sem nome, de uma expressão

## como funciona

**Sem `return`, devolve `None`.** Não é um erro: é o valor «não há valor». Uma
função que devia devolver algo e não tem `return` em algum caminho devolve
`None` por esse caminho, e o erro aparece mais tarde e noutro sítio.

**Os argumentos passam-se por referência ao objecto.** Com um número ou um
texto — imutáveis — nada do que a função faça se vê de fora. Com uma lista ou um
dicionário, a função mexe no original. A regra que evita surpresas: ou a função
**muda** o que recebe e não devolve nada, ou **devolve** uma coisa nova e não
mexe no que recebeu.

**O valor por omissão é avaliado uma vez.** Na definição, não em cada chamada. É
por isso que `def f(lista=[])` é a armadilha clássica: a mesma lista é
partilhada por todas as chamadas, e cresce. O que se escreve é `def f(lista=None)`
e, no corpo, `if lista is None: lista = []`.

**`*args` junta os argumentos sobrantes num tuplo; `**kwargs` junta os
nomeados num dicionário.** E na chamada, os mesmos símbolos fazem o inverso:
`f(*lista)` espalha a lista pelos parâmetros, `f(**dicionario)` espalha os pares.

**Os argumentos podem passar-se por nome.** `saudar(nome=\"ana\")` é mais claro
do que `saudar(\"ana\")` quando há três ou quatro. Um `*` sozinho na lista de
parâmetros força os seguintes a serem obrigatoriamente por nome.

**A função é um objecto.** `f` é a função; `f()` é chamá-la. Passar `f` sem os
parêntesis é o que permite `sorted(dados, key=len)` e os decoradores.

**Uma função definida dentro de outra vê as variáveis de fora.** Isso chama-se
*closure*, e é o que faz um decorador funcionar. Para **mudar** uma variável de
fora é preciso dizê-lo: `nonlocal` para a função que a envolve, `global` para o
módulo. Precisar de `global` é quase sempre sinal de que a função devia devolver
o valor em vez de o guardar à parte.

**A primeira linha pode ser uma descrição.** Uma *docstring* entre três aspas
fica em `funcao.__doc__` e é o que o `help()` mostra. Não é um comentário: é
documentação que o programa carrega consigo.

**As anotações dizem os tipos.** Em `def divide(a: int, b: int) -> tuple[int, int]`,
`a: int` é o tipo do parâmetro e o que vem depois da `->` é o do resultado; quem
não devolve nada escreve `-> None`. São para quem lê e para o `mypy`: o Python não
as verifica quando o programa corre.

Com valor por omissão, o tipo vem antes do `=`: `saudacao: str = "ola"`. Em
`*numeros: int`, o `int` é o tipo de **cada** argumento. `list[int] | None` quer
dizer «uma lista de inteiros ou `None`».

## exemplos

    >>> def divide(a, b):
    ...     return a // b, a % b
    >>> q, r = divide(7, 2)
    >>> q, r
    (3, 1)

A armadilha do argumento mutável, e a correcção:

    def mal(item, lista=[]):        # a MESMA lista em todas as chamadas
        lista.append(item)
        return lista

    def bem(item, lista=None):
        if lista is None:
            lista = []
        lista.append(item)
        return lista

Quantos argumentos quiseres, e espalhar uma lista:

    >>> def total(*numeros):
    ...     return sum(numeros)
    >>> total(1, 2, 3)
    6
    >>> total(*[1, 2, 3])
    6

Uma função que recebe outra função:

    def aplicar(funcao, dados):
        return [funcao(x) for x in dados]

    >>> aplicar(abs, [-1, 2, -3])
    [1, 2, 3]

Uma closure, que é uma função com memória:

    def contador():
        total = 0
        def incrementar():
            nonlocal total
            total += 1
            return total
        return incrementar

    >>> c = contador()
    >>> c(), c(), c()
    (1, 2, 3)

Um decorador, que é uma função que embrulha outra:

    def duplicado(funcao):
        def embrulho(*args, **kwargs):
            return funcao(*args, **kwargs) * 2
        return embrulho

    @duplicado
    def cinco():
        return 5

    >>> cinco()
    10

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `def f(lista=[])` | a lista é partilhada entre chamadas | `def f(lista=None)` |
| esquecer o `return` | a função devolve `None` | `return` em **todos** os caminhos |
| `sorted(d, key=len())` | `TypeError`: chamou a função | `key=len`, sem parêntesis |
| `f` quando se queria `f()` | fica com a função, não com o resultado | `f()` |
| `global` para devolver um valor | estado escondido, difícil de testar | `return` |
| `def f(a, b=1, c)` | `SyntaxError` | os com omissão vêm no fim |
| uma função que muda **e** devolve | quem a usa nunca sabe qual é qual | escolher uma das duas |

## ver também

- **Python: compreensões e funções anónimas** — quando o `lambda` basta
- **Python: listas, dicionários e conjuntos** — porque é que mudar o argumento se vê
- **Python: tipos, números e verdade** — o `None` e o `is None`
- **funções em C** — o protótipo, o tipo de retorno e a passagem por valor
- **ponteiros para função** — o que aqui é passar o nome e lá é uma declaração inteira
