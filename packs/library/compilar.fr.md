# Ce que fait un compilateur

## Du texte au programme

Tu écris du texte dans un fichier `.c`. Le processeur ne comprend pas le texte :
il comprend des instructions binaires. Le compilateur est le traducteur.

    cc main.c -o programme
    ./programme

## Les quatre étapes

Une compilation passe par quatre phases, et ça vaut la peine de savoir pourquoi
ça compte quand quelque chose échoue.

**1. Le préprocessage.** Il résout les lignes qui commencent par `#` : il
remplace chaque `#include` par le contenu du fichier, développe les `#define`,
décide les `#ifdef`. Le résultat est un fichier `.c` géant, avec seulement du
code C.

    cc -E main.c        montre le résultat de cette phase

**2. La compilation.** Elle traduit le C en assembleur.

**3. L'assemblage.** Il traduit l'assembleur en code machine, dans un fichier
objet `.o`. Celui-ci ne tourne pas encore : il a des trous là où les fonctions
d'autres fichiers devraient être.

    cc -c main.c        s'arrête ici, et te donne le main.o

**4. L'édition de liens.** Elle assemble les `.o` et les bibliothèques, remplit
les trous, et produit l'exécutable.

## Pourquoi savoir ça aide

Parce que les messages d'erreur sont différents à chaque phase, et ils te disent
où chercher.

| message | phase | cause typique |
|---|---|---|
| `No such file or directory` sur un include | 1 | mauvais chemin, `-I` manquant |
| `expected ';' before` | 2 | une erreur de syntaxe de ta part |
| `implicit declaration of function` | 2 | un `#include` ou un prototype manquant |
| `undefined reference to` | 4 | la fonction n'est dans aucun `.o` ni bibliothèque |

Le `undefined reference` est celui qui embrouille le plus, parce que le code
compile et n'échoue qu'à la fin. Il veut dire : « je sais que cette fonction
existe (j'ai vu le prototype), mais je ne trouve pas son corps ».

## Les flags de la 42

    cc -Wall -Wextra -Werror main.c -o programme

| flag | fait |
|---|---|
| `-Wall` | active les avertissements courants |
| `-Wextra` | en active quelques autres |
| `-Werror` | transforme tout avertissement en erreur |

Ils sont obligatoires dans tous les projets. La moulinette compile avec eux, et
un projet qui ne compile que sans eux est recalé.

Le `-Werror` a l'air hostile et c'est le meilleur des trois : un avertissement du
compilateur est presque toujours un bug qui te prévient d'avance.

## D'autres que tu utiliseras

| flag | à quoi il sert |
|---|---|
| `-o nom` | comment s'appelle le résultat |
| `-c` | s'arrête à la phase 3, produit un `.o` |
| `-I dossier` | où chercher les en-têtes |
| `-g` | garde l'information pour le débogueur |
| `-fsanitize=address` | détecte les erreurs de mémoire à l'exécution |

Le `cc` et le `gcc` sont pratiquement la même chose sur la plupart des systèmes
Linux ; le `cc` est le nom générique et c'est celui que les subjects utilisent.
