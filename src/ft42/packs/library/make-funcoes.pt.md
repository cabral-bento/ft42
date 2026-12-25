# Funções de texto do make

## o que é

O make não tem ciclos nem listas: tem **texto separado por espaços** e funções
que o transformam. É com elas que um Makefile descobre as suas fontes, deriva
os objetos e deixa de ter uma linha por ficheiro.

## como se escreve

    $(subst velho,novo,texto)          troca em todo o texto
    $(patsubst %.c,%.o,$(SRCS))        troca por padrão
    $(SRCS:.c=.o)                      a forma curta do patsubst

    $(addprefix obj/,$(FILES))         põe à frente de cada palavra
    $(addsuffix .o,$(NAMES))           põe atrás de cada palavra
    $(notdir src/main.c)               main.c
    $(dir src/main.c)                  src/
    $(basename src/main.c)             src/main      (tira a extensão)
    $(suffix src/main.c)               .c

    $(wildcard src/*.c)                o que existe em disco
    $(filter %.c,$(FILES))             fica com o que casa
    $(filter-out main.c,$(SRCS))       tira o que casa
    $(sort $(LISTA))                   ordena E remove repetidos
    $(words $(SRCS))                   quantas palavras
    $(word 2,$(SRCS))                  a segunda (conta de 1)
    $(firstword $(SRCS))               a primeira

    $(foreach d,$(DIRS),$(wildcard $(d)/*.c))   um ciclo, em texto
    $(shell find . -name '*.c')        a saída de um comando
    $(if $(DEBUG),-g,-O2)              escolha
    $(strip $(X))                      tira espaços a mais

    $(info mensagem)                   escreve ao ler o Makefile
    $(warning aviso)                   idem, com ficheiro e linha
    $(error falta o ficheiro)          interrompe com erro

## como funciona

**Tudo é uma lista de palavras separadas por espaços.** Não há vírgulas, não há
aspas, e um espaço a mais é uma palavra vazia a mais. É por isso que
`$(SRCS) ` com espaço no fim ainda funciona, mas
`$(addprefix obj/, $(FILES))` — com espaço depois da vírgula — põe o espaço
**dentro** do prefixo.

**Os argumentos separam-se por vírgulas, e o espaço depois da vírgula conta.**
É o erro número um das funções do make: `$(subst a, b, texto)` substitui `a` por
` b` e procura ` texto`.

**O `%` é o coringa das funções de padrão.** No `patsubst`, casa qualquer coisa
e reaparece do outro lado: `$(patsubst %.c,%.o,main.c util.c)` dá
`main.o util.o`.

**A forma curta `$(SRCS:.c=.o)` é um `patsubst` disfarçado** e só serve para
trocar o **fim** de cada palavra. Para qualquer outra transformação, é o
`patsubst` completo.

**O `wildcard` olha para o disco; o `patsubst` não.** `$(wildcard src/*.c)`
dá os ficheiros que existem **no momento em que o make lê o Makefile** — um
ficheiro criado pela própria compilação não aparece.

**O `sort` também remove repetidos.** É a forma mais curta de deduplicar uma
lista, e tem o efeito lateral de a ordenar — o que às vezes importa e às vezes
não.

**O `shell` corre um comando ao **ler** o Makefile**, não ao executar a regra.
Dentro de uma receita, o comando é corrido pela shell normalmente e não se usa
o `$(shell ...)`.

**Há dois tipos de atribuição e a diferença conta.** `=` é recursiva: o valor é
reavaliado cada vez que se usa. `:=` é simples: avalia uma vez, na linha onde
está. Com `$(shell ...)` ou `$(wildcard ...)` do lado direito, `=` corre o
comando **todas** as vezes.

**O `$$` é um `$` literal para a shell.** Numa receita, `$(VAR)` é do make e
`$$VAR` é da shell. Esquecer um dos dois dólares é a causa de metade dos
«funciona na linha de comandos e não no Makefile».

## exemplos

O par que aparece em todos os Makefiles da 42:

    SRCS = main.c util.c parse.c
    OBJS = $(SRCS:.c=.o)

Objetos numa subpasta, a partir de fontes noutra:

    SRCS = src/main.c src/util.c
    OBJS = $(patsubst src/%.c,obj/%.o,$(SRCS))

O mesmo com as funções de caminho, quando as fontes estão em várias pastas:

    OBJS = $(addprefix obj/,$(notdir $(SRCS:.c=.o)))

Descobrir as fontes sem as escrever à mão:

    SRCS = $(wildcard src/*.c)
    SRCS = $(shell find src -name '*.c')     # desce pelas subpastas

Fontes em várias pastas, com um ciclo:

    DIRS = src src/parse src/exec
    SRCS = $(foreach d,$(DIRS),$(wildcard $(d)/*.c))

Tirar o `main.c` para construir uma biblioteca de teste:

    LIB_SRCS = $(filter-out src/main.c,$(SRCS))

Uma mensagem útil, e um erro que para:

    $(info a compilar $(words $(SRCS)) ficheiros)

    ifndef NAME
        $(error o NAME não está definido)
    endif

Flags que mudam com uma variável de fora:

    CFLAGS = -Wall -Wextra -Werror $(if $(DEBUG),-g -fsanitize=address,-O2)

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `$(addprefix obj/, $(F))` | o prefixo fica `obj/ ` com espaço | sem espaço depois da vírgula |
| `$(SRCS:.c=.o)` para mudar de pasta | só troca o sufixo | `$(patsubst src/%.c,obj/%.o,...)` |
| `SRCS = $(shell find ...)` com `=` | corre o `find` a cada uso | `:=` |
| `$(wildcard obj/*.o)` para os objetos | lista o que **já** existe | derivar das fontes |
| `$$(VAR)` numa receita | a shell não conhece a variável do make | `$(VAR)` |
| `$(VAR)` para uma variável de shell | o make expande-a para vazio | `$$VAR` |
| `$(error ...)` dentro de uma receita | o make para ao **ler**, não ao correr | `exit 1` na receita |
| uma linha por ficheiro | 40 regras iguais | regra de padrão + `patsubst` |

## ver também

- **variáveis do Makefile** — `=`, `:=`, `?=`, `+=` e de onde vêm os valores
- **regras de padrão** — o `%` do lado das regras
- **variáveis automáticas** — `$@`, `$<`, `$^`
- **condicionais no Makefile** — `ifeq`, `ifdef` e as flags que mudam
- **o Makefile completo** — onde isto tudo se junta
