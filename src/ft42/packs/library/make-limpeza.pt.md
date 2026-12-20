# Makefile: clean, fclean e re

## A convenção da 42

| alvo | apaga |
|---|---|
| `clean` | os objectos (`.o`) |
| `fclean` | os objectos **e** o alvo final |
| `re` | tudo, e reconstrói |

## clean

    clean:
    →   rm -f $(OBJS)

**O `-f` é importante.** Sem ele, o `rm` falha quando o ficheiro não existe, o
make vê um comando falhado e pára com erro. E `make clean` duas vezes seguidas é
uma coisa perfeitamente normal de fazer.

O `clean` deixar o executável parece estranho, mas tem lógica: serve para
libertar espaço ou forçar uma recompilação, mantendo um binário que funciona.

## fclean

    fclean: clean
    →   rm -f $(NAME)

O `fclean` **depende** do `clean`, por isso o make corre o `clean` primeiro e o
`fclean` só apaga o que falta. Isto evita repetir a lista de objectos em dois
sítios — e listas repetidas desalinham-se sempre.

O `f` vem de *full*.

**O teste do fclean:** depois de `make && make fclean`, o `git status` tem de
estar tão limpo como estava antes. Se sobrar alguma coisa, o `fclean` está
incompleto.

## re

    re: fclean all

Sem receita: as duas dependências fazem o trabalho.

**Um aviso que vale a pena saber.** O make pode construir dependências em
paralelo (`make -j`), e nesse caso isto é uma corrida: o `all` pode começar antes
de o `fclean` acabar e apagar o que já foi construído.

Com `make -j` parte-se de forma não determinística — às vezes funciona, às vezes
não. A versão robusta força a ordem:

    re:
    →   $(MAKE) fclean
    →   $(MAKE) all

Para a 42, `re: fclean all` é aceite e é o que quase todos escrevem. Mas se um
dia vires um `re` a falhar de forma aleatória, já sabes porquê.

## Não te esqueças do bónus

Se o projeto tem uma parte bónus com fontes próprias, o `clean` tem de apagar
**os objectos das duas listas**:

    clean:
    →   rm -f $(OBJS) $(BONUS_OBJS)

É um esquecimento comum: fazes `make bonus`, depois `make clean`, e ficam os
`.o` do bónus para trás.

## E nas subpastas

Se o projeto usa um subprojeto, o `clean` e o `fclean` têm de descer a ele:

    clean:
    →   rm -f $(OBJS)
    →   $(MAKE) -C libft clean

Senão o `fclean` deixa o `libft.a` e os `.o` do libft atrás.

## Declara-os como .PHONY

Nenhum destes alvos produz um ficheiro com o seu nome, e isso traz um problema
que o `.PHONY` resolve.
