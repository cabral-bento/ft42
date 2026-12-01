# Condicionais e inclusão no Makefile

## o que é

Um Makefile que muda de comportamento: flags de depuração, sistema operativo,
variáveis vindas de fora, e pedaços de Makefile guardados noutro ficheiro.

## como se escreve

    ifeq ($(CC),cc)
        ...
    else ifeq ($(CC),clang)
        ...
    else
        ...
    endif

    ifneq ($(DEBUG),)      se NÃO for vazio
    ifdef DEBUG            se estiver definida (mesmo vazia)
    ifndef NAME            se não estiver definida

    include config.mk      lê outro ficheiro; FALHA se não existir
    -include deps.d        lê se existir; ignora se não
    include $(OBJS:.o=.d)  todos os ficheiros de dependências

    make DEBUG=1           variável da linha de comandos (ganha a tudo)
    DEBUG=1 make           variável de ambiente
    export CFLAGS          passa para os sub-make e para as receitas
    $(MAKE) -C dir         chama o make noutra pasta

    alvo: CFLAGS += -g     variável só para este alvo

## como funciona

**As condicionais são do make e vivem na margem.** `ifeq` e `endif` não levam
TAB: uma linha com TAB é uma receita. E são avaliadas quando o Makefile é
**lido**, não quando a regra corre — por isso não podem depender de nada que
aconteça durante a compilação.

**`ifeq ($(A),$(B))` compara texto.** Sem aspas, sem espaços a mais: um espaço
depois da vírgula entra na comparação. Com variáveis que podem ter espaços a
mais, é `ifeq ($(strip $(A)),$(strip $(B)))`.

**«Vazio» é a única noção de falso.** `ifeq ($(DEBUG),)` é «o DEBUG está
vazio», e `ifneq ($(DEBUG),)` é «tem alguma coisa». Não há `0` nem `false`:
`DEBUG=0` é verdadeiro.

**`ifdef` não é `ifneq`.** O `ifdef` pergunta se a variável **existe**, mesmo
vazia; o `ifneq ($(X),)` pergunta se tem conteúdo. `X=` definida mas vazia
passa o `ifdef` e falha o `ifneq`.

**Há quatro origens para o valor de uma variável, e uma ordem de prioridade.**
Do mais forte ao mais fraco: `make VAR=valor` na linha de comandos, a
atribuição no Makefile, a variável de ambiente, e o valor por omissão do make.
É por isso que `make CFLAGS=-O0` ganha ao `CFLAGS` escrito no ficheiro — e por
isso que o `?=` existe, para dar um valor só quando ninguém deu outro.

**O `include` falha se o ficheiro não existir; o `-include` não.** É toda a
diferença para as dependências automáticas: na primeira compilação os `.d`
ainda não existem, e um `include` pararia o make.

**O que o `include` traz é texto, no sítio onde está.** Variáveis, regras,
condicionais — tudo o que um Makefile pode ter. É assim que se parte um Makefile
grande em pedaços, e assim que se partilha configuração entre projetos.

**`export` passa a variável aos sub-make e às receitas.** Sem ele, uma variável
do Makefile pai não chega ao `$(MAKE) -C lib`. Com `export`, chega como variável
de ambiente — mas continua a perder para uma atribuição no Makefile filho.

**Variáveis por alvo (`alvo: CFLAGS += -g`) valem para a regra e para todas as
suas dependências.** É a forma limpa de ter um alvo `debug` sem duplicar
receitas.

## exemplos

Modo de depuração sem duplicar nada:

    CFLAGS = -Wall -Wextra -Werror

    ifdef DEBUG
        CFLAGS += -g3 -fsanitize=address
        LDFLAGS += -fsanitize=address
    endif

E usa-se com `make DEBUG=1`.

Um alvo de depuração, com variável por alvo:

    debug: CFLAGS += -g3 -fsanitize=address
    debug: re

Detectar o sistema, que é o que faz um Makefile funcionar no Mac e no Linux:

    UNAME := $(shell uname)

    ifeq ($(UNAME),Darwin)
        MLX = -framework OpenGL -framework AppKit
    else
        MLX = -lXext -lX11 -lm
    endif

Exigir uma variável, com mensagem útil:

    ifndef DESTINO
        $(error define o DESTINO: make instalar DESTINO=/opt)
    endif

Configuração num ficheiro à parte:

    # config.mk
    CC = clang
    CFLAGS = -Wall -Wextra -Werror -O2

    # Makefile
    include config.mk

Dependências automáticas — o padrão completo:

    CFLAGS += -MMD -MP
    OBJS = $(SRCS:.c=.o)

    -include $(OBJS:.o=.d)

O `-MMD` faz o compilador escrever um `.d` por objecto, com os headers de que
ele depende; o `-include` lê-os; o `-MP` evita um erro quando um header é
apagado. Três linhas, e nunca mais há um `make` que não recompila o que devia.

Chamar o make noutra pasta:

    $(LIBFT):
    →   $(MAKE) -C libft

O `$(MAKE)` e não `make`: preserva as opções (`-j`, `-n`) e evita avisos.

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `ifeq` com TAB à frente | é lido como receita | na margem, sem TAB |
| `ifeq ($(A), $(B))` | o espaço entra na comparação | sem espaço depois da vírgula |
| `ifeq ($(DEBUG),0)` esperando falso | `0` é texto, e é verdadeiro | `ifeq ($(DEBUG),)` |
| `ifdef` para testar conteúdo | `X=` vazia passa | `ifneq ($(X),)` |
| `include deps.d` na primeira compilação | o make pára: o ficheiro não existe | `-include` |
| `make` em vez de `$(MAKE)` | perde o `-j`, avisa | `$(MAKE) -C dir` |
| variável sem `export` num sub-make | o filho não a vê | `export VAR` |
| `CFLAGS = -O2` esperando ganhar a `make CFLAGS=-O0` | a linha de comandos ganha | `?=`, ou `override` |

## ver também

- **funções de texto do make** — o `$(if ...)` para uma expressão só
- **variáveis do Makefile** — `=`, `:=`, `?=`, `+=` e a prioridade das origens
- **o Makefile recursivo** — o `$(MAKE) -C` e o que ele custa
- **dependências automáticas** — o `-MMD -MP` explicado linha a linha
- **guiões robustos** — o mesmo problema (configuração e ambiente) na shell
