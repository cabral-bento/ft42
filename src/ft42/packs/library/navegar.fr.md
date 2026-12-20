# Se déplacer entre les dossiers

## Les trois commandes

    pwd     où suis-je
    ls      qu'y a-t-il ici
    cd      aller ailleurs

Ce sont les premières qu'on apprend et les plus utilisées de toutes.

## pwd — où suis-je

`pwd` veut dire **p**rint **w**orking **d**irectory. Elle imprime le chemin
absolu du dossier où tu es :

    $ pwd
    /home/cabral/Desktop

Le « dossier de travail » est une propriété de ta session. Toutes les commandes
relatives partent de là.

## ls — qu'y a-t-il ici

`ls` liste le contenu. Sans argument, elle liste le dossier courant.

Les options qui valent la peine :

| option | ce qu'elle fait |
|---|---|
| `-a` | montre aussi les noms cachés (ceux qui commencent par un point) |
| `-l` | une ligne par fichier, avec droits, propriétaire, taille et date |
| `-h` | tailles lisibles (`4.0K` au lieu de `4096`) — s'utilise avec `-l` |
| `-t` | trie du plus récent au plus ancien |
| `-R` | descend dans les sous-dossiers |

Elles se combinent : `ls -lah` est la forme la plus courante de toutes.

Avec un argument, elle liste un autre dossier sans y aller : `ls /usr/bin`.

## cd — changer de dossier

| commande | effet |
|---|---|
| `cd Desktop` | entre dans le sous-dossier `Desktop` |
| `cd ..` | remonte d'un niveau |
| `cd` | revient à ton dossier personnel |
| `cd ~` | pareil |
| `cd /usr/bin` | va vers un chemin absolu |
| `cd -` | revient au dossier où tu étais avant |

`cd -` est plus utile qu'il n'y paraît : il saute entre deux endroits sans écrire
les chemins.

## Le silence veut dire que ça a marché

`cd` n'imprime rien quand elle marche. Ce n'est pas un manque d'information —
c'est la convention Unix : une commande qui a réussi se taît, et ne parle que
quand il y a un problème.

C'est ce qui permet d'enchaîner des commandes sans inonder l'écran. Si tu veux
confirmer que le `cd` a marché, lance `pwd`.

## Quand tu te perds

Deux commandes règlent n'importe quelle désorientation :

    pwd     pour savoir où tu es
    cd      pour revenir au début

Et si un chemin ne marche pas, `ls` du dossier au-dessus te montre les bons noms.
Presque toujours c'est un nom mal écrit ou une majuscule inversée.
