# Procurar texto e ficheiros

## Dois comandos, duas perguntas diferentes

    grep    procura DENTRO de ficheiros
    find    procura ficheiros

É a distinção que mais confunde no início. "Onde está a palavra TODO?" é `grep`.
"Onde está o ficheiro main.c?" é `find`.

## grep

    grep padrao ficheiro
    ls | grep .txt

Imprime as linhas que correspondem.

As opções que vale a pena saber de cor:

| opção | faz |
|---|---|
| `-i` | ignora maiúsculas e minúsculas |
| `-v` | inverte: mostra o que **não** corresponde |
| `-n` | mostra o número da linha |
| `-c` | conta em vez de mostrar |
| `-w` | só palavras inteiras |
| `-r` | desce pelas subpastas |

A combinação do dia a dia:

    grep -rn TODO .

procura em tudo a partir daqui e mostra ficheiro e linha, para poderes saltar
directamente para lá.

## Expressões regulares, o mínimo

| símbolo | significa |
|---|---|
| `^` | início da linha |
| `$` | fim da linha |
| `.` | um caractere qualquer |
| `*` | zero ou mais do anterior |
| `[abc]` | um destes |

    grep -v '^#' config.txt

mostra as linhas que não **começam** por `#`. Sem o `^`, também escondia
`porta=80 # comentário`, que é configuração e não comentário.

**Põe o padrão entre aspas simples.** Senão a shell tenta interpretar os
símbolos antes de o `grep` os ver.

## find

    find . -name '*.txt'
    find . -type d
    find /tmp -size +1M

A forma é `find <onde> <condições>`.

| condição | filtra |
|---|---|
| `-name 'padrão'` | pelo nome |
| `-type f` / `-type d` | ficheiros / pastas |
| `-size +1M` | maiores que 1 MB |
| `-mtime -7` | modificados nos últimos 7 dias |
| `-empty` | vazios |

A ordem em que o `find` percorre a árvore não é garantida. Quando precisas de
resultado previsível, acrescenta `| sort`.

## Juntar os dois

    find . -name '*.c' | xargs grep -n TODO

O `xargs` transforma linhas da entrada em argumentos de um comando. Resolve o
desencontro entre comandos que leem do stdin e comandos que só aceitam
argumentos.

Com nomes que podem ter espaços, a forma segura usa o byte zero como separador:

    find . -name '*.c' -print0 | xargs -0 grep -n TODO
