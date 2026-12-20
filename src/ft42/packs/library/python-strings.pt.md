# Python: texto e formatação

## o que é

Uma `str` é uma sequência **imutável** de caracteres. Tudo o que parece mudar um
texto devolve um texto novo — e é essa a diferença que mais apanha quem vem do
C, onde um `char *` se altera no lugar.

## como se escreve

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

## como funciona

**O texto não muda.** `s.upper()` devolve outro texto; o `s` fica igual. Não há
`s[0] = "A"` — isso levanta `TypeError`. Para mudar um caractere, constrói-se um
texto novo: `"A" + s[1:]`.

Isso parece um desperdício e é uma protecção: um texto pode ser chave de
dicionário e pode ser partilhado por meio programa sem ninguém ter de o copiar
por precaução.

**O `+` cola, o `join` monta.** Colar num ciclo (`s += x`) cria um texto novo em
cada volta, e com mil voltas são mil textos. O `join` percorre a lista uma vez e
aloca uma vez: `"".join(partes)`.

**O `split()` sem argumentos é especial.** Parte por qualquer quantidade de
espaços, tabulações e mudanças de linha, e ignora os das pontas: `"  a  b "`
dá `['a', 'b']`. Com argumento (`split(",")`) parte exactamente nesse separador,
e `"a,,b".split(",")` dá `['a', '', 'b']` — o campo vazio conta.

**O `strip()` não tira só espaços.** `strip(".,")` tira qualquer um daqueles
caracteres das duas pontas, enquanto houver. Não é um `replace`: só mexe nas
pontas.

**O `find` devolve `-1`; o `index` levanta `ValueError`.** A diferença é «pode
não estar» contra «tem de estar», a mesma do `get` e do `[]` nos dicionários.

**As f-strings são a forma actual.** O `%` antigo (`"%d" % n`) e o `.format()`
continuam a funcionar, mas a f-string põe a expressão onde ela se lê. E o que
vai depois dos dois pontos é a mesma mini-linguagem do `printf`: `:.2f`, `:5d`,
`:<10`, `:>10`, `:^10`, `:08.3f`.

**Um caractere é um texto de comprimento 1.** Não há tipo `char`. `s[0]` devolve
uma `str`, e para o número usa-se `ord()`.

**`len()` conta caracteres, não bytes.** `len("ção")` é 3, e
`len("ção".encode())` é 5 — porque em UTF-8 o `ç` e o `ã` ocupam dois bytes
cada. Em C, `strlen` conta bytes e um `ç` conta duas vezes.

## exemplos

    >>> nome, idade = "ana", 30
    >>> f"{nome} tem {idade}"
    'ana tem 30'
    >>> f"{nome:>8}|"
    '     ana|'
    >>> f"{3.14159:.2f}"
    '3.14'

Partir e montar, que é metade do trabalho com texto:

    >>> "a,b,c".split(",")
    ['a', 'b', 'c']
    >>> "-".join(["a", "b", "c"])
    'a-b-c'
    >>> " ola  mundo ".split()
    ['ola', 'mundo']

Limpar uma linha lida de um ficheiro:

    linha = linha.strip()            # tira a mudança de linha e os espaços
    campos = [c.strip() for c in linha.split(",")]

Procurar sem rebentar:

    >>> "ficheiro.c".find(".")
    8
    >>> "ficheiro.c".find("z")
    -1
    >>> "ficheiro.c".endswith(".c")
    True

Montar texto num ciclo, da forma certa:

    partes = []
    for linha in linhas:
        partes.append(linha.upper())
    resultado = "\n".join(partes)

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `s[0] = "A"` | `TypeError` | `s = "A" + s[1:]` |
| `s.upper()` e esperar que `s` mude | `s` fica igual | `s = s.upper()` |
| `s += x` dentro de um ciclo grande | lento, muitas alocações | `"".join(partes)` |
| `s.strip(".c")` para tirar a extensão | tira **letras**, não o sufixo | `s[:-2]`, ou `removesuffix(".c")` |
| `"a,,b".split(",")` esperando 2 campos | dá 3, com um vazio | filtrar os vazios |
| `s.index("z")` sem garantia | `ValueError` | `s.find("z")` e testar `-1` |
| `print("c:\novo")` | o `\n` é mudança de linha | `r"c:\novo"` |
| `str(lista)` para imprimir uma lista | mostra as aspas e as vírgulas | `" ".join(lista)` |

## ver também

- **Python: tipos, números e verdade** — as conversões e o `:.2f`
- **Python: listas, dicionários e conjuntos** — o que o `split` devolve
- **Python: compreensões** — transformar cada palavra numa linha
- **strings em C** — o `'\0'`, o `strlen` e porque é que lá tudo isto dói
- **ft_printf** — a mesma mini-linguagem de formatação, escrita à mão
