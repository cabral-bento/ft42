# Redirecionar entrada e saída

## Os três canais

Todo o programa nasce com três canais abertos:

| número | nome | para que serve |
|---|---|---|
| 0 | stdin | entrada |
| 1 | stdout | resultados |
| 2 | stderr | mensagens de erro |

Por omissão, o 0 está ligado ao teclado e o 1 e o 2 ao ecrã. Redirecionar é
ligá-los a outra coisa.

## Os operadores

| operador | faz |
|---|---|
| `>` | manda o stdout para um ficheiro, **apagando** o que lá estava |
| `>>` | manda o stdout para o fim do ficheiro |
| `<` | lê o stdin de um ficheiro |
| `2>` | manda o stderr para um ficheiro |
| `2>&1` | manda o stderr para onde o stdout está a ir |

## > apaga, >> acrescenta

    echo linha1 > f.txt      f.txt tem uma linha
    echo linha2 > f.txt      f.txt tem uma linha (a primeira perdeu-se)
    echo linha3 >> f.txt     f.txt tem duas linhas

O `>` trunca o ficheiro a zero bytes **antes** de escrever. É a causa de muita
perda de trabalho.

Hábito útil: quando estás a construir um comando com `>`, corre-o primeiro sem
redireção nenhuma e vê no ecrã o que ia ser escrito.

## < e a diferença que importa

    cat f.txt       o cat recebe um nome e abre o ficheiro ele próprio
    cat < f.txt     a shell abre o ficheiro e entrega-o já aberto

O resultado parece igual, mas a mecânica não é — e isso explica uma coisa que
confunde:

    wc -l f.txt       imprime "3 f.txt"
    wc -l < f.txt     imprime "3"

Quando dás o nome, o `wc` sabe o nome e mostra-o, porque pode estar a contar
vários ficheiros. Com `<`, recebe um canal anónimo e não tem nome para mostrar.

A forma com `<` funciona com qualquer comando que leia do stdin, mesmo os que
não aceitam nomes de ficheiros — o `tr`, por exemplo.

## Separar os erros

    cat existe.txt naoexiste.txt 2> erros.txt

O conteúdo vai para o ecrã; a mensagem de erro vai para o ficheiro.

A separação existe por uma razão prática: **num pipe, só o stdout viaja**. Assim
processas os resultados sem que as mensagens de erro se misturem com eles, e
continuas a vê-las.

Para juntar os dois no mesmo sítio:

    comando > tudo.txt 2>&1

**A ordem importa.** `2>&1` significa "manda o canal 2 para onde o canal 1 está
a ir **neste momento**", por isso tem de vir depois do `> tudo.txt`. Invertido,
os erros ainda iam para o ecrã.

## /dev/null — o buraco negro

    comando 2> /dev/null

`/dev/null` descarta tudo o que recebe. É a forma de silenciar erros sem criar
ficheiros.

Usa-o com juízo. Silenciar erros é esconder informação, e quando um script não
funciona e não diz porquê, normalmente é porque alguém pôs um `2> /dev/null`
onde não devia.
