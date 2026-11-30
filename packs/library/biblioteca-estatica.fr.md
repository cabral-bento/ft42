# Les bibliothèques statiques

## Ce qu'est un .a

Un fichier `.a` est une **archive d'objets** : un conteneur qui réunit plusieurs
`.o` en un seul fichier.

C'est ce que le libft produit. Ce n'est pas un programme — ça ne tourne pas —
c'est un ensemble de fonctions prêtes à être liées à des programmes.

## En créer une

    ar rcs libtest.a a.o b.o

Le `ar` est l'archiveur. Les trois lettres :

| lettre | fait |
|---|---|
| `r` | insère ou remplace les membres |
| `c` | crée l'archive sans prévenir qu'elle n'existait pas |
| `s` | écrit l'index des symboles |

Le `s` est ce dont le linker a besoin pour trouver les fonctions sans tout
parcourir. Autrefois il fallait lancer `ranlib` après le `ar` pour le générer ; le
`s` le fait, et c'est pour ça qu'on ne voit plus `ranlib`.

Remarque que **ce n'est pas le `cc` qui archive**. Le `cc` compile et lie ; le
`ar` archive.

## Dans le Makefile

    NAME = libft.a

    $(NAME): $(OBJS)
    →   ar rcs $(NAME) $(OBJS)

C'est la seule ligne qui distingue le Makefile d'une bibliothèque de celui d'un
exécutable.

## En utiliser une

Deux façons.

**Par le chemin du fichier :**

    cc main.o libft.a -o programme

**Avec -L et -l :**

    cc main.o -L. -lft -o programme

Le `-L.` dit « cherche les bibliothèques dans le dossier courant » et le `-lft`
dit « utilise `libft.a` ». Le `-l` ajoute le `lib` et le `.a` tout seul — c'est
pour ça que toutes les bibliothèques s'appellent `libquelquechose.a`.

## L'ordre compte, et ça surprend tout le monde

    cc main.o libft.a -o prog      marche
    cc libft.a main.o -o prog      undefined reference

Le linker lit la ligne **de gauche à droite**. Quand il rencontre une
bibliothèque, il n'en tire que les symboles encore manquants. Si la bibliothèque
vient d'abord, rien ne manque encore, elle est jetée, et les fonctions qui s'y
trouvent apparaissent comme inexistantes.

**La règle : tes objets d'abord, les bibliothèques ensuite.**

## Inspecter

    ar -t libft.a           quels objets elle contient
    nm libft.a              quels symboles elle définit et demande
    nm -u libft.a           seulement ceux dont elle A BESOIN (undefined)

Le `nm -u` est l'outil pour vérifier si tu as utilisé une fonction interdite : il
liste tout ce que ta bibliothèque attend que quelqu'un lui donne. Si `printf`
apparaît dans un projet où il n'est pas autorisé, c'est là qu'on le voit.

Ça vaut la peine de le lancer avant de rendre.

## Statique et dynamique

Une bibliothèque **statique** (`.a`) est copiée dans l'exécutable à l'édition de
liens. Le programme devient plus gros et indépendant.

Une **dynamique** (`.so`) est chargée à l'exécution. L'exécutable reste petit mais
il a besoin du `.so` présent sur la machine.

La 42 utilise des statiques, et c'est le bon choix pour le cursus : il n'y a pas
de dépendances d'installation, et l'exécutable tourne sur n'importe quelle machine
compatible.
