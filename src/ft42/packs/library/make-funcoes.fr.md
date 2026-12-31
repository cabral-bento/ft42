# Les fonctions de texte de make

## ce que c'est

make n'a ni boucles ni listes : il a du **texte séparé par des espaces** et des
fonctions qui le transforment. C'est avec elles qu'un Makefile découvre ses
sources, en dérive les objets et cesse d'avoir une ligne par fichier.

## comment on l'écrit

    $(subst velho,novo,texto)          troca em todo o texto
    $(patsubst %.c,%.o,$(SRCS))        troca por padrão
    $(SRCS:.c=.o)                      a forma curta do patsubst

    $(addprefix obj/,$(FILES))         põe à frente de cada palavra
    $(addsuffix .o,$(NAMES))           põe atrás de cada palavra
    $(notdir src/main.c)               main.c
    $(dir src/main.c)                  src/
    $(basename src/main.c)             src/main      (tira a extensão)
    $(suffix src/main.c)               .c

    $(wildcard src/*.c)                o que existe em disco
    $(filter %.c,$(FILES))             fica com o que casa
    $(filter-out main.c,$(SRCS))       tira o que casa
    $(sort $(LISTA))                   ordena E remove repetidos
    $(words $(SRCS))                   quantas palavras
    $(word 2,$(SRCS))                  a segunda (conta de 1)
    $(firstword $(SRCS))               a primeira

    $(foreach d,$(DIRS),$(wildcard $(d)/*.c))   um ciclo, em texto
    $(shell find . -name '*.c')        a saída de um comando
    $(if $(DEBUG),-g,-O2)              escolha
    $(strip $(X))                      tira espaços a mais

    $(info mensagem)                   escreve ao ler o Makefile
    $(warning aviso)                   idem, com ficheiro e linha
    $(error falta o ficheiro)          interrompe com erro

## comment ça marche

**Tout est une liste de mots séparés par des espaces.** Pas de virgules, pas de
guillemets, et un espace en trop est un mot vide en trop. C'est pourquoi
`$(SRCS) ` avec un espace à la fin marche encore, mais
`$(addprefix obj/, $(FILES))` — avec un espace après la virgule — met l'espace
**dans** le préfixe.

**Les arguments se séparent par des virgules, et l'espace après la virgule
compte.** C'est l'erreur numéro un des fonctions de make :
`$(subst a, b, texto)` remplace `a` par ` b` et cherche dans ` texto`.

**Le `%` est le joker des fonctions de motif.** Dans `patsubst`, il attrape
n'importe quoi et réapparaît de l'autre côté : `$(patsubst %.c,%.o,main.c
util.c)` donne `main.o util.o`.

**La forme courte `$(SRCS:.c=.o)` est un `patsubst` déguisé** et ne remplace que
la **fin** de chaque mot. Pour toute autre transformation, c'est le `patsubst`
complet.

**Le `wildcard` regarde le disque ; le `patsubst` non.** `$(wildcard src/*.c)`
donne les fichiers qui existent **au moment où make lit le Makefile** — un
fichier créé par la compilation elle-même n'apparaît pas.

**Le `sort` supprime aussi les doublons.** C'est la façon la plus courte de
dédupliquer une liste, avec l'effet de bord de la trier — ce qui parfois compte
et parfois non.

**Le `shell` lance une commande à la **lecture** du Makefile**, pas à
l'exécution de la règle. Dans une recette, la commande est lancée par le shell
normalement et on n'utilise pas le `$(shell ...)`.

**Il y a deux sortes d'affectation et la différence compte.** `=` est
récursive : la valeur est réévaluée à chaque usage. `:=` est simple : elle
évalue une fois, sur la ligne où elle est. Avec `$(shell ...)` ou
`$(wildcard ...)` à droite, le `=` lance la commande **toutes** les fois.

**Le `$$` est un `$` littéral pour le shell.** Dans une recette, `$(VAR)` est à
make et `$$VAR` est au shell. Oublier l'un des deux dollars cause la moitié des
« ça marche en ligne de commande et pas dans le Makefile ».

## exemples

La paire qui apparaît dans tous les Makefiles de la 42 :

    SRCS = main.c util.c parse.c
    OBJS = $(SRCS:.c=.o)

Des objets dans un sous-dossier, à partir de sources dans un autre :

    SRCS = src/main.c src/util.c
    OBJS = $(patsubst src/%.c,obj/%.o,$(SRCS))

La même chose avec les fonctions de chemin, quand les sources sont éparpillées :

    OBJS = $(addprefix obj/,$(notdir $(SRCS:.c=.o)))

Découvrir les sources sans les écrire à la main :

    SRCS = $(wildcard src/*.c)
    SRCS = $(shell find src -name '*.c')     # desce pelas subpastas

Des sources dans plusieurs dossiers, avec une boucle :

    DIRS = src src/parse src/exec
    SRCS = $(foreach d,$(DIRS),$(wildcard $(d)/*.c))

Retirer le `main.c` pour construire une bibliothèque de test :

    LIB_SRCS = $(filter-out src/main.c,$(SRCS))

Un message utile, et une erreur qui arrête :

    $(info a compilar $(words $(SRCS)) ficheiros)

    ifndef NAME
        $(error o NAME não está definido)
    endif

Des flags qui changent avec une variable de l'extérieur :

    CFLAGS = -Wall -Wextra -Werror $(if $(DEBUG),-g -fsanitize=address,-O2)

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `$(addprefix obj/, $(F))` | le préfixe devient `obj/ ` avec un espace | pas d'espace après la virgule |
| `$(SRCS:.c=.o)` pour changer de dossier | ça ne change que le suffixe | `$(patsubst src/%.c,obj/%.o,...)` |
| `SRCS = $(shell find ...)` avec `=` | lance le `find` à chaque usage | `:=` |
| `$(wildcard obj/*.o)` pour les objets | liste ce qui existe **déjà** | le dériver des sources |
| `$$(VAR)` dans une recette | le shell ne connaît pas la variable de make | `$(VAR)` |
| `$(VAR)` pour une variable de shell | make la développe en vide | `$$VAR` |
| `$(error ...)` dans une recette | make s'arrête à la **lecture**, pas à l'exécution | `exit 1` dans la recette |
| une ligne par fichier | 40 règles identiques | règle de motif + `patsubst` |

## voir aussi

- **les variables du Makefile** — `=`, `:=`, `?=`, `+=` et d'où viennent les valeurs
- **les règles de motif** — le `%` du côté des règles
- **les variables automatiques** — `$@`, `$<`, `$^`
- **les conditionnelles dans le Makefile** — `ifeq`, `ifdef` et les flags qui changent
- **le Makefile complet** — là où tout ça se réunit
