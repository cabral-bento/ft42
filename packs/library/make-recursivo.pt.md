# Makefile: subpastas e make recursivo

## Chamar o make de outra pasta

    $(LIBFT):
    →   $(MAKE) -C libft

A partir do ft_printf, os teus projetos usam o libft como subprojeto, e ele tem
o seu próprio Makefile.

## -C entra na pasta

`-C libft` muda para a pasta e corre o make lá. É melhor do que `cd libft &&
make` porque cada linha de receita é uma shell nova e o `cd` não persiste entre
linhas.

## $(MAKE) e não make

Usa sempre a variável, nunca a palavra literal. Duas razões:

**Respeita o executável certo** quando há mais do que um make instalado.

**Passa as opções do pai ao filho** — em particular o `-j` do paralelismo. Com
`make` literal, um `make -j8` perdia o paralelismo nas subpastas.

## O projeto completo

    NAME = programa
    LIBFT = libft/libft.a
    OBJS = $(SRCS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS) $(LIBFT)
    →   $(CC) $(OBJS) $(LIBFT) -o $@

    $(LIBFT):
    →   @$(MAKE) -C libft

    clean:
    →   rm -f $(OBJS)
    →   @$(MAKE) -C libft clean

    fclean: clean
    →   rm -f $(NAME)
    →   @$(MAKE) -C libft fclean

O `clean` e o `fclean` **têm de descer** à subpasta, senão o `fclean` deixa o
`libft.a` e os objectos do libft atrás, e o `git status` não fica limpo.

## A ordem na ligação

    $(CC) $(OBJS) $(LIBFT) -o $@

**Os objectos primeiro, as bibliotecas depois.** O linker lê a linha da esquerda
para a direita e, quando encontra uma biblioteca, só retira dela os símbolos que
ainda estão em falta.

Se a biblioteca vier antes, nada está em falta ainda, ela é descartada, e recebes
`undefined reference` a funções que estão claramente lá dentro.

É um dos erros que mais tempo faz perder, porque a mensagem não sugere a causa.

## A limitação deste modelo

    $(LIBFT):
    →   @$(MAKE) -C libft

Este alvo não tem dependências, por isso o make só o constrói se o `.a` não
existir. Se mexeres num `.c` dentro do `libft/`, o make de fora **não percebe**.

Duas soluções, ambas com custo:

**Declarar o alvo como `.PHONY`.** O make de dentro passa a ser chamado sempre e
decide ele se há trabalho. Custo: o `$(NAME)` religa sempre, porque depende de um
phony.

**Dependência só de ordem**, que resolve as duas coisas:

    $(LIBFT): | libft_build

    libft_build:
    →   @$(MAKE) -C libft

    .PHONY: libft_build

O `|` faz o make correr o `libft_build` sem comparar a sua data para decidir se
refaz o alvo. A decisão de religar continua a depender só da data real do `.a`.

## Não há solução perfeita

O make recursivo tem limitações conhecidas: o make de fora não vê o grafo de
dependências do de dentro, por isso não pode tomar decisões informadas nem
paralelizar bem.

Projetos grandes usam um Makefile único que conhece toda a árvore. Para a 42, o
recursivo é o que os subjects pressupõem e é suficiente — basta saber onde estão
os limites.
