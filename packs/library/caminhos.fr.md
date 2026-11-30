# Chemins, dossiers et fichiers

## L'arbre

Les fichiers du système sont organisés en arbre. La racine s'appelle `/` — une
seule barre oblique.

    /
    ├── home
    │   └── cabral          ← ton dossier personnel
    │       ├── Desktop
    │       └── Downloads
    ├── usr
    │   └── bin             ← où vivent les programmes
    └── tmp                 ← fichiers temporaires

Il n'y a pas de lettres de lecteur comme sous Windows. Tout pend de `/`, y
compris les disques externes et les clés USB.

## Chemin absolu et chemin relatif

Un **chemin absolu** commence par `/` et dit exactement où se trouve quelque
chose :

    /home/cabral/Desktop/notes.txt

Il marche depuis n'importe où, comme une adresse postale complète.

Un **chemin relatif** ne commence pas par `/` et se compte depuis où tu es :

    Desktop/notes.txt

Si tu es dans `/home/cabral`, les deux pointent vers le même fichier. Si tu es
ailleurs, le second pointe vers autre chose ou vers rien.

## Les trois raccourcis que tu utiliseras toujours

| raccourci | veut dire |
|---|---|
| `.` | le dossier où je suis |
| `..` | le dossier au-dessus |
| `~` | mon dossier personnel |

Ce ne sont pas des astuces d'écriture : `.` et `..` sont de vraies entrées dans
tous les dossiers, et tu les vois avec `ls -a`.

Ils se combinent : `../../Downloads` remonte de deux niveaux et entre dans
`Downloads`. Et `~/Desktop` est ton dossier personnel plus `Desktop`, où que tu
sois.

## Les noms : ce qu'Unix fait différemment

**Les majuscules comptent.** `Notes.txt` et `notes.txt` sont deux fichiers
différents. Ça piège ceux qui viennent de Windows, et ça les piège surtout dans
le code : `#include "Libft.h"` ne trouvera pas `libft.h`.

**L'extension n'est pas obligatoire et ne signifie rien pour le système.** Un
fichier appelé `programme` peut être exécutable et un appelé `photo.png` peut
être du texte. L'extension est une convention pour les humains et pour les
programmes, pas une règle.

**Les noms avec des espaces donnent du travail.** `mon fichier.txt` doit
s'écrire `"mon fichier.txt"` ou `mon\ fichier.txt`, sinon la commande voit deux
arguments. C'est pour ça que presque tout le monde évite les espaces dans les
noms des fichiers de travail.

**Un point au début cache.** `.bashrc` n'apparaît pas dans un `ls` normal. C'est
là que les programmes gardent leurs réglages.
