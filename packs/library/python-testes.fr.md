# Python : les tests automatiques

## Un test est une phrase qu'on peut exécuter

    def test_double():
        assert double(2) == 4

C'est tout. Une fonction dont le nom commence par `test_`, et un `assert`.

    python3 -m pytest

Le `pytest` découvre les fichiers `test_*.py`, lance les fonctions `test_*`, et
dit ce qui est passé et ce qui a échoué.

## Ce que le pytest montre quand ça échoue

    def test_double():
>       assert double(2) == 4
E       assert 5 == 4
E        +  where 5 = double(2)

C'est la raison d'utiliser un `assert` simple au lieu d'un `assertEqual` : le
`pytest` réécrit l'expression et montre **les valeurs**, pas seulement que ça a
échoué.

En C, pour avoir ça, tu écris les macros toi-même. Ici ça vient gratuitement.

## La structure

    projet/
    ├── calculatrice.py
    └── test_calculatrice.py

Et dans le test :

    from calculatrice import additionner


    def test_somme_positifs():
        assert additionner(2, 3) == 5


    def test_somme_negatifs():
        assert additionner(-1, -1) == -2

L'`import` est ce qui oblige ton module à avoir le
`if __name__ == "__main__":` — sans lui, importer la fonction lancerait le
programme.

## Teste le cas difficile d'abord

    def test_liste_vide():
        assert mediane([]) is None


    def test_un_element():
        assert mediane([7]) == 7

Les cas intéressants sont les extrémités : vide, un seul, négatifs, le plus grand
possible. Le cas du milieu marche presque toujours par accident.

C'est la même discipline que l'`INT_MIN` dans le `ft_atoi` : le test qui attrape
le bug est celui de la limite, pas celui du milieu.

## Tester qu'une exception est levée

    import pytest


    def test_division_par_zero():
        with pytest.raises(ZeroDivisionError):
            diviser(1, 0)

Le test passe si l'exception arrive, et échoue si elle n'arrive **pas**. C'est
comme ça qu'on vérifie que le code refuse ce qu'il doit refuser.

## Des cas en tableau

    @pytest.mark.parametrize("entree,attendu", [
        (0, 0),
        (1, 2),
        (-5, -10),
    ])
    def test_double(entree, attendu):
        assert double(entree) == attendu

Trois tests à partir d'une fonction. Chaque ligne apparaît séparément dans le
rapport, donc tu sais **laquelle** a échoué — et ce n'est pas la même chose qu'une
boucle dans un seul test, qui s'arrête à la première erreur.

## Préparer et nettoyer

    @pytest.fixture
    def fichier(tmp_path):
        chemin = tmp_path / "donnees.txt"
        chemin.write_text("salut\n")
        return chemin


    def test_lit(fichier):
        assert lire(fichier) == "salut\n"

Une *fixture* est la préparation dont un test a besoin. Le `tmp_path` en est une
que le `pytest` apporte : un dossier temporaire, neuf pour chaque test et supprimé
ensuite.

N'écris jamais dans le dossier du projet depuis un test. Un test qui laisse des
déchets échoue la deuxième fois qu'il tourne, et le diagnostic est déroutant.

## Les commandes que tu utiliseras

| commande | fait |
|---|---|
| `python3 -m pytest` | lance tout |
| `-v` | un nom par ligne |
| `-x` | s'arrête à la première erreur |
| `-k nom` | seulement les tests dont le nom correspond |
| `--lf` | seulement ceux qui ont échoué la dernière fois |

Le `--lf` avec le `-x` est la boucle de travail : corrige-en un, relance, passe au
suivant.
