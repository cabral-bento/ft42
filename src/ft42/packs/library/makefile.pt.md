# Makefile: um projeto inteiro

## O modelo

    NAME = programa
    CC = cc
    CFLAGS = -Wall -Wextra -Werror
    SRCS = main.c a.c b.c
    OBJS = $(SRCS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS)
    →   $(CC) $(OBJS) -o $@

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

    clean:
    →   rm -f $(OBJS)

    fclean: clean
    →   rm -f $(NAME)

    re: fclean all

    .PHONY: all clean fclean re

Vinte linhas. Muda o `NAME`, o `SRCS`, e a linha de ligação — e serve para
qualquer projeto do curso.

## Para uma biblioteca

Só a linha do alvo muda:

    $(NAME): $(OBJS)
    →   ar rcs $(NAME) $(OBJS)

Com `NAME = libft.a`. O `ar` é o arquivador: `r` insere, `c` cria sem avisar, `s`
escreve o índice de símbolos que o linker precisa.

Um `.a` é só um contentor de `.o`. Vês o conteúdo com `ar -t` e os símbolos com
`nm`.

## A lista de verificação antes de entregar

| verificação | como |
|---|---|
| compila com as flags certas | `-Wall -Wextra -Werror` presentes |
| não faz relink | `make && make` — a segunda vez não faz nada |
| `clean` apaga os objectos | `make clean && ls *.o` não dá nada |
| `fclean` limpa tudo | `make && make fclean && git status` limpo |
| `re` funciona | reconstrói do zero |
| `.PHONY` declarado | `all clean fclean re` e `bonus` se houver |
| subpastas | `clean` e `fclean` descem a elas |
| fontes | listadas à mão, sem `wildcard` |

Se isto passa, o Makefile não vai ser problema na defesa.

## As três causas de relink

**1. O nome do alvo não é o ficheiro que a receita cria.** Usa sempre `-o $@`.

**2. Uma dependência que é refeita sempre.** Um alvo `.PHONY` como dependência
de um ficheiro: um phony nunca está actualizado, logo o ficheiro também não.

**3. Uma pasta como dependência.** A data de uma pasta muda sempre que algo é
escrito lá dentro. Usa o `|` para a tornar dependência só de ordem.

## Dois alvos no mesmo Makefile

    all: programa

    programa: main.o comum.o
    →   $(CC) $^ -o $@

    teste: teste.o comum.o
    →   $(CC) $^ -o $@

O `comum.o` é dependência dos dois e é compilado **uma só vez**: o make constrói
cada alvo no máximo uma vez por execução.

O `teste` fora do `all` é deliberado: `make` constrói o projeto, e quem quiser os
testes pede `make teste`. Se estivesse no `all`, a moulinette compilaria os teus
testes.

É assim que funciona o `bonus`: um segundo alvo, fora do `all`.

## Quando a receita falha

O make pára na primeira receita que falha e sai com código diferente de zero. Os
objectos já construídos ficam — o build fica a meio, e correr `make` outra vez
continua de onde parou.

Isso significa que a presença de alguns `.o` não quer dizer que o build tenha
corrido bem.

O `make -k` continua apesar dos erros, para ver todos os ficheiros com problemas
de uma vez. Útil depois de uma alteração grande.

## Dependências automáticas

    CFLAGS = -Wall -Wextra -Werror -MMD
    DEPS = $(OBJS:.o=.d)
    ...
    -include $(DEPS)

O `-MMD` faz o compilador escrever, ao lado de cada `.o`, um `.d` com as
dependências **reais** de headers. O `-include` traz essas regras para dentro do
Makefile.

O hífen é essencial: na primeira compilação os `.d` ainda não existem, e sem ele
o make falhava.

É a diferença entre recompilar tudo quando mexes num header qualquer e recompilar
só o que realmente o inclui. E não há a possibilidade de te esqueceres de
declarar um header.
