# Makefile: regras de padrão

## A forma

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

O `%` corresponde a qualquer nome, e corresponde **ao mesmo nome** nos dois
lados.

Estas duas linhas substituem quarenta regras idênticas. É o Makefile que vais
escrever para o resto do curso.

## Como funciona

Quando o make precisa do `a.o` e não encontra uma regra explícita, procura uma
regra de padrão que encaixe. O `%.o` encaixa em `a.o` com `%` a valer `a`, e
então a dependência `%.c` torna-se `a.c`.

É aqui que o `$<` e o `$@` passam de conveniência a necessidade: numa regra que
serve qualquer nome, não há nome fixo para escrever.

## O % captura o caminho

    SRCS = main.c src/a.c src/b.c
    OBJS = $(SRCS:.c=.o)

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

Para construir `src/a.o`, o `%` vale `src/a` — o caminho inteiro, não apenas o
nome. Não é preciso uma regra por pasta.

E a substituição `$(SRCS:.c=.o)` continua a funcionar, porque só troca o sufixo e
deixa o caminho em paz.

## Dependências fixas além do padrão

    %.o: %.c $(HEADER)
    →   $(CC) $(CFLAGS) -c $< -o $@

O `$<` continua a ser o `.c`, porque é a primeira dependência.

Esta forma é a habitual na 42 e tem uma limitação honesta: declara que **todos**
os objectos dependem de **todos** os headers. Com três headers, mudar um
recompila tudo.

É conservador e correcto — nunca compila contra um header velho — mas recompila
mais do que o necessário. A solução exacta é o `-MMD`.

## Objectos numa subpasta

    OBJS = $(SRCS:%.c=obj/%.o)

    obj/%.o: %.c
    →   @mkdir -p obj
    →   $(CC) $(CFLAGS) -c $< -o $@

Duas coisas:

**A substituição com `%`.** `$(SRCS:.c=.o)` só troca o sufixo; para mudar também
o caminho é preciso a forma com `%`, que captura o nome e o repõe do outro lado.

**A pasta tem de existir.** O compilador não cria pastas: `-o obj/main.o` falha
com `No such file or directory`. Por isso o `mkdir -p` na receita.

## O make já tem uma regra embutida

O make conhece `%.o: %.c` de fábrica, por isso um Makefile mínimo até funcionava
sem a tua.

Mas a regra embutida usa as flags **dela**, não as tuas, e um projeto da 42 tem
de compilar com `-Wall -Wextra -Werror`. Escreve sempre a tua.

Para ver as regras embutidas: `make -p`.

## Regras de sufixo: não uses

Vais ver em código antigo:

    .c.o:
    →   $(CC) -c $<

É a forma pré-histórica da mesma coisa. Funciona, mas é menos clara e menos
flexível. Usa `%.o: %.c`.
