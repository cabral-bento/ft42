# Python : environnements virtuels et paquets

## Le problème que ça règle

Deux de tes projets ont besoin de versions différentes de la même bibliothèque.
Installée sur le système, une seule peut gagner.

Un **environnement virtuel** est un dossier avec un Python et ses paquets, isolé
du système et de tes autres projets.

## En créer un et l'utiliser

    python3 -m venv .venv
    source .venv/bin/activate
    pip install pytest
    deactivate

Après l'`activate`, ton prompt change et le `python3` et le `pip` deviennent ceux
du dossier. Le `deactivate` défait tout.

**Mets le `.venv/` dans le `.gitignore`.** Ce sont des milliers de fichiers qui se
reconstruisent en quelques secondes à partir de la liste des dépendances. Les
livrer, c'est comme livrer les `.o`.

## requirements.txt

    pip freeze > requirements.txt
    pip install -r requirements.txt

Le premier enregistre ce que tu as installé, avec les versions exactes. Le second
reconstruit l'environnement sur une autre machine.

C'est l'équivalent du Makefile pour les dépendances : la recette, pas le
résultat.

## L'import et où Python cherche

    import sys            un module de la bibliothèque standard
    import monmodule      un fichier monmodule.py
    from dossier import x un dossier avec un __init__.py

Python cherche dans cet ordre : le dossier du fichier qui tourne, puis ceux du
`PYTHONPATH`, puis ceux de l'environnement.

Ça a une conséquence qui mord : **un fichier à toi appelé `json.py` cache le
module `json` de la bibliothèque standard**. L'erreur qui s'ensuit (un
`AttributeError` sur une fonction qui existe clairement) ne pointe pas vers la
cause.

Ne donne pas à tes fichiers les noms de modules connus : `random.py`, `test.py`,
`string.py`, `os.py`.

## La bibliothèque standard a déjà beaucoup

| module | pour |
|---|---|
| `sys` | `argv`, `stdin`, `exit` |
| `os` | fichiers, dossiers, variables d'environnement |
| `pathlib` | les chemins, avec une interface meilleure que `os.path` |
| `json` | lire et écrire du JSON |
| `re` | les expressions régulières |
| `subprocess` | lancer d'autres programmes |
| `collections` | `Counter`, `defaultdict`, `deque` |

Avant d'installer un paquet, ça vaut la peine de voir si la bibliothèque standard
règle déjà le problème. Souvent, elle le règle.

## Le `if __name__ == "__main__":`

    def additionner(a, b):
        return a + b


    if __name__ == "__main__":
        print(additionner(1, 2))

Quand tu lances le fichier, le `__name__` vaut `"__main__"` et le bloc s'exécute.
Quand un autre fichier l'importe, il vaut le nom du module et le bloc ne
s'exécute **pas**.

C'est ça qui permet à un fichier d'être un programme **et** une bibliothèque.
Sans ça, importer ta fonction pour la tester lancerait tout le programme.

## Trois habitudes

**Un environnement par projet.** Jamais de `pip install` dans le Python du
système : sur une machine de l'école, tu n'en as peut-être même pas le droit, et
sur ton portable ça casse des choses.

**Le `python3 -m pytest` au lieu du `pytest`.** La forme avec `-m` utilise le
Python qui est actif ; l'autre utilise le premier `pytest` du `PATH`, qui peut
venir d'un autre environnement.

**Le `.venv` avec un point.** C'est la convention, et ça reste caché dans le
`ls`.
