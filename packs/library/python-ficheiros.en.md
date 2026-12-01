# Python: files and paths

## what it is

Reading and writing files, and talking about paths without gluing text by hand.
An open file is an object that must be closed — and `with` closes it for you,
even when something blows up.

## how you write it

    with open("dados.txt") as f:          leitura, modo "r" por omissão
        texto = f.read()                  tudo de uma vez, num texto
        linhas = f.readlines()            tudo de uma vez, numa lista

    with open("dados.txt") as f:
        for linha in f:                   uma linha de cada vez
            print(linha.rstrip())

    with open("saida.txt", "w") as f:     ESCREVE DO ZERO: trunca o ficheiro
        f.write("uma linha\n")
        print("outra", file=f)

    with open("registo.txt", "a") as f:   acrescenta ao fim
        f.write("mais uma\n")

    from pathlib import Path
    p = Path("pasta") / "dados.txt"       junta com /, não com +
    p.exists()  p.name  p.stem  p.suffix  p.parent
    p.read_text()  p.write_text("...")    uma linha, sem with

## how it works

**`with` always closes.** Even with an exception in the middle. Without it, an
open file waits for the garbage collector, and what you wrote may not be on disk
when the next program reads it. Opening without `with` is the `malloc` without
`free` of these exercises.

**The mode decides the damage.** `"r"` reads; `"w"` **erases the contents** and
writes from scratch; `"a"` appends; `"x"` only creates if absent. Opening with
`"w"` a file you meant to read is the fastest way to lose work.

**Iterating the file is the right way to walk it.** `for linha in f:` reads one
line at a time and never loads the whole file into memory. `read()` is for small
files; on a two-gigabyte file it is the difference between working and not.

**Lines come with the newline.** `f.readline()` returns `"ola\n"`. Hence the
`.rstrip()` — or `.rstrip("\n")`, when trailing spaces matter.

**End of file is an empty string.** `readline()` at the end returns `""` — while
a blank line in the middle returns `"\n"`. They are different things, and
confusing them gives a loop that stops halfway or never stops.

**A path is not text to add up.** `pasta + "/" + nome` works until the first
name with an extra slash, or the first Windows. `pathlib` joins with `/` and
knows what the name, the extension and the parent are.

**Reading `sys.stdin` is different from reading a file by name.** A program that
reads stdin chains into a pipe; one that demands a filename does not. Unix tools
do both, which is why `grep x` and `cat f | grep x` both work.

**Encoding:** Python opens in text mode and decodes (UTF-8 by default). For raw
bytes, `"rb"`/`"wb"`. Reading a binary file in text mode is like `cat`ting a
`.o`: it either blows up or lies.

## examples

Reading a whole file, and reading line by line:

    with open("dados.txt") as f:
        print(f.read(), end="")

    with open("dados.txt") as f:
        for numero, linha in enumerate(f, 1):
            print(f"{numero}: {linha.rstrip()}")

Writing, and reading back in the same program:

    with open("saida.txt", "w") as f:
        f.write("primeira\n")
        f.write("segunda\n")

    with open("saida.txt") as f:
        print(f.read(), end="")

A `wc` in five lines:

    with open("dados.txt") as f:
        texto = f.read()
    print(len(texto.splitlines()), len(texto.split()), len(texto))

Paths with `pathlib`:

    >>> from pathlib import Path
    >>> p = Path("src") / "main.c"
    >>> p.name, p.stem, p.suffix, str(p.parent)
    ('main.c', 'main', '.c', 'src')
    >>> p.with_suffix(".o")
    PosixPath('src/main.o')

Reading and writing without `with`, for small files:

    texto = Path("dados.txt").read_text()
    Path("copia.txt").write_text(texto)

A CSV by hand, which is what most cases need:

    with open("notas.csv") as f:
        for linha in f:
            nome, nota = linha.strip().split(",")
            print(nome, int(nota) + 1)

And with the module, which handles commas inside quotes:

    import csv
    with open("notas.csv", newline="") as f:
        for campos in csv.reader(f):
            print(campos)

JSON, there and back:

    import json
    dados = {"nome": "ana", "notas": [15, 18]}
    Path("d.json").write_text(json.dumps(dados))
    igual = json.loads(Path("d.json").read_text())

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `open("f", "w")` to read | erases the file | `open("f")` |
| `open` with no `with` and no `close` | what you wrote may not reach disk | `with open(...) as f:` |
| `print(linha)` in a file loop | double-spaced lines | `print(linha.rstrip())` |
| `f.read()` on a huge file | eats all the memory | `for linha in f:` |
| `pasta + "/" + nome` | doubled or missing slashes | `Path(pasta) / nome` |
| reading the same object twice | the second gives nothing | `f.seek(0)`, or reopen |
| `open("nao-existe")` | `FileNotFoundError` | `if p.exists():`, or `try` |

## see also

- **Python: exceptions** — the honest way to handle a missing file
- **Python: text and formatting** — the `strip`, `split` and `join` of each line
- **Python: lists, dictionaries and sets** — where what you read is kept
- **redirection** — the shell's `>` and `<`, the other way to give input
- **open, read, write** — the same operations in C, with descriptors by hand
