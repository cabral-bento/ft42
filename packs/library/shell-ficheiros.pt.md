# Encontrar, arquivar e comparar ficheiros

## o que é

As operações sobre ficheiros **como objectos** — nome, tamanho, data,
permissões — em vez de sobre o texto que têm dentro. É o `find` e a sua família:
o que procura, o que executa, o que arquiva e o que compara.

## como se escreve

    find . -name '*.c'            por nome, com glob (entre aspas!)
    find . -type f                só ficheiros; -type d só pastas
    find . -maxdepth 1            sem descer
    find . -size +1k              maiores que 1 KiB
    find . -newer outro           modificados depois daquele
    find . -name '*.o' -delete    apaga o que encontrou
    find . -name '*.c' -exec wc -l {} \;     corre um comando por ficheiro
    find . -name '*.c' -exec wc -l {} +      corre um comando com todos
    find . -print0 | xargs -0 cmd            à prova de nomes com espaços

    xargs cmd                     constrói linhas de comando a partir do stdin
    xargs -n1 cmd                 um argumento por chamada
    xargs -I{} cmd {} fim         com o argumento no meio

    chmod 644 f    chmod u+x f    permissões: número ou símbolo
    ln -s destino nome            ligação simbólica
    stat -c '%s %n' f             tamanho e nome, no formato que quiseres
    du -sh pasta                  quanto ocupa
    basename /a/b.c   dirname /a/b.c
    tar -cf a.tar pasta           arquivar (sem comprimir)
    tar -tf a.tar                 listar o que está dentro
    tar -xf a.tar                 extrair
    gzip f     gunzip f.gz        comprimir e descomprimir
    diff a b      diff -u a b     o que muda; -u é o formato dos patches
    cmp a b       md5sum f        iguais byte a byte; a impressão digital

## como funciona

**O `find` percorre a árvore e avalia expressões.** `-name`, `-type`, `-size`
são testes; `-print`, `-delete`, `-exec` são acções. Sem acção nenhuma, o
`-print` está implícito. E a ordem **conta**: `find . -name '*.c' -type f` testa
o nome primeiro, o que é mais rápido.

**O glob do `-name` vai entre aspas.** Sem aspas, a **shell** expande o `*.c`
com os ficheiros da pasta actual antes de o `find` o ver — e o `find` recebe um
nome concreto em vez de um padrão. É o erro número um do `find`.

**O `-exec {} \;` corre o comando uma vez por ficheiro; o `-exec {} +` corre
uma vez com todos.** O segundo é muito mais rápido, e é o que o `xargs` faz.

**O `xargs` lê palavras e constrói linhas de comando.** Por omissão separa por
espaço em branco, o que parte nomes com espaços em dois. A forma segura é
`find -print0 | xargs -0`: o `\0` não pode aparecer num nome de ficheiro.

**As permissões são três grupos de três bits** — dono, grupo, outros; ler,
escrever, executar. Daí os números: `644` é `rw-r--r--` e `755` é `rwxr-xr-x`.
Numa pasta, o bit de execução significa «pode entrar».

**Uma ligação simbólica é um ficheiro que contém um caminho.** Se o destino
desaparecer, fica pendurada. Uma ligação **dura** é outro nome para o mesmo
conteúdo: apagar um dos nomes não apaga o conteúdo enquanto houver outro.

**O `tar` só arquiva; o `gzip` só comprime.** `tar -czf` faz os dois porque o
`tar` chama o `gzip`. É por isso que existem `.tar`, `.gz` e `.tar.gz`, e não
um só formato.

**O `diff -u` é a linguagem dos patches e do `git`.** As linhas com `-` saem,
as com `+` entram, e o `@@` diz onde. Ler um `diff -u` é ler qualquer revisão de
código.

**O `md5sum` responde «é o mesmo conteúdo?» sem comparar os ficheiros lado a
lado** — e por isso funciona entre máquinas. Para integridade a sério usa-se
`sha256sum`; o MD5 chega para detectar mudança acidental.

## exemplos

Todos os `.c` do projeto, sem entrar no `.git`:

    find . -name '*.c' -not -path './.git/*'

Apagar os objectos, mas só os objectos:

    find . -name '*.o' -delete

Contar as linhas de cada fonte, numa chamada só:

    find . -name '*.c' -exec wc -l {} +

O mesmo, à prova de nomes com espaços:

    find . -name '*.c' -print0 | xargs -0 wc -l

Um comando por ficheiro, com o nome no meio:

    find . -name '*.txt' -print0 | xargs -0 -I{} cp {} /tmp/copias/

As cinco pastas que ocupam mais:

    du -sh */ | sort -h | tail -5

Tornar um script executável, e ver o que ficou:

    chmod +x script.sh && ls -l script.sh

Arquivar uma pasta e ver o que foi dentro:

    tar -cf copia.tar projeto && tar -tf copia.tar

Ver o que mudou entre duas versões:

    diff -u antes.c depois.c

Confirmar que dois ficheiros são o mesmo conteúdo:

    md5sum a b
    cmp -s a b && echo iguais

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `find . -name *.c` | a shell expande antes | `find . -name '*.c'` |
| `find . \| xargs rm` com espaços | apaga ficheiros errados | `find -print0 \| xargs -0` |
| `chmod 777 f` | «resolve» e abre a porta a todos | `644`, ou `755` se for executável |
| `tar -xf` sem ver primeiro | enche a pasta actual | `tar -tf` antes |
| `rm -rf $PASTA/` com a variável vazia | apaga a raiz | `rm -rf "${PASTA:?}/"` |
| `ln` quando se queria `ln -s` | ligação dura, surpresas ao apagar | `ln -s` |
| `diff a b` para ver um patch | formato antigo, ilegível | `diff -u a b` |
| `find / -name x` sem `2>/dev/null` | metade da saída são erros de permissão | redirigir o stderr |

## ver também

- **os filtros de texto da shell** — a mesma ideia, para linhas em vez de nomes
- **caminhos, pastas e ficheiros** — o que o `find` percorre
- **permissões e o chmod** — os três grupos de três bits, a sério
- **guiões de shell** — onde um `find` que vale a pena repetir vai viver
- **git** — o `diff -u` que se lê todos os dias
