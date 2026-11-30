# Voir le contenu d'un fichier

## cat — déverser à l'écran

    cat notes.txt

Imprime le fichier entier et te rend le prompt.

Le nom vient de **concatenate** : donne-lui plusieurs fichiers et il les imprime
à la suite.

    cat partie1.txt partie2.txt

C'est ce qui le rend utile dans les pipes, et c'est aussi pourquoi `cat` sur un
gros fichier remplit l'écran sans moyen de remonter.

## less — pour les gros fichiers

    less gros-fichier.txt

Ouvre un visualiseur où tu peux naviguer :

| touche | fait |
|---|---|
| flèches, PageUp/PageDown | se déplacer |
| `/mot` | chercher vers l'avant |
| `n` | occurrence suivante |
| `G` | aller à la fin |
| `g` | aller au début |
| `q` | **quitter** |

`q` est la touche qui manque le plus à ceux qui débutent. Si tu es resté bloqué
dans un écran qui ne répond pas à Ctrl+C, essaie `q`.

`man` utilise `less`, donc ces touches servent aussi à lire les manuels.

## head et tail — seulement les bouts

    head -5 fichier       les 5 premières lignes
    tail -5 fichier       les 5 dernières

Sans nombre, ils en montrent 10.

`tail -f` suit un fichier en direct et imprime les nouvelles lignes au fur et à
mesure. C'est comme ça qu'on regarde un journal d'erreurs pendant qu'un programme
tourne.

## wc — compter

    wc -l fichier     lignes
    wc -w fichier     mots
    wc -c fichier     octets

Un détail qui embrouille : `wc -l fichier` imprime le nombre **et le nom**, parce
qu'il peut être en train de compter plusieurs fichiers. Pour le nombre seul, on
utilise la redirection d'entrée : `wc -l < fichier`.

## Quand le fichier n'est pas du texte

`cat` sur un fichier binaire déverse des octets que le terminal essaie de lire
comme des caractères de contrôle, et le résultat est un terminal aux couleurs
inversées ou qui imprime n'importe quoi.

Si ça arrive, la commande `reset` remet le terminal d'aplomb.

Pour jeter un œil à un binaire sans risque : `file lefichier` dit ce que c'est,
et `xxd lefichier | head` montre les octets en hexadécimal.
