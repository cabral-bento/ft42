# Makefile: variáveis e substituição

## Definir e usar

    NAME = programa
    CC = cc
    CFLAGS = -Wall -Wextra -Werror

    $(NAME): main.c
    →   $(CC) $(CFLAGS) main.c -o $(NAME)

A definição **não** leva tab. Lê-se com `$(NOME)`, e os parênteses são
obrigatórios para nomes com mais de uma letra: `$NAME` lê-se como `$(N)AME`.

Ao contrário da shell, os espaços em volta do `=` são permitidos e habituais.

## Os nomes convencionais

| variável | para que serve |
|---|---|
| `NAME` | o que se produz |
| `CC` | o compilador |
| `CFLAGS` | flags de compilação (`-Wall`, `-I`, `-g`) |
| `LDFLAGS` | onde procurar bibliotecas (`-L`) |
| `LDLIBS` | que bibliotecas usar (`-lm`) |
| `SRCS` | os ficheiros de origem |
| `OBJS` | os objectos |

Vale a pena usá-los: ferramentas e pessoas esperam encontrá-los.

## Os quatro operadores de atribuição

| operador | faz |
|---|---|
| `=` | atribui, expandindo **tarde** (quando é usada) |
| `:=` | atribui, expandindo **logo** |
| `?=` | atribui só se ainda não tiver valor |
| `+=` | acrescenta ao valor actual |

A diferença entre `=` e `:=` morde quando uma variável se refere a outra:

    A = 1
    B = $(A)
    A = 2           → $(B) vale 2

    A = 1
    B := $(A)
    A = 2           → $(B) continua 1

Na prática, `=` serve para quase tudo. O `:=` é útil quando a variável vem de um
comando caro e não queres que corra várias vezes.

## Substituição de sufixo

    SRCS = a.c b.c c.c
    OBJS = $(SRCS:.c=.o)        → a.o b.o c.o

`$(VAR:antigo=novo)` substitui no **fim** de cada palavra.

Para mudar também o caminho, a forma com padrão:

    OBJS = $(SRCS:%.c=obj/%.o)  → obj/a.o obj/b.o obj/c.o

O `%` captura o nome e volta a aparecer do outro lado.

É isto que permite manter a lista de ficheiros **num sítio só**. Duas listas
paralelas desalinham-se sempre.

## += e condições

    CFLAGS = -Wall -Wextra -Werror
    CFLAGS += -I includes

Separa as flags obrigatórias das específicas do projeto, o que torna claro o que
não se pode tirar.

Com condicionais:

    ifdef DEBUG
        CFLAGS += -g -fsanitize=address
        LDFLAGS += -fsanitize=address
    endif

E então `make DEBUG=1` compila com sanitizers. Repara que têm de estar nas flags
de compilação **e** de ligação.

Um aviso: se mudares de modo, faz `make re`. O make compara datas de ficheiros,
não valores de variáveis, por isso os `.o` antigos não são recompilados só porque
mudaste uma flag.

## Precedência

Da mais forte para a mais fraca:

1. `override` no Makefile
2. a linha de comandos (`make CFLAGS=...`)
3. o Makefile
4. o ambiente
5. os valores embutidos do make

Sem `override`, `make CFLAGS=` apaga as tuas flags. Com `override CFLAGS += ...`,
não.

## wildcard: cómodo e arriscado

    SRCS = $(wildcard *.c)

Descobre as fontes em vez de as listares. O custo é que **passas a não controlar
o que entra na compilação**: um rascunho `teste.c` esquecido entra no build, e um
ficheiro que falta desaparece sem dar erro.

Para a 42, lista as fontes à mão. Dá-te uma lista explícita do que o projeto
contém, que é exactamente o que queres na defesa.
