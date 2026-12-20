# Ligar comandos com pipes

## A ideia mais importante da shell

    ls | wc -l

A barra vertical liga a saída de um comando à entrada do seguinte. Os dois correm
ao mesmo tempo e nenhum ficheiro é criado.

É isto que torna a shell poderosa: cada comando faz uma coisa simples, e os pipes
combinam-nos. Em vez de um programa gigante que faz tudo, encadeias pequenos que
fazem pouco.

## Como se lê um pipeline

    grep ERRO registo.txt | cut -d' ' -f1 | sort | uniq -c | sort -rn | head -3

Lê-se da esquerda para a direita, como uma linha de montagem:

1. `grep ERRO` — fica só com as linhas que interessam
2. `cut -d' ' -f1` — extrai o primeiro campo
3. `sort` — junta os iguais
4. `uniq -c` — conta cada grupo
5. `sort -rn` — ordena pela contagem, maior primeiro
6. `head -3` — fica com os três primeiros

## Como se constrói um pipeline

**Por partes.** Corre o primeiro comando e olha para o resultado. Acrescenta o
segundo e olha outra vez. Só depois o terceiro.

Escrever seis comandos de uma vez e tentar descobrir o que está mal é muito mais
difícil do que parece, e é o erro mais comum de quem começa.

## Os comandos que se combinam bem

| comando | faz |
|---|---|
| `grep` | filtra linhas |
| `sort` | ordena |
| `uniq` | remove repetidos **seguidos** |
| `wc -l` | conta linhas |
| `head` / `tail` | as primeiras / últimas |
| `cut` | extrai colunas por separador |
| `tr` | troca ou apaga caracteres |
| `sed` | substitui texto |
| `awk` | trabalha com campos |

## A receita que vais usar sempre

    sort f | uniq -c | sort -rn

"o que aparece mais vezes". O `sort` junta os iguais porque o `uniq` só vê
repetidos seguidos; o `uniq -c` conta; o `sort -rn` ordena pela contagem.

O `-n` é indispensável: sem ele a ordenação é alfabética e `9` vem depois de `10`.

## Só o stdout viaja

Um pipe liga o **stdout** ao stdin. O stderr continua a ir para o ecrã.

Isso é deliberado e útil: as mensagens de erro não contaminam os dados que estás
a processar. Se quiseres que também viajem:

    comando 2>&1 | grep algo

## Os programas adaptam-se

O `ls` imprime em colunas quando fala para um terminal e um nome por linha quando
fala para um pipe. Não é mágica: os programas conseguem saber se a saída é um
terminal, e muitos mudam de formato.

É por isso que `ls | wc -l` dá o número certo de ficheiros.
