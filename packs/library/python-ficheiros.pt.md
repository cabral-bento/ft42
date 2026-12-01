# Python: ficheiros e caminhos

## o que é

Ler e escrever ficheiros, e falar de caminhos sem colar texto à mão. Um
ficheiro aberto é um objecto que se fecha — e o `with` fecha-o por ti, mesmo
quando algo rebenta.

## como se escreve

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

## como funciona

**O `with` fecha sempre.** Mesmo com uma excepção no meio. Sem ele, um
ficheiro aberto fica à espera que o recolector de lixo o feche, e o que se
escreveu pode não estar em disco quando o programa seguinte o lê. Abrir sem
`with` é o `malloc` sem `free` destes exercícios.

**O modo decide o estrago.** `"r"` lê; `"w"` **apaga o conteúdo** e escreve do
zero; `"a"` acrescenta ao fim; `"x"` só cria se não existir. Abrir com `"w"` um
ficheiro que se queria ler é a forma mais rápida de perder trabalho.

**Iterar o ficheiro é a forma certa de o percorrer.** `for linha in f:` lê uma
linha de cada vez e nunca carrega o ficheiro todo em memória. O `read()` serve
para ficheiros pequenos; num ficheiro de dois gigabytes é a diferença entre
funcionar e não.

**As linhas vêm com a mudança de linha.** `f.readline()` devolve `\"ola\\n\"`.
Daí o `.rstrip()` — ou `.rstrip(\"\\n\")`, quando os espaços do fim contam.

**O fim do ficheiro é uma linha vazia.** `readline()` no fim devolve `\"\"` — e
uma linha em branco no meio devolve `\"\\n\"`. São coisas diferentes, e confundi-las
dá um ciclo que para a meio ou que nunca para.

**Um caminho não é um texto a somar.** `pasta + \"/\" + nome` funciona até ao
primeiro nome com barra a mais, ou até ao primeiro Windows. O `pathlib` junta
com `/` e sabe o que é o nome, a extensão e a pasta de cima.

**Ler com `sys.stdin` é diferente de ler um ficheiro por nome.** Um programa que
lê o `stdin` encadeia-se num pipe; um que exige um nome de ficheiro não. As
ferramentas de Unix fazem as duas coisas, e é por isso que `grep x` e
`cat f | grep x` funcionam as duas.

**Codificação:** o Python abre em texto e descodifica (UTF-8, por omissão).
Para bytes puros, `\"rb\"`/`\"wb\"`. Ler um ficheiro binário em modo texto é como
passar um `.o` pelo `cat`: ou rebenta, ou mente.

## exemplos

Ler um ficheiro inteiro, e ler linha a linha:

    with open("dados.txt") as f:
        print(f.read(), end="")

    with open("dados.txt") as f:
        for numero, linha in enumerate(f, 1):
            print(f"{numero}: {linha.rstrip()}")

Escrever, e ler de volta no mesmo programa:

    with open("saida.txt", "w") as f:
        f.write("primeira\n")
        f.write("segunda\n")

    with open("saida.txt") as f:
        print(f.read(), end="")

Um `wc` em cinco linhas:

    with open("dados.txt") as f:
        texto = f.read()
    print(len(texto.splitlines()), len(texto.split()), len(texto))

Caminhos com `pathlib`:

    >>> from pathlib import Path
    >>> p = Path("src") / "main.c"
    >>> p.name, p.stem, p.suffix, str(p.parent)
    ('main.c', 'main', '.c', 'src')
    >>> p.with_suffix(".o")
    PosixPath('src/main.o')

Ler e escrever sem `with`, para ficheiros pequenos:

    texto = Path("dados.txt").read_text()
    Path("copia.txt").write_text(texto)

Um CSV à mão, que é o que a maior parte dos casos precisa:

    with open("notas.csv") as f:
        for linha in f:
            nome, nota = linha.strip().split(",")
            print(nome, int(nota) + 1)

E com o módulo, que trata das vírgulas dentro de aspas:

    import csv
    with open("notas.csv", newline="") as f:
        for campos in csv.reader(f):
            print(campos)

JSON, ida e volta:

    import json
    dados = {"nome": "ana", "notas": [15, 18]}
    Path("d.json").write_text(json.dumps(dados))
    igual = json.loads(Path("d.json").read_text())

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `open("f", "w")` para ler | apaga o ficheiro | `open("f")` |
| `open` sem `with` e sem `close` | o que escreveste pode não estar em disco | `with open(...) as f:` |
| `print(linha)` num ciclo de ficheiro | linhas em dobro | `print(linha.rstrip())` |
| `f.read()` num ficheiro enorme | gasta a memória toda | `for linha in f:` |
| `pasta + "/" + nome` | barras a dobrar, ou a faltar | `Path(pasta) / nome` |
| ler duas vezes o mesmo objecto | a segunda dá vazio | `f.seek(0)`, ou reabrir |
| `open("nao-existe")` | `FileNotFoundError` | `if p.exists():`, ou `try` |

## ver também

- **Python: excepções** — a forma honesta de tratar o ficheiro que não existe
- **Python: texto e formatação** — o `strip`, o `split` e o `join` de cada linha
- **Python: listas, dicionários e conjuntos** — onde se guarda o que se leu
- **redirecção** — o `>` e o `<` da shell, que é a outra forma de dar entrada
- **open, read, write** — as mesmas operações em C, com descritores à mão
