# The shell's text filters

## what it is

Programs that read lines, transform them and write lines. Each does one thing;
pipes combine them. It is the central idea of Unix, and with half a dozen of
them you answer almost every question about a text file.

## how you write it

    grep -c PADRAO f        quantas linhas casam
    grep -o PADRAO f        só a parte que casa, uma por linha
    grep -w palavra f       palavra inteira, não um pedaço
    grep -n PADRAO f        com o número da linha
    grep -E 'a|b' f         expressão regular estendida
    grep -rl PADRAO .       que ficheiros contêm, abaixo daqui
    grep -A2 -B1 PADRAO f   com duas linhas depois e uma antes

    sort -n                 numérico (9 antes de 10)
    sort -r                 ao contrário
    sort -u                 ordena e deixa cair repetidos
    sort -t: -k3 -n         pelo 3.º campo, separado por `:`, numérico

    uniq -c                 conta repetidos SEGUIDOS
    uniq -d                 só os que se repetem
    uniq -u                 só os que aparecem uma vez

    cut -c1-5               por caracteres
    cut -d, -f2,4           por campos, com separador

    tr a-z A-Z              troca caracteres
    tr -d '\r'              apaga
    tr -s ' '               esmaga repetidos num só

    wc -l  -w  -c           linhas, palavras, caracteres
    head -5   tail -5       as primeiras / últimas
    tail -n +3              da terceira linha até ao fim
    tee f                   escreve no ficheiro E continua o pipe
    paste a b               lado a lado, separados por tabulação
    comm -12 a b            o que está nos dois (ficheiros ordenados)
    nl                      numera as linhas
    column -t               alinha em colunas

## how it works

**They all read stdin when you give them no file.** That is what makes them
chainable: `grep x f` and `cat f | grep x` do the same, and the second can have
more things in between.

**`uniq` only sees adjacent duplicates.** It is the trap that catches everyone:
`uniq` on an unsorted file removes nothing. Hence the `sort | uniq -c` idiom,
and hence `sort -u` being the short form of "sort and drop duplicates".

**`sort` is alphabetical by default**, and alphabetically `10` comes before `9`.
That is what `-n` is for, and forgetting it is the most common mistake in any
counting pipeline.

**`sort -k` counts fields from 1**, and without `-t` the separator is
"whitespace", with leading spaces counting as part of the field. With data
separated by `:` or `,`, the `-t` is not optional.

**`cut -f` without `-d` uses the tab**, not the space. That is why `cut -f2` on
a space-separated line gives you the whole line.

**`grep -w` exists because `grep ana` also matches `banana`.** And `grep -o`
changes what comes out: instead of the line, only the part that matched — that
is what turns `grep` into an extractor.

**`tr` works on characters, not words.** `tr abc xyz` swaps `a` for `x`, `b` for
`y`, `c` for `z`, one by one. It does not replace text: that is `sed`.

**`tee` is for seeing what flows in the middle of a pipeline** without breaking
it. It is the pipeline debugger.

**Order in the pipeline changes the cost.** Filtering first and sorting after is
always cheaper than the opposite: `grep ERRO huge.log | sort` sorts few lines,
`sort huge.log | grep ERRO` sorts them all.

## examples

The most used recipe of all — "what appears most often":

    sort f | uniq -c | sort -rn | head -3

The ten most frequent words in a text:

    tr -s ' ' '\n' < texto.txt | sort | uniq -c | sort -rn | head -10

How many users have bash as their shell:

    grep -c '/bin/bash$' /etc/passwd

Just the names, from the password file:

    cut -d: -f1 /etc/passwd | sort

Sort by size, largest first, with the fields in place:

    ls -l | sort -k5 -rn

Extract every number in a file, one per line:

    grep -o '[0-9]\+' f

See the middle of a pipeline without breaking it:

    gerar | tee visto.txt | processar

What is in both files, and what is only in the first:

    comm -12 <(sort a) <(sort b)
    comm -23 <(sort a) <(sort b)

Line up an output in columns:

    printf 'a 1\nbbbb 22\n' | column -t

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `uniq f` on an unsorted file | removes nothing | `sort f \| uniq` |
| `sort` for numbers | `10` before `9` | `sort -n` |
| `cut -f2` with spaces | gives the whole line | `cut -d' ' -f2`, or `awk` |
| `grep ana` | matches `banana` | `grep -w ana` |
| `sort f \| grep x` on a huge file | sorts everything for nothing | `grep x f \| sort` |
| `tr 'ola' 'adeus'` | swaps letter by letter | `sed 's/ola/adeus/'` |
| `cat f \| grep x` | one process too many | `grep x f` |
| `wc -c` expecting characters | counts **bytes** | `wc -m` |

## see also

- **connecting commands with pipes** — what joins all of this
- **redirection** — `>`, `<` and `2>`
- **sed and awk** — when the filter needs logic
- **finding files (find)** — the same idea, for names instead of lines
- **regular expressions** — the language `grep -E` speaks
