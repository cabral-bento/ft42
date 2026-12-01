# Python : fichiers et chemins

## ce que c'est

Lire et écrire des fichiers, et parler de chemins sans coller du texte à la
main. Un fichier ouvert est un objet qu'il faut fermer — et le `with` le ferme
pour toi, même quand quelque chose explose.

## comment on l'écrit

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

## comment ça marche

**Le `with` ferme toujours.** Même avec une exception au milieu. Sans lui, un
fichier ouvert attend le ramasse-miettes, et ce que tu as écrit peut ne pas être
sur le disque quand le programme suivant le lit. Ouvrir sans `with` est le
`malloc` sans `free` de ces exercices.

**Le mode décide des dégâts.** `"r"` lit ; `"w"` **efface le contenu** et écrit
depuis zéro ; `"a"` ajoute à la fin ; `"x"` ne crée que si le fichier n'existe
pas. Ouvrir en `"w"` un fichier qu'on voulait lire est la façon la plus rapide
de perdre son travail.

**Itérer le fichier est la bonne façon de le parcourir.** `for linha in f:` lit
une ligne à la fois et ne charge jamais tout le fichier en mémoire. Le `read()`
sert aux petits fichiers ; sur deux gigaoctets, c'est la différence entre
marcher et non.

**Les lignes arrivent avec le retour à la ligne.** `f.readline()` renvoie
`"ola\n"`. D'où le `.rstrip()` — ou `.rstrip("\n")`, quand les espaces de fin
comptent.

**La fin du fichier est une chaîne vide.** `readline()` à la fin renvoie `""` —
alors qu'une ligne blanche au milieu renvoie `"\n"`. Ce sont deux choses
différentes, et les confondre donne une boucle qui s'arrête trop tôt ou jamais.

**Un chemin n'est pas du texte à additionner.** `pasta + "/" + nome` marche
jusqu'au premier nom avec une barre en trop, ou jusqu'au premier Windows. Le
`pathlib` joint avec `/` et sait ce qu'est le nom, l'extension et le dossier
parent.

**Lire `sys.stdin` n'est pas lire un fichier par son nom.** Un programme qui lit
l'entrée standard s'enchaîne dans un tube ; un programme qui exige un nom de
fichier non. Les outils Unix font les deux, et c'est pourquoi `grep x` et
`cat f | grep x` marchent tous les deux.

**Encodage :** Python ouvre en mode texte et décode (UTF-8 par défaut). Pour des
octets bruts, `"rb"`/`"wb"`. Lire un fichier binaire en mode texte, c'est comme
faire un `cat` sur un `.o` : ça explose, ou ça ment.

## exemples

Lire un fichier entier, et le lire ligne à ligne :

    with open("dados.txt") as f:
        print(f.read(), end="")

    with open("dados.txt") as f:
        for numero, linha in enumerate(f, 1):
            print(f"{numero}: {linha.rstrip()}")

Écrire, et relire dans le même programme :

    with open("saida.txt", "w") as f:
        f.write("primeira\n")
        f.write("segunda\n")

    with open("saida.txt") as f:
        print(f.read(), end="")

Un `wc` en cinq lignes :

    with open("dados.txt") as f:
        texto = f.read()
    print(len(texto.splitlines()), len(texto.split()), len(texto))

Les chemins avec `pathlib` :

    >>> from pathlib import Path
    >>> p = Path("src") / "main.c"
    >>> p.name, p.stem, p.suffix, str(p.parent)
    ('main.c', 'main', '.c', 'src')
    >>> p.with_suffix(".o")
    PosixPath('src/main.o')

Lire et écrire sans `with`, pour les petits fichiers :

    texto = Path("dados.txt").read_text()
    Path("copia.txt").write_text(texto)

Un CSV à la main, ce dont la plupart des cas ont besoin :

    with open("notas.csv") as f:
        for linha in f:
            nome, nota = linha.strip().split(",")
            print(nome, int(nota) + 1)

Et avec le module, qui gère les virgules entre guillemets :

    import csv
    with open("notas.csv", newline="") as f:
        for campos in csv.reader(f):
            print(campos)

JSON, aller et retour :

    import json
    dados = {"nome": "ana", "notas": [15, 18]}
    Path("d.json").write_text(json.dumps(dados))
    igual = json.loads(Path("d.json").read_text())

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `open("f", "w")` pour lire | efface le fichier | `open("f")` |
| `open` sans `with` ni `close` | ce qu'on a écrit peut ne pas atteindre le disque | `with open(...) as f:` |
| `print(linha)` dans une boucle de fichier | lignes en double | `print(linha.rstrip())` |
| `f.read()` sur un fichier énorme | mange toute la mémoire | `for linha in f:` |
| `pasta + "/" + nome` | barres doublées ou manquantes | `Path(pasta) / nome` |
| lire deux fois le même objet | la deuxième ne donne rien | `f.seek(0)`, ou réouvrir |
| `open("nao-existe")` | `FileNotFoundError` | `if p.exists():`, ou `try` |

## voir aussi

- **Python : exceptions** — la façon honnête de traiter le fichier absent
- **Python : texte et formatage** — le `strip`, le `split` et le `join` de chaque ligne
- **Python : listes, dictionnaires et ensembles** — où ranger ce qu'on a lu
- **la redirection** — le `>` et le `<` du shell, l'autre façon de donner l'entrée
- **open, read, write** — les mêmes opérations en C, avec les descripteurs à la main
