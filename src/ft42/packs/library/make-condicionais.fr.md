# Conditionnelles et inclusion dans le Makefile

## ce que c'est

Un Makefile qui change de comportement : flags de débogage, système
d'exploitation, variables venues de l'extérieur, et morceaux de Makefile gardés
dans un autre fichier.

## comment on l'écrit

    ifeq ($(CC),cc)
        ...
    else ifeq ($(CC),clang)
        ...
    else
        ...
    endif

    ifneq ($(DEBUG),)      se NÃO for vazio
    ifdef DEBUG            se estiver definida (mesmo vazia)
    ifndef NAME            se não estiver definida

    include config.mk      lê outro ficheiro; FALHA se não existir
    -include deps.d        lê se existir; ignora se não
    include $(OBJS:.o=.d)  todos os ficheiros de dependências

    make DEBUG=1           variável da linha de comandos (ganha a tudo)
    DEBUG=1 make           variável de ambiente
    export CFLAGS          passa para os sub-make e para as receitas
    $(MAKE) -C dir         chama o make noutra pasta

    alvo: CFLAGS += -g     variável só para este alvo

## comment ça marche

**Les conditionnelles appartiennent à make et vivent dans la marge.** `ifeq` et
`endif` ne prennent pas de TAB : une ligne avec TAB est une recette. Et elles
sont évaluées à la **lecture** du Makefile, pas à l'exécution de la règle —
elles ne peuvent donc pas dépendre de ce qui se passe pendant la compilation.

**`ifeq ($(A),$(B))` compare du texte.** Pas de guillemets, pas d'espaces en
trop : un espace après la virgule entre dans la comparaison. Avec des variables
qui peuvent traîner des espaces, c'est
`ifeq ($(strip $(A)),$(strip $(B)))`.

**« Vide » est la seule notion de faux.** `ifeq ($(DEBUG),)` veut dire « le
DEBUG est vide », et `ifneq ($(DEBUG),)` « il a quelque chose ». Il n'y a ni `0`
ni `false` : `DEBUG=0` est vrai.

**`ifdef` n'est pas `ifneq`.** Le `ifdef` demande si la variable **existe**,
même vide ; le `ifneq ($(X),)` demande si elle a du contenu. `X=` définie mais
vide passe le `ifdef` et échoue au `ifneq`.

**La valeur d'une variable a quatre origines possibles, avec un ordre de
priorité.** Du plus fort au plus faible : `make VAR=valeur` en ligne de
commande, l'affectation dans le Makefile, la variable d'environnement, et la
valeur par défaut de make. C'est pourquoi `make CFLAGS=-O0` bat le `CFLAGS`
écrit dans le fichier — et pourquoi le `?=` existe, pour donner une valeur
seulement quand personne d'autre n'en a donné.

**Le `include` échoue si le fichier manque ; le `-include` non.** C'est toute la
différence pour les dépendances automatiques : à la première compilation les
`.d` n'existent pas encore, et un `include` arrêterait make.

**Ce que le `include` apporte, c'est du texte, à l'endroit où il est.**
Variables, règles, conditionnelles — tout ce qu'un Makefile peut contenir. C'est
comme ça qu'on découpe un gros Makefile, et comme ça qu'on partage de la
configuration entre projets.

**Le `export` passe la variable aux sous-make et aux recettes.** Sans lui, une
variable du Makefile parent n'arrive pas à `$(MAKE) -C lib`. Avec `export` elle
arrive comme variable d'environnement — mais elle perd toujours contre une
affectation dans le Makefile enfant.

**Les variables par cible (`cible: CFLAGS += -g`) valent pour la règle et pour
toutes ses dépendances.** C'est la façon propre d'avoir une cible `debug` sans
dupliquer les recettes.

## exemples

Un mode de débogage sans rien dupliquer :

    CFLAGS = -Wall -Wextra -Werror

    ifdef DEBUG
        CFLAGS += -g3 -fsanitize=address
        LDFLAGS += -fsanitize=address
    endif

Et on l'utilise avec `make DEBUG=1`.

Une cible de débogage, avec variable par cible :

    debug: CFLAGS += -g3 -fsanitize=address
    debug: re

Détecter le système, ce qui fait marcher un Makefile sur Mac et sur Linux :

    UNAME := $(shell uname)

    ifeq ($(UNAME),Darwin)
        MLX = -framework OpenGL -framework AppKit
    else
        MLX = -lXext -lX11 -lm
    endif

Exiger une variable, avec un message utile :

    ifndef DESTINO
        $(error define o DESTINO: make instalar DESTINO=/opt)
    endif

De la configuration dans un fichier à part :

    # config.mk
    CC = clang
    CFLAGS = -Wall -Wextra -Werror -O2

    # Makefile
    include config.mk

Les dépendances automatiques — le patron complet :

    CFLAGS += -MMD -MP
    OBJS = $(SRCS:.c=.o)

    -include $(OBJS:.o=.d)

Le `-MMD` fait écrire au compilateur un `.d` par objet, avec les en-têtes dont
il dépend ; le `-include` les lit ; le `-MP` évite une erreur quand un en-tête
est supprimé. Trois lignes, et plus jamais un `make` qui ne recompile pas ce
qu'il devrait.

Appeler make dans un autre dossier :

    $(LIBFT):
    →   $(MAKE) -C libft

Le `$(MAKE)` et non `make` : il préserve les options (`-j`, `-n`) et évite les
avertissements.

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `ifeq` avec un TAB devant | c'est lu comme une recette | dans la marge, sans TAB |
| `ifeq ($(A), $(B))` | l'espace entre dans la comparaison | pas d'espace après la virgule |
| `ifeq ($(DEBUG),0)` en attendant faux | `0` est du texte, donc vrai | `ifeq ($(DEBUG),)` |
| `ifdef` pour tester le contenu | `X=` vide passe | `ifneq ($(X),)` |
| `include deps.d` à la première compilation | make s'arrête : le fichier manque | `-include` |
| `make` au lieu de `$(MAKE)` | perd le `-j`, avertit | `$(MAKE) -C dir` |
| une variable sans `export` dans un sous-make | l'enfant ne la voit pas | `export VAR` |
| `CFLAGS = -O2` en espérant battre `make CFLAGS=-O0` | la ligne de commande gagne | `?=`, ou `override` |

## voir aussi

- **les fonctions de texte de make** — le `$(if ...)` pour une seule expression
- **les variables du Makefile** — `=`, `:=`, `?=`, `+=` et la priorité des origines
- **le Makefile récursif** — le `$(MAKE) -C` et ce qu'il coûte
- **les dépendances automatiques** — le `-MMD -MP` expliqué ligne à ligne
- **les scripts robustes** — le même problème (configuration et environnement) dans le shell
