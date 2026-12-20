# Makefile: variáveis automáticas

## As três que importam

| variável | vale |
|---|---|
| `$@` | o nome do alvo |
| `$<` | a primeira dependência |
| `$^` | todas as dependências, sem repetições |

Só existem **dentro de uma receita**.

## $@ — o alvo

    $(NAME): $(OBJS)
    →   $(CC) $^ -o $@

`$@` vale `programa`. Dá o mesmo resultado que `$(NAME)`, e é melhor por duas
razões.

**Elimina a causa número um de relink.** Com `-o $@`, é impossível o alvo
chamar-se uma coisa e a receita produzir outra.

**É a única forma numa regra de padrão.** Uma regra que serve muitos alvos não
tem um nome fixo para escrever.

## $< — a primeira dependência

    main.o: main.c libft.h
    →   $(CC) $(CFLAGS) -c $< -o $@

`$<` vale `main.c`. O `libft.h` está na lista para o make saber quando
recompilar, mas não entra na linha de compilação — e não deve: um header não se
compila.

**A ordem das dependências importa aqui.** `main.o: libft.h main.c` compilaria o
header, o que dá erro. O `.c` tem de vir em primeiro lugar.

## $^ — todas

    $(NAME): $(OBJS)
    →   $(CC) $^ -o $@

`$^` expande-se para a lista inteira, separada por espaços, com duplicados
removidos.

**Cuidado:** se a regra de ligação também listar headers como dependências, o
`$^` inclui-os, e passar um `.h` ao linker dá erro. Por isso a regra de ligação
depende de `$(OBJS)` e não de `$(SRCS)`.

## As outras

| variável | vale |
|---|---|
| `$+` | todas as dependências, **com** duplicados |
| `$?` | só as dependências mais recentes que o alvo |
| `$*` | a parte que o `%` capturou numa regra de padrão |

O `$*` é útil quando precisas do nome sem extensão:

    %.o: %.c
    →   @echo A compilar $*

## Porque é que vale a pena o hábito

Escrever `-o $@` em vez de `-o $(NAME)` não poupa nada hoje. Poupa quando passas
para as regras de padrão, onde não há alternativa — e evita que tenhas de
reescrever as receitas todas nessa altura.
