# Variáveis de shell e ambiente

## Ler e definir

    nome=valor          definir
    echo "$nome"        ler

**Sem espaços em volta do `=`.** `nome = valor` é lido como o comando `nome` com
dois argumentos, e dá `command not found`. É o erro mais comum.

## As que já existem

| variável | contém |
|---|---|
| `HOME` | a tua pasta pessoal |
| `USER` | o teu nome de utilizador |
| `PWD` | a pasta actual |
| `PATH` | onde a shell procura programas |
| `SHELL` | qual shell estás a usar |

Para ver todas: `env`.

## Põe sempre aspas

    echo "$nome"        correcto
    echo $nome          arriscado

Se o valor tiver espaços, sem aspas a shell parte-o em vários argumentos. Com um
ficheiro chamado `o meu ficheiro.txt`:

    f="o meu ficheiro.txt"
    rm $f               tenta apagar três ficheiros: "o", "meu", "ficheiro.txt"
    rm "$f"             apaga o ficheiro certo

Isto é a origem de uma quantidade enorme de bugs em scripts, e a regra é simples:
**aspas duplas em todas as expansões de variáveis**, sempre.

## Aspas simples e duplas

| forma | expande variáveis? |
|---|---|
| `"$nome"` | sim |
| `'$nome'` | não — imprime literalmente `$nome` |

As aspas simples são úteis quando queres que o `$` chegue intacto a outro
programa — por exemplo num padrão de `grep` ou num `awk`.

## Os parênteses

    $nome       funciona
    ${nome}     também, e é obrigatório quando há texto a seguir

    f=relatorio
    echo "$f_final"      procura a variável "f_final" — vazia
    echo "${f}_final"    imprime "relatorio_final"

## Capturar a saída de um comando

    total=$(ls | wc -l)
    echo "Ha $total ficheiros"

`$(comando)` corre o comando e substitui a expressão pela sua saída. Chama-se
*command substitution*.

As mudanças de linha do fim são removidas, o que normalmente é o que queres.

Vais ver a forma antiga `` `comando` `` em scripts velhos. Faz o mesmo, mas não
se pode aninhar e confunde-se com aspas. Usa `$( )`.

## Aritmética

    n=$((n + 1))
    metade=$((total / 2))

`$(( ))` faz contas com **inteiros**. Para decimais é preciso o `bc` ou o `awk` —
a shell não tem vírgula flutuante.

## export e os processos filhos

    nome=valor          só esta shell a vê
    export nome=valor   os programas que ela lançar também

Sem `export`, a variável é local à shell. Com `export`, entra no **ambiente** e é
herdada por tudo o que correres a partir dali.

É por isso que se chama "variável de ambiente": é a parte que viaja para os
filhos.
