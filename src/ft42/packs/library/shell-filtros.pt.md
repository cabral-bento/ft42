# Os filtros de texto da shell

## o que é

Programas que lêem linhas, transformam-nas e escrevem linhas. Cada um faz uma
coisa; os pipes combinam-nos. É a ideia central do Unix, e é com meia dúzia
deles que se responde a quase todas as perguntas sobre um ficheiro de texto.

## como se escreve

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

## como funciona

**Todos lêem do stdin quando não lhes dás ficheiro.** É isso que os torna
encadeáveis: `grep x f` e `cat f | grep x` fazem o mesmo, e o segundo pode ter
mais coisas no meio.

**O `uniq` só vê repetidos seguidos.** É a pegadinha que apanha todos:
`uniq` sozinho num ficheiro desordenado não remove nada. Daí o idioma
`sort | uniq -c`, e daí `sort -u` ser a forma curta de «ordena e deixa cair
repetidos».

**O `sort` é alfabético por omissão**, e alfabeticamente `10` vem antes de `9`.
O `-n` existe por isso, e esquecê-lo é o erro mais comum em qualquer
pipeline de contagem.

**O `sort -k` conta campos a partir de 1**, e sem `-t` o separador é «espaço em
branco», com os espaços iniciais a contar como parte do campo. Com dados
separados por `:` ou `,`, o `-t` não é opcional.

**O `cut -f` sem `-d` usa a tabulação**, não o espaço. É a razão pela qual
`cut -f2` numa linha separada por espaços devolve a linha inteira.

**O `grep -w` existe porque `grep ana` também casa `banana`.** E `grep -o`
muda o que sai: em vez da linha, só a parte que casou — é o que transforma o
`grep` num extractor.

**O `tr` trabalha com caracteres, não com palavras.** `tr abc xyz` troca `a`
por `x`, `b` por `y`, `c` por `z`, um a um. Não substitui texto: isso é o
`sed`.

**O `tee` serve para ver o que passa no meio de um pipeline** sem o interromper.
É a ferramenta de depuração de pipelines.

**A ordem no pipeline muda o custo.** Filtrar primeiro e ordenar depois é
sempre mais barato do que o contrário: `grep ERRO enorme.log | sort` ordena
poucas linhas, `sort enorme.log | grep ERRO` ordena todas.

## exemplos

A receita mais usada de todas — «o que aparece mais vezes»:

    sort f | uniq -c | sort -rn | head -3

As dez palavras mais frequentes de um texto:

    tr -s ' ' '\n' < texto.txt | sort | uniq -c | sort -rn | head -10

Quantos utilizadores têm bash como shell:

    grep -c '/bin/bash$' /etc/passwd

Só os nomes, do ficheiro de senhas:

    cut -d: -f1 /etc/passwd | sort

Ordenar por tamanho, do maior para o menor, com os campos no sítio:

    ls -l | sort -k5 -rn

Extrair todos os números de um ficheiro, um por linha:

    grep -o '[0-9]\+' f

Ver o meio de um pipeline sem o partir:

    gerar | tee visto.txt | processar

O que está nos dois ficheiros, e o que está só no primeiro:

    comm -12 <(sort a) <(sort b)
    comm -23 <(sort a) <(sort b)

Alinhar uma saída em colunas:

    printf 'a 1\nbbbb 22\n' | column -t

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `uniq f` num ficheiro desordenado | não remove nada | `sort f \| uniq` |
| `sort` para números | `10` antes de `9` | `sort -n` |
| `cut -f2` com espaços | devolve a linha toda | `cut -d' ' -f2`, ou `awk` |
| `grep ana` | casa `banana` | `grep -w ana` |
| `sort f \| grep x` num ficheiro enorme | ordena tudo por nada | `grep x f \| sort` |
| `tr 'ola' 'adeus'` | troca letra a letra | `sed 's/ola/adeus/'` |
| `cat f \| grep x` | um processo a mais | `grep x f` |
| `wc -c` esperando caracteres | conta **bytes** | `wc -m` |

## ver também

- **ligar comandos com pipes** — o que junta tudo isto
- **redirecção** — o `>`, o `<` e o `2>`
- **sed e awk** — quando o filtro precisa de lógica
- **encontrar ficheiros (find)** — a mesma ideia, para nomes em vez de linhas
- **expressões regulares** — a linguagem que o `grep -E` fala
