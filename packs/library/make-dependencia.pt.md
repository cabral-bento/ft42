# Makefile: dependências e datas de ficheiros

## A ideia central do make

    programa: main.c
    →   cc -Wall -Wextra -Werror main.c -o programa

O que está depois dos dois pontos são as **dependências**: os ficheiros de que o
alvo é feito.

Com isso, o make compara as **datas de modificação**. Se `programa` existe e é
mais recente que `main.c`, não há nada a fazer:

    make: 'programa' is up to date.

Isto é **a** ideia do make. Tudo o resto é detalhe.

## Duas regras que decorrem daí

**O nome do alvo tem de ser o ficheiro que a receita cria.** Senão o make não o
encontra para comparar a data, e recompila sempre.

    prog: main.c
    →   cc main.c -o programa      ← cria "programa", não "prog"

O make procura um ficheiro chamado `prog`, nunca o encontra, e refaz a cada
execução. Chama-se *relink*.

**Correr `make` duas vezes seguidas não deve fazer nada.** É o teste mais simples
de um Makefile correcto, e é motivo de reprovação na defesa quando falha.

## Sem dependências, o alvo nunca actualiza

    programa:
    →   cc main.c -o programa

Isto **não** faz relink: um alvo sem dependências só é construído se o ficheiro
não existir.

Mas tem um problema pior, porque é silencioso: mexes no `main.c`, corres `make`,
e ele não faz nada. Compilou à primeira e depois ignora todas as tuas
alterações.

## Dependências em cadeia

    programa: main.o util.o
    main.o: main.c
    util.o: util.c

O make constrói um **grafo** e percorre-o de baixo para cima:

    programa  ←  main.o  ←  main.c
              ←  util.o  ←  util.c

Tu declaras as relações; a ordem de execução é ele que descobre. É por isso que
a ordem das regras no ficheiro não importa — só a primeira, que é o alvo por
omissão.

## Um alvo pode depender de outro alvo

    relatorio.txt: dados.txt
    dados.txt:
    →   echo 1 > dados.txt

O `dados.txt` é construído primeiro, mesmo aparecendo depois no ficheiro.

## Quando a dependência não existe

    make: *** No rule to make target 'falta.c', needed by 'programa'.  Stop.

O make pára com erro, o que é o comportamento certo: melhor falhar do que
construir sobre algo incompleto.

A mensagem é das mais úteis do make, porque diz as duas coisas — o que falta e
quem precisa dele. Num projeto grande, quase sempre é um nome mal escrito na
lista de fontes.

## Ficheiro em falta conta como antigo

O make trata um ficheiro que não existe como infinitamente antigo: tem de ser
construído. Mas **só esse**.

Apaga um `.o` ao calhas, corre `make`, e confirma que só esse volta. Se voltarem
todos, tens dependências a mais em algum sítio.
