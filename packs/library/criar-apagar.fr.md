# Créer, copier, déplacer et supprimer

## Les cinq commandes

    mkdir   créer un dossier
    touch   créer un fichier vide
    cp      copier
    mv      déplacer ou renommer
    rm      supprimer

## mkdir — créer des dossiers

    mkdir travaux

Deux options qui valent la peine :

`mkdir -p a/b/c` crée toute la chaîne. Sans le `-p`, ça échoue si `a` n'existe
pas, parce qu'on ne peut pas créer `b` dans un dossier qui n'existe pas.

Le `-p` **ne se plaint pas** non plus si le dossier existe déjà, ce qui le rend
sûr dans les scripts : `mkdir -p obj` peut tourner mille fois sans erreur.

## touch — créer des fichiers

    touch journal.txt

Crée le fichier s'il n'existe pas. S'il existe déjà, il **ne supprime rien** — il
met seulement à jour la date de modification, comme si tu l'avais « touché ».
Lancer `touch` sur un fichier qui a du contenu est sans risque.

Pour créer un fichier qui contient déjà du texte, on utilise la redirection :
`echo salut > f.txt`.

## cp et mv — l'ordre est toujours le même

    cp source destination
    mv source destination

**D'où** d'abord, **vers où** ensuite. Dans toutes les commandes de ce genre.

`cp` laisse l'original ; `mv` non.

Pour les dossiers, `cp` a besoin de `-r` (*recursive*) : `cp -r dossier copie`.
`mv` n'en a pas besoin, parce que déplacer un dossier c'est juste changer une
entrée.

Renommer et déplacer sont la même opération :

    mv a.txt b.txt          renomme
    mv a.txt dossier/       déplace
    mv a.txt dossier/b.txt  les deux

Ça prend du sens quand tu comprends que le nom d'un fichier n'est qu'une entrée
dans un dossier.

## rm — il n'y a pas de corbeille

    rm poubelle.txt
    rm -r dossier

**Ce que `rm` supprime disparaît.** Il n'y a pas de Ctrl+Z, il n'y a pas de
corbeille. C'est la différence la plus importante entre le terminal et un
gestionnaire de fichiers graphique.

Trois habitudes qui vont te sauver :

**Utilise Tab pour compléter les noms.** Un nom mal écrit dans un `rm`, c'est un
vrai problème.

**Avant de supprimer avec un motif, liste d'abord.** Lance `ls *.txt` et regarde
ce qui est sorti. Seulement ensuite, remplace le `ls` par `rm`.

**Méfie-toi des espaces.** `rm -r / maison` n'est pas `rm -r /maison`. Le premier
essaie de supprimer la racine du système.

`rm -i` demande avant chaque fichier. C'est lent et, pendant que tu apprends, ça
vaut la peine.

## Écraser sans prévenir

`cp` et `mv` écrivent par-dessus la destination **sans demander**. Si `copie.txt`
existait déjà avec ton travail dedans, il est perdu.

Les deux acceptent `-i`, qui demande d'abord. Et `cp -n` n'écrase jamais.
