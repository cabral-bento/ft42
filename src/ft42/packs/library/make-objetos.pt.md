# Makefile: compilar objectos separados

## Duas etapas em vez de uma

    cc -c main.c -o main.o      compila: .c vira .o
    cc main.o util.o -o prog    liga: .o viram executável

O `-c` para a compilação a meio e produz um **ficheiro objecto**: código máquina
com buracos onde as funções de outros ficheiros deviam estar.

A ligação junta os `.o`, preenche os buracos, e produz o executável.

## Porque é que vale a pena

Parece trabalho a mais e é exactamente o contrário.

Com um alvo único a compilar tudo de uma vez, mudar uma linha recompila **todos**
os ficheiros. Num projeto de 40, isso é 40 compilações para uma alteração.

Com objectos separados, o make recompila só o ficheiro que mudou e volta a ligar.
É a diferença entre um segundo e meio minuto, multiplicado por todas as vezes
que corres `make` num dia.

## A estrutura

    programa: main.o util.o
    →   cc main.o util.o -o programa

    main.o: main.c
    →   cc -Wall -Wextra -Werror -c main.c -o main.o

    util.o: util.c
    →   cc -Wall -Wextra -Werror -c util.c -o util.o

O grafo tem três níveis, e é isso que permite a recompilação selectiva.

## Cada .o depende apenas do seu .c

Este é o ponto que se erra com mais frequência:

    main.o util.o: main.c util.c      ERRADO

Isto diz "ambos os objectos dependem de ambas as fontes", o que é verdade no
sentido lato e inútil no prático: mexer num ficheiro recompila os dois.

## A lista numa variável

    SRCS = main.c util.c
    OBJS = $(SRCS:.c=.o)

`$(VAR:antigo=novo)` substitui no fim de cada palavra. O `OBJS` passa a ser
derivado, e as duas listas deixam de poder desalinhar-se.

Acrescentar um ficheiro ao projeto passa a ser uma palavra no `SRCS`.

Para listas longas, a continuação com `\`:

    SRCS = ft_strlen.c \
           ft_strdup.c \
           ft_split.c

A barra tem de ser o **último** caractere da linha. Um espaço depois dela e o
make deixa de a reconhecer.

## As flags não são as mesmas nas duas etapas

A ligação não precisa de `-Wall -Wextra -Werror`: essas flags são para compilar
código, e nessa fase já não há código a compilar. Não faz mal deixá-las, mas não
servem para nada.

Já as bibliotecas (`-lm`, `-lpthread`) só fazem sentido na ligação, e têm de ir
no **fim** da linha.

## Uma regra por objecto é repetitivo

Com 40 ficheiros seriam 40 regras idênticas. A regra de padrão resolve isso em
duas linhas.
