# sed and awk

## what it is

The two filters that have **logic** inside. `sed` edits a stream of text line by
line; `awk` splits each line into fields and runs a program over them. They are
the answer when `grep` and `cut` are no longer enough.

## how you write it

    sed 's/velho/novo/' f        troca a PRIMEIRA de cada linha
    sed 's/velho/novo/g' f       troca todas
    sed 's|/usr|/opt|' f         outro delimitador, para caminhos
    sed 's/\(a\)\(b\)/\2\1/' f   grupos: \1 é o primeiro
    sed -n '3p' f                só a linha 3 (o -n cala o resto)
    sed -n '/erro/p' f           só as linhas que casam
    sed '2,4d' f                 apaga as linhas 2 a 4
    sed '/^$/d' f                apaga as linhas vazias
    sed '$d' f                   apaga a última
    sed 's/^/> /' f              põe algo no início de cada linha
    sed -i 's/a/b/g' f           muda o FICHEIRO, sem saída

    awk '{print $2}' f           o segundo campo
    awk '{print $NF}' f          o último
    awk '{print NR, $0}' f       número da linha e a linha toda
    awk -F: '{print $1}' f       separador `:`
    awk '$3 > 10' f              só as linhas cuja condição é verdadeira
    awk '/erro/ {print $1}' f    padrão e acção
    awk '{s += $2} END {print s}' f          soma uma coluna
    awk 'BEGIN {print "inicio"} {...}' f     antes da primeira linha
    awk '{c[$1]++} END {for (k in c) print k, c[k]}' f    conta por chave
    awk -v n=3 '{print $n}' f    variável de fora

## how it works

**`sed` works line by line and keeps nothing.** It reads a line, applies the
commands, writes, forgets. That is what lets it process a file of any size — and
also why it cannot add up or count.

**In `s/a/b/`, the `a` is a regular expression and the `b` is not.** On the
right-hand side only `&` (everything that matched), `\1`…`\9` (the groups) and
`\n` mean anything.

**The `g` is not "global in the file", it is "global in the line".** Without it,
`sed` replaces once per line. It is the most common `sed` mistake.

**The delimiter does not have to be `/`.** `sed 's|/usr/bin|/opt/bin|'` avoids
the escaped-slash hell in paths. Any character works after the `s`.

**`-n` silences the automatic printing.** `sed -n '/x/p'` prints only what
matches — without `-n` it would print everything, and matching lines twice.

**`-i` changes the file in place, and there is no undo.** The discipline is to
run it without `-i` first, look at the output, and only then add it. (On macOS
`-i` requires an argument: `sed -i '' ...`.)

**`awk` is a language.** It has variables, conditions, loops, functions and
associative arrays. The program is `pattern { action }`, and **either can be
missing**: with no pattern it runs on every line, with no action it prints the
line.

**Fields are `$1`, `$2`, …, and `$0` is the whole line.** `NF` is how many
fields there are, and `$NF` is the last. `NR` is the line number.

**`awk`'s default separator is "whitespace", with repeats counting as one.**
That is where it beats `cut`: on output aligned with variable spaces,
`awk '{print $3}'` works and `cut -f3` does not.

**`BEGIN` runs before the first line and `END` after the last.** The `END` is
where sums, averages and counts get printed — and that is what `sed` cannot do.

**`awk`'s arrays are associative.** `c[$1]++` counts by key with no declaration,
and it is the shortest way to group in the shell.

**Which to pick:** if it is searching, `grep`. If it is replacing text, `sed`.
If there are fields, arithmetic or conditions, `awk`. And if you need real data
structures, it is already Python — a thirty-line `awk` is a program written in
the wrong place.

## examples

Replacing on every line, and only on the third:

    sed 's/erro/ERRO/g' registo.txt
    sed '3s/erro/ERRO/' registo.txt

Dropping the header and the empty lines:

    sed '1d;/^$/d' dados.csv

Quoting a text, putting `> ` at the start of each line:

    sed 's/^/> /' mensagem.txt

Swapping two fields with groups:

    echo "ana,30" | sed 's/\(.*\),\(.*\)/\2,\1/'
    30,ana

The second field of a CSV, and the last of any line:

    awk -F, '{print $2}' dados.csv
    awk '{print $NF}' dados.txt

Summing a column, and taking the average:

    awk '{s += $2} END {print s}' notas.txt
    awk '{s += $2} END {print s / NR}' notas.txt

Only the lines that meet a condition, with the fields in place:

    awk -F, '$2 >= 10 {print $1}' notas.csv

Counting by key — `awk`'s `sort | uniq -c`, in one pass:

    awk '{c[$1]++} END {for (k in c) print c[k], k}' acessos.txt | sort -rn

A report with a header and a total:

    awk -F, 'BEGIN {print "nome nota"} {print $1, $2; s += $2}
             END {print "total", s}' notas.csv

Formatting with widths, like C's `printf`:

    awk '{printf "%-10s %5.2f\n", $1, $2}' dados.txt

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `sed 's/a/b/'` to replace everything | replaces once per line | `sed 's/a/b/g'` |
| `sed 's/\/usr\/bin/x/'` | unreadable | `sed 's\|/usr/bin\|x\|'` |
| `sed -n 's/a/b/'` | prints nothing | `sed 's/a/b/'`, or `-n` with `p` |
| `sed -i` without looking first | file ruined, no undo | run without `-i` first |
| `awk '{print $1}'` on a CSV | the field is the whole line | `awk -F,` |
| `awk '{s += $2}'` with no `END` | prints nothing | the `print` goes in `END` |
| `awk "{print \$1}"` with double quotes | the shell eats the `$1` | single quotes |
| a thirty-line `awk` | nobody re-reads it | a program in Python |

## see also

- **the shell's text filters** — `grep`, `cut` and `sort`, which come first
- **regular expressions** — the language on the left of `s///`
- **connecting commands with pipes** — where these two live
- **Python: text and formatting** — when `awk` is no longer the place
- **shell scripts** — where you keep a pipeline worth repeating
