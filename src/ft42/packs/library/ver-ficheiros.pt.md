# Ver o conteúdo de um ficheiro

## cat — despejar no ecrã

    cat notas.txt

Imprime o ficheiro todo e devolve-te a prompt.

O nome vem de **concatenate**: dá-lhe vários ficheiros e ele imprime-os em
sequência.

    cat parte1.txt parte2.txt

É isso que o torna útil em pipes, e é também por isso que `cat` sozinho num
ficheiro grande enche o ecrã sem forma de voltar atrás.

## less — para ficheiros grandes

    less ficheiro-grande.txt

Abre um visualizador onde podes navegar:

| tecla | faz |
|---|---|
| setas, PageUp/PageDown | mover |
| `/palavra` | procurar para a frente |
| `n` | próxima ocorrência |
| `G` | ir ao fim |
| `g` | ir ao início |
| `q` | **sair** |

O `q` é a tecla que mais falta a quem começa. Se ficaste preso num ecrã que não
responde a Ctrl+C, tenta `q`.

O `man` usa o `less`, por isso estas teclas servem também para ler manuais.

## head e tail — só as pontas

    head -5 ficheiro       as 5 primeiras linhas
    tail -5 ficheiro       as 5 últimas

Sem número, mostram 10.

O `tail -f` segue um ficheiro em tempo real e imprime as linhas novas à medida
que aparecem. É assim que se vê um registo de erros enquanto um programa corre.

## wc — contar

    wc -l ficheiro     linhas
    wc -w ficheiro     palavras
    wc -c ficheiro     bytes

Um detalhe que confunde: `wc -l ficheiro` imprime o número **e o nome**, porque
pode estar a contar vários ficheiros. Para só o número, usa-se a redireção de
entrada: `wc -l < ficheiro`.

## Quando o ficheiro não é texto

`cat` num ficheiro binário despeja bytes que o terminal tenta interpretar como
caracteres de controlo, e o resultado é um terminal com as cores trocadas ou a
imprimir lixo.

Se acontecer, o comando `reset` devolve o terminal ao normal.

Para espiar um binário com segurança: `file ficheiro` diz o que é, e `xxd
ficheiro | head` mostra os bytes em hexadecimal.
