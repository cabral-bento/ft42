# Padrões e expansão na shell

## Quem expande é a shell

    ls *.txt

A shell olha para a pasta, encontra `a.txt` e `b.txt`, e corre na verdade
`ls a.txt b.txt`. **O `ls` nunca vê o asterisco.**

Isto chama-se *globbing* e perceber quem faz o trabalho explica tudo o resto.

## Os padrões

| padrão | corresponde a |
|---|---|
| `*` | qualquer sequência, incluindo vazia |
| `?` | exactamente um caractere |
| `[abc]` | um de `a`, `b` ou `c` |
| `[0-9]` | um dígito |
| `[a-z]` | uma minúscula |
| `[!abc]` | qualquer um **excepto** esses |

Combinam-se: `log[0-9].txt` corresponde a `log1.txt` mas não a `log10.txt` nem a
`logA.txt`.

## O que o * não faz

**Não atravessa barras.** `*.c` não encontra `src/a.c`. Para isso precisas de
`*/*.c` ou do `find`.

**Não vê nomes escondidos.** `*` não corresponde a nomes que começam por ponto.
É deliberado: senão `rm *` apagaria configurações.

## Quando nada corresponde

    $ ls *.xyz
    ls: cannot access '*.xyz': No such file or directory

A shell não encontrou nada, por isso deixou o `*.xyz` literal e o `ls`
queixou-se de um ficheiro com esse nome. Não é um erro do `ls` — é a expansão que
não teve nada para expandir.

## Por isso o find precisa de aspas

    find . -name '*.txt'       correcto
    find . -name *.txt         arriscado

No segundo caso a shell expande o `*.txt` **antes** de o `find` o receber, e o
`find` fica com uma lista de nomes em vez de um padrão. Às vezes funciona por
acaso; quase sempre não.

A regra: quando queres que o programa receba o asterisco, põe aspas.

## Chaves — expansão sem olhar ao disco

    echo {a,b,c}.txt        a.txt b.txt c.txt
    echo ficheiro{1..5}     ficheiro1 ficheiro2 ... ficheiro5
    mkdir -p projeto/{src,include,obj}

As chaves são diferentes do `*`: **não verificam se os ficheiros existem**.
Geram texto. É por isso que servem para criar coisas, enquanto o `*` só serve
para encontrar.

## Verificar antes de apagar

Antes de `rm` com um padrão, corre o mesmo padrão com `ls`:

    ls *.tmp        olha para o que apareceu
    rm *.tmp        só depois

Custa dois segundos e evita o tipo de erro que não tem volta.
