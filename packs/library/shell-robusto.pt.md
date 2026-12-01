# Guiões robustos

## o que é

A diferença entre um guião que funciona na tua máquina e um guião em que se
pode confiar. São meia dúzia de hábitos: falhar cedo, citar tudo, limpar o que
se cria, e não confiar em nomes de ficheiro.

## como se escreve

    #!/bin/bash
    set -euo pipefail              as três linhas de defesa
    IFS=$'\n\t'                    sem o espaço como separador

    set -e      para no primeiro comando que falhe
    set -u      erro ao usar uma variável não definida
    set -o pipefail   um pipe falha se QUALQUER parte falhar
    set -x      mostra cada comando antes de o correr (depuração)

    trap 'rm -rf "$tmp"' EXIT      corre à saída, aconteça o que acontecer
    trap 'echo interrompido' INT   Ctrl-C

    tmp=$(mktemp -d)               pasta temporária com nome único
    exec > registo.txt 2>&1        redirecciona o resto do guião
    exec 3> saida.txt              abre o descritor 3
    echo x >&3                     escreve nele
    comando 2>&1                   stderr para onde o stdout vai
    comando >/dev/null 2>&1        cala tudo

    comando &                      em segundo plano
    wait                           espera por todos os filhos
    timeout 5 comando              mata-o depois de 5 segundos
    find ... -print0 | xargs -0 -P4 cmd    quatro em paralelo

## como funciona

**`set -e` para no primeiro erro.** Sem ele, um guião continua alegremente
depois de um `cd` que falhou — e o `rm -rf *` da linha seguinte corre na pasta
errada. É a linha que separa um guião de um acidente.

Tem limites conhecidos: não dispara dentro de um `if`, nem à esquerda de um
`&&`, nem num comando cujo valor é testado. E não dispara no meio de um pipe —
para isso é o `pipefail`.

**`set -u` recusa variáveis não definidas.** `rm -rf "$PASTA/"` com a variável
vazia é `rm -rf /`. Com `set -u`, o guião pára antes. É a protecção mais barata
que existe.

**`set -o pipefail` conta as falhas do meio do pipe.** Sem ele,
`comando_que_falha | tee f` devolve o código do `tee`, que correu bem — e o
guião acha que tudo correu bem.

**`IFS` é o que a shell usa para partir palavras.** Por omissão inclui o
espaço, e é por isso que uma linha com espaços se parte em palavras. Pôr
`IFS=$'\n\t'` no topo faz os ciclos percorrerem **linhas**, não palavras.

**O `trap` garante a limpeza.** `trap 'rm -rf "$tmp"' EXIT` corre quando o
guião acaba — bem, mal, ou interrompido. É o `defer` do Go e o `finally` do
Python, e é a única forma de não deixar ficheiros temporários atrás.

**O `mktemp` cria com nome único e permissões fechadas.** Escrever em
`/tmp/meu-ficheiro` é um risco: outro processo pode já ter criado um link com
esse nome a apontar para outro sítio. O `mktemp` não tem esse problema.

**Um nome de ficheiro pode ter espaços, mudanças de linha e um `-` no início.**
É por isso que `find -print0 | xargs -0` existe, e por isso que `rm ./"$f"` (com
o `./`) é mais seguro do que `rm "$f"` quando o nome pode começar por `-`.

**Um guião deve ser idempotente.** Correr duas vezes deve dar o mesmo
resultado: `mkdir -p` em vez de `mkdir`, `rm -f` em vez de `rm`, verificar antes
de criar. É o que permite voltar a correr depois de uma falha a meio.

**Um guião que lê de outro programa não pode esperar para sempre.** O `timeout`
é o que impede um guião de integração contínua de ficar pendurado uma noite.

**`set -x` é a forma de depurar.** Mostra cada comando com as variáveis já
expandidas — o que é exactamente o que se quer ver quando «a variável devia ter
o caminho».

## exemplos

O topo de qualquer guião que vá para produção:

    #!/bin/bash
    set -euo pipefail
    IFS=$'\n\t'

Uma pasta temporária que se limpa sozinha:

    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT

    cp dados.csv "$tmp/"
    processar "$tmp/dados.csv" > resultado.txt
    # a limpeza acontece aqui, aconteça o que acontecer

Percorrer ficheiros de forma segura, com nomes estranhos:

    find . -name '*.txt' -print0 | while IFS= read -r -d '' f; do
        echo "a tratar: $f"
    done

Guardar tudo o que o guião escreve num registo, sem mexer no resto:

    exec > >(tee registo.txt) 2>&1

Um valor obrigatório, com mensagem própria:

    : "${DESTINO:?define o DESTINO antes de correr}"

Correr quatro coisas ao mesmo tempo e esperar por todas:

    for f in *.c; do
        gcc -c "$f" &
    done
    wait

Não esperar para sempre por um programa que pode pendurar:

    if ! timeout 10 ./programa_lento; then
        echo "demorou demasiado" >&2
        exit 1
    fi

Um guião idempotente: correr duas vezes é seguro:

    mkdir -p "$destino"
    rm -f "$destino/antigo.txt"
    cp "$origem" "$destino/"

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| guião sem `set -e` | continua depois de um erro | `set -euo pipefail` |
| `rm -rf "$PASTA/"` | com a variável vazia, apaga a raiz | `set -u`, ou `${PASTA:?}` |
| `cd "$d"` sem verificar | o resto corre na pasta errada | `cd "$d" \|\| exit 1` |
| `tmp=/tmp/meu` | colisões e links maliciosos | `tmp=$(mktemp -d)` |
| temporários sem `trap` | lixo deixado atrás a cada falha | `trap ... EXIT` |
| `falha \| tee f` sem `pipefail` | o guião acha que correu bem | `set -o pipefail` |
| `for f in $(ls)` | parte nomes com espaços | `for f in *` |
| `comando &` sem `wait` | o guião acaba antes dos filhos | `wait` |
| `set -e` e `(( i++ ))` com `i=0` | o guião pára, sem erro visível | `i=$(( i + 1 ))` |

## ver também

- **guiões de shell** — a linguagem, antes da disciplina
- **redirecção** — os descritores e o `2>&1`
- **encontrar, arquivar e comparar ficheiros** — o `find -print0` e o `xargs -0`
- **processos e sinais** — o que o `trap` apanha
- **Python: excepções** — o `try/finally` que faz o mesmo que o `trap`
