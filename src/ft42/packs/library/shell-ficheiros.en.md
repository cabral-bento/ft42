# Finding, archiving and comparing files

## what it is

Operations on files **as objects** — name, size, date, permissions — instead of
on the text inside them. It is `find` and its family: the one that searches, the
one that executes, the one that archives and the one that compares.

## how you write it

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

## how it works

**`find` walks the tree and evaluates expressions.** `-name`, `-type`, `-size`
are tests; `-print`, `-delete`, `-exec` are actions. With no action at all,
`-print` is implied. And the order **matters**: `find . -name '*.c' -type f`
tests the name first, which is faster.

**The `-name` glob goes in quotes.** Without them, the **shell** expands `*.c`
against the current directory before `find` ever sees it — and `find` gets a
concrete name instead of a pattern. It is `find`'s number-one mistake.

**`-exec {} \;` runs the command once per file; `-exec {} +` runs it once with
all of them.** The second is far faster, and it is what `xargs` does.

**`xargs` reads words and builds command lines.** By default it splits on
whitespace, which breaks names with spaces in two. The safe form is
`find -print0 | xargs -0`: a `\0` cannot appear in a filename.

**Permissions are three groups of three bits** — owner, group, others; read,
write, execute. Hence the numbers: `644` is `rw-r--r--` and `755` is
`rwxr-xr-x`. On a directory, the execute bit means "may enter".

**A symbolic link is a file that holds a path.** If the target disappears, it
dangles. A **hard** link is another name for the same content: removing one name
does not remove the content while another name exists.

**`tar` only archives; `gzip` only compresses.** `tar -czf` does both because
`tar` calls `gzip`. That is why `.tar`, `.gz` and `.tar.gz` all exist instead of
a single format.

**`diff -u` is the language of patches and of `git`.** Lines with `-` go out,
lines with `+` come in, and `@@` says where. Reading a `diff -u` is reading any
code review.

**`md5sum` answers "is this the same content?" without comparing the files side
by side** — which is why it works across machines. For real integrity you use
`sha256sum`; MD5 is enough to spot accidental change.

## examples

Every `.c` in the project, without walking into `.git`:

    find . -name '*.c' -not -path './.git/*'

Delete the objects, and only the objects:

    find . -name '*.o' -delete

Count the lines of every source, in a single call:

    find . -name '*.c' -exec wc -l {} +

The same, proof against names with spaces:

    find . -name '*.c' -print0 | xargs -0 wc -l

One command per file, with the name in the middle:

    find . -name '*.txt' -print0 | xargs -0 -I{} cp {} /tmp/copias/

The five directories that take up the most:

    du -sh */ | sort -h | tail -5

Make a script executable, and see what you got:

    chmod +x script.sh && ls -l script.sh

Archive a directory and see what went in:

    tar -cf copia.tar projeto && tar -tf copia.tar

See what changed between two versions:

    diff -u antes.c depois.c

Confirm two files are the same content:

    md5sum a b
    cmp -s a b && echo iguais

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `find . -name *.c` | the shell expands first | `find . -name '*.c'` |
| `find . \| xargs rm` with spaces | deletes the wrong files | `find -print0 \| xargs -0` |
| `chmod 777 f` | "fixes" it and opens the door to everyone | `644`, or `755` if executable |
| `tar -xf` without looking first | floods the current directory | `tar -tf` first |
| `rm -rf $PASTA/` with an empty variable | deletes the root | `rm -rf "${PASTA:?}/"` |
| `ln` when you meant `ln -s` | hard link, surprises on delete | `ln -s` |
| `diff a b` to read a patch | old format, unreadable | `diff -u a b` |
| `find / -name x` with no `2>/dev/null` | half the output is permission errors | redirect stderr |

## see also

- **the shell's text filters** — the same idea, for lines instead of names
- **paths, directories and files** — what `find` walks
- **permissions and chmod** — the three groups of three bits, properly
- **shell scripts** — where a `find` worth repeating goes to live
- **git** — the `diff -u` you read every day
