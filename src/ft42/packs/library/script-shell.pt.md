# Escrever um script de shell

## Os três passos

Um script é um ficheiro com comandos dentro.

**1. Escrever**, com o shebang na primeira linha:

    #!/bin/bash
    echo ola

**2. Dar permissão:**

    chmod +x correr.sh

**3. Correr:**

    ./correr.sh

## O shebang

`#!/bin/bash` diz ao sistema qual programa interpreta o ficheiro. Os dois
caracteres `#!` têm de ser os **primeiros** do ficheiro, sem espaço antes.

Sem shebang, o comportamento depende de quem chama o script. Põe-no sempre.

## Argumentos

| variável | é |
|---|---|
| `$0` | o nome do próprio script |
| `$1`, `$2`, … | o primeiro, segundo, … argumento |
| `$#` | quantos argumentos foram passados |
| `"$@"` | todos, cada um separado |
| `"$*"` | todos, como uma só palavra |

Usa quase sempre `"$@"`: preserva cada argumento intacto, mesmo com espaços.

## Condições

    if [ -f "$1" ]; then
        echo existe
    else
        echo "nao existe"
    fi

**Os espaços dentro dos parêntesis rectos são obrigatórios.** `[` não é
sintaxe: é um **comando**. `[ -f x ]` é o comando `[` com os argumentos `-f`,
`x` e `]`. Por isso `[-f "$1"]` dá `command not found`, e é o erro mais comum de
quem começa a escrever scripts.

Testes de ficheiros:

| teste | verdadeiro quando |
|---|---|
| `-f f` | existe e é ficheiro normal |
| `-d f` | existe e é pasta |
| `-e f` | existe, seja o que for |
| `-r`, `-w`, `-x` | é legível, escrevível, executável |

Testes de texto e números:

| teste | compara |
|---|---|
| `[ "$a" = "$b" ]` | textos iguais |
| `[ "$a" -eq "$b" ]` | números iguais |
| `-lt -gt -le -ge -ne` | menor, maior, … |
| `[ -z "$a" ]` | vazio |
| `[ -n "$a" ]` | não vazio |

E `fi` é `if` ao contrário. O mesmo truque aparece noutros sítios.

## Ciclos

    for n in 1 2 3 4 5; do
        echo "$n"
    done

A lista pode vir de muitos sítios: literal, de um padrão (`for f in *.txt`), de
um comando (`for n in $(seq 1 5)`), ou dos argumentos (`for a in "$@"`).

Para ler um ficheiro linha a linha:

    while IFS= read -r linha; do
        echo "$linha"
    done < ficheiro

Os três detalhes não são decoração: `IFS=` impede que os espaços do início e do
fim sejam cortados, `-r` impede a interpretação de barras invertidas, e
`done < ficheiro` alimenta o `read` a cada volta. Escreve-se sempre assim.

## Códigos de saída

Todo o comando devolve um número: `0` é sucesso, qualquer outro é falha. Fica em
`$?`.

    comando && echo ok        corre o echo só se teve sucesso
    comando || echo falhou    corre o echo só se falhou

E no teu script, `exit 1` termina com erro.

## Três hábitos que fazem a diferença

**Valida os argumentos primeiro.** `[ "$#" -ne 1 ]` antes de tocar em `$1`.

**Erros vão para o stderr:** `echo "erro: ..." >&2`. Assim quem redirecionar a
saída continua a ver os erros.

**Põe `set -euo pipefail` depois do shebang.** Para no primeiro erro (`-e`),
recusa variáveis não definidas (`-u`), e deteta falhas no meio de um pipe
(`-o pipefail`). Transforma falhas silenciosas em falhas visíveis.
