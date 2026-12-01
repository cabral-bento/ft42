# sed e awk

## o que é

Os dois filtros que têm **lógica** dentro. O `sed` edita um fluxo de texto linha
a linha; o `awk` parte cada linha em campos e corre um programa sobre eles. São
a resposta quando o `grep` e o `cut` já não chegam.

## como se escreve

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

## como funciona

**O `sed` trabalha linha a linha e não guarda nada.** Lê uma linha, aplica os
comandos, escreve, esquece. É isso que o torna capaz de processar um ficheiro de
qualquer tamanho — e é também porque não sabe somar nem contar.

**No `s/a/b/`, o `a` é uma expressão regular e o `b` não é.** No lado direito só
contam o `&` (tudo o que casou), os `\1`…`\9` (os grupos) e o `\n`.

**O `g` não é «global no ficheiro», é «global na linha».** Sem ele, `sed` troca
uma vez por linha. É o erro mais comum do `sed`.

**O delimitador não tem de ser `/`.** `sed 's|/usr/bin|/opt/bin|'` evita o
inferno de barras escapadas em caminhos. Qualquer caractere serve depois do `s`.

**O `-n` cala a impressão automática.** `sed -n '/x/p'` imprime só o que casa —
sem o `-n`, imprimiria tudo e as linhas que casam duas vezes.

**O `-i` muda o ficheiro no lugar, e não tem como voltar atrás.** A disciplina é
correr primeiro sem o `-i`, ver a saída, e só depois acrescentá-lo. (No macOS o
`-i` exige um argumento: `sed -i '' ...`.)

**O `awk` é uma linguagem.** Tem variáveis, condições, ciclos, funções e arrays
associativos. O programa é `padrão { acção }`, e **qualquer um dos dois pode
faltar**: sem padrão corre em todas as linhas, sem acção imprime a linha.

**Os campos são `$1`, `$2`, …, e `$0` é a linha toda.** O `NF` é quantos campos
há, e `$NF` é o último. O `NR` é o número da linha.

**O separador do `awk` por omissão é «espaço em branco», com repetidos a contar
como um.** É nisso que ele ganha ao `cut`: numa saída alinhada com espaços
variáveis, `awk '{print $3}'` funciona e `cut -f3` não.

**O `BEGIN` corre antes da primeira linha e o `END` depois da última.** É no
`END` que se imprimem somas, médias e contagens — e é isso que o `sed` não
consegue fazer.

**Os arrays do `awk` são associativos.** `c[$1]++` conta por chave sem declarar
nada, e é a forma mais curta de agrupar na shell.

**Qual escolher:** se é procurar, `grep`. Se é trocar texto, `sed`. Se tem
campos, contas ou condições, `awk`. E se precisa de estruturas de dados a
sério, já é Python — um `awk` de trinta linhas é um programa escrito no sítio
errado.

## exemplos

Trocar em todas as linhas, e só na terceira:

    sed 's/erro/ERRO/g' registo.txt
    sed '3s/erro/ERRO/' registo.txt

Tirar o cabeçalho e as linhas vazias:

    sed '1d;/^$/d' dados.csv

Citar um texto, pondo `> ` no início de cada linha:

    sed 's/^/> /' mensagem.txt

Trocar a ordem de dois campos com grupos:

    echo "ana,30" | sed 's/\(.*\),\(.*\)/\2,\1/'
    30,ana

O segundo campo de um CSV, e o último de qualquer linha:

    awk -F, '{print $2}' dados.csv
    awk '{print $NF}' dados.txt

Somar uma coluna, e tirar a média:

    awk '{s += $2} END {print s}' notas.txt
    awk '{s += $2} END {print s / NR}' notas.txt

Só as linhas que cumprem uma condição, com os campos no sítio:

    awk -F, '$2 >= 10 {print $1}' notas.csv

Contar por chave — o `sort | uniq -c` do `awk`, numa passagem:

    awk '{c[$1]++} END {for (k in c) print c[k], k}' acessos.txt | sort -rn

Um relatório com cabeçalho e total:

    awk -F, 'BEGIN {print "nome nota"} {print $1, $2; s += $2}
             END {print "total", s}' notas.csv

Formatar com largura, como o `printf` do C:

    awk '{printf "%-10s %5.2f\n", $1, $2}' dados.txt

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `sed 's/a/b/'` para trocar tudo | troca uma por linha | `sed 's/a/b/g'` |
| `sed 's/\/usr\/bin/x/'` | ilegível | `sed 's\|/usr/bin\|x\|'` |
| `sed -n 's/a/b/'` | não imprime nada | `sed 's/a/b/'`, ou `-n` com `p` |
| `sed -i` sem ver primeiro | ficheiro estragado, sem volta | correr sem `-i` antes |
| `awk '{print $1}'` num CSV | o campo é a linha toda | `awk -F,` |
| `awk '{s += $2}'` sem `END` | não imprime nada | o `print` vai no `END` |
| `awk "{print \$1}"` com aspas duplas | a shell come o `$1` | aspas simples |
| um `awk` de trinta linhas | ninguém o relê | um programa em Python |

## ver também

- **os filtros de texto da shell** — o `grep`, o `cut` e o `sort`, que vêm antes
- **expressões regulares** — a linguagem do lado esquerdo do `s///`
- **ligar comandos com pipes** — onde estes dois vivem
- **Python: texto e formatação** — quando o `awk` já não é o sítio
- **guiões de shell** — onde se guarda um pipeline que vale a pena repetir
