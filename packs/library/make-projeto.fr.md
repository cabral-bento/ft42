# Le Makefile d'un projet de la 42

## ce que c'est

Les règles que la moulinette vérifie, et la forme que prend le Makefile de
chaque archétype de projet : bibliothèque, programme, deux binaires, avec bonus,
avec `-D`, avec deux bibliothèques, en C++.

## comment on l'écrit

Le squelette qui sert à 90 % des projets :

    NAME = programa
    CC = cc
    CFLAGS = -Wall -Wextra -Werror
    SRCS = main.c util.c
    OBJS = $(SRCS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS)
    →   $(CC) $(CFLAGS) $(OBJS) -o $(NAME)

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

    clean:
    →   rm -f $(OBJS)

    fclean: clean
    →   rm -f $(NAME)

    re: fclean all

    .PHONY: all clean fclean re

Et les variantes par archétype :

    biblioteca      ar rcs $(NAME) $(OBJS)        NAME = libft.a
    com bónus       bonus: $(OBJS) $(BONUS_OBJS)
    com -D          CFLAGS += -D BUFFER_SIZE=42
    com libft       $(NAME): $(OBJS) $(LIBFT)  +  $(MAKE) -C libft
    dois binários   all: $(CLIENT) $(SERVER)
    pthreads        LDFLAGS += -lpthread
    MLX no Linux    -Lmlx -lmlx -lXext -lX11 -lm -lz
    C++             CXX = c++   CXXFLAGS = -Wall -Wextra -Werror -std=c++98

## comment ça marche

**Les cinq règles obligatoires sont `all`, `clean`, `fclean`, `re` et
`$(NAME)`.** S'il en manque une, le projet vaut `0`. Et elles doivent faire
exactement ce que leur nom dit : le `clean` enlève les objets, le `fclean`
enlève les objets **et** le binaire, le `re` est un `fclean` suivi d'un `all`.

**Il ne doit pas y avoir de relink.** Lancer `make` deux fois de suite ne doit
rien refaire la seconde fois. Les causes sont toujours les mêmes : une cible qui
ne correspond pas au fichier produit, un `all` sans `.PHONY`, une dépendance
dont la date change toute seule (un dossier, une cible factice).

**Les flags `-Wall -Wextra -Werror` sont obligatoires.** Et elles doivent être
sur la compilation des objets, pas seulement sur la liaison — c'est là que les
avertissements apparaissent.

**Le `wildcard` est généralement interdit.** La liste des sources s'écrit à la
main, et la raison est concrète : la moulinette évalue ce que **git** suit, et un
`wildcard` peut attraper des fichiers absents du dépôt, ou en rater qui y sont.

**Pas de `.o` dans le dépôt.** Le `.gitignore` doit les exclure, et le `fclean`
doit les supprimer — y compris ceux des sous-dossiers et ceux de la
bibliothèque.

**Sa propre bibliothèque se lie comme un fichier, pas comme une cible
factice.** Le `$(NAME)` dépend de `libft/libft.a`, qui a une règle appelant
`$(MAKE) -C libft`. Avec une cible `.PHONY` en dépendance, le programme relie à
chaque fois.

**Les bibliothèques vont à la fin de la ligne de liaison.** Le linker lit de
gauche à droite : une bibliothèque placée avant les objets qui l'utilisent est
jetée, et l'erreur est « undefined reference » à une fonction qui est bien là.

**Le bonus compile plus de fichiers, et oblige à reconstruire.** La forme qui ne
mente pas :

    bonus: fclean $(BONUS_OBJS) $(OBJS)
    →   ...

ou un fichier-marqueur qui distingue les deux constructions. Un `make bonus`
après un `make` qui ne relie que ce qui existait déjà n'inclut pas le bonus.

**En C++ c'est `c++` et `-std=c++98`.** Le compilateur est `c++` (pas `g++`), et
le `-std=c++98` est obligatoire dans les modules — c'est pourquoi `auto` et
`nullptr` ne compilent pas.

## exemples

La libft, avec bonus :

    NAME = libft.a
    SRCS = ft_strlen.c ft_strdup.c
    BONUS = ft_lstnew.c ft_lstadd_front.c
    OBJS = $(SRCS:.c=.o)
    BONUS_OBJS = $(BONUS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS)
    →   ar rcs $(NAME) $(OBJS)

    bonus: $(OBJS) $(BONUS_OBJS)
    →   ar rcs $(NAME) $(OBJS) $(BONUS_OBJS)

    .PHONY: all bonus clean fclean re

Le `get_next_line`, avec le `BUFFER_SIZE` qui vient du dehors :

    BUFFER_SIZE ?= 42
    CFLAGS = -Wall -Wextra -Werror -D BUFFER_SIZE=$(BUFFER_SIZE)

Et on le compile avec `make BUFFER_SIZE=1` pour l'évaluer aux extrêmes.

Le `minitalk`, avec deux binaires :

    CLIENT = client
    SERVER = server

    all: $(CLIENT) $(SERVER)

    $(CLIENT): client.o $(LIBFT)
    →   $(CC) $(CFLAGS) client.o $(LIBFT) -o $(CLIENT)

    $(SERVER): server.o $(LIBFT)
    →   $(CC) $(CFLAGS) server.o $(LIBFT) -o $(SERVER)

    fclean: clean
    →   rm -f $(CLIENT) $(SERVER)

Le `so_long`, avec la MiniLibX et deux systèmes :

    UNAME := $(shell uname)
    ifeq ($(UNAME),Darwin)
        MLX_FLAGS = -Lmlx -lmlx -framework OpenGL -framework AppKit
    else
        MLX_FLAGS = -Lmlx -lmlx -lXext -lX11 -lm -lz
    endif

Une cible qui lance le `norminette` avant de rendre :

    norm:
    →   norminette $(SRCS) $(HEADERS)

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `make` deux fois refait des choses | relink : recalé | `-o $@` et `.PHONY` |
| un `clean` qui ne nettoie pas la libft | des déchets dans le dépôt | `$(MAKE) -C libft clean` |
| un `fclean` qui ne supprime pas le binaire | ce n'est qu'un `clean` | `rm -f $(NAME)` |
| `$(NAME): libft` avec `libft` factice | relie à chaque fois | dépendre de `libft/libft.a` |
| `$(CC) $(LIBFT) $(OBJS) -o $@` | undefined reference | bibliothèques à la **fin** |
| `SRCS = $(wildcard *.c)` | interdit, et attrape les mauvais fichiers | liste à la main |
| `-Werror` seulement à la liaison | les avertissements n'apparaissent pas | sur les deux |
| `make bonus` sans reconstruire | relie ce qui était là, sans le bonus | `fclean` avant, ou un marqueur |
| `g++ -std=c++11` dans les modules | recalé | `c++ -std=c++98` |

## voir aussi

- **make pour de vrai** — ordre, parallélisme et `.DELETE_ON_ERROR`
- **conditionnelles et inclusion** — `uname`, `-MMD -MP`, `$(MAKE) -C`
- **les fonctions de texte de make** — comment les listes se dérivent
- **les bibliothèques statiques** — le `ar`, le `ranlib` et l'ordre de liaison
- **la Norme 42** — ce que le `norminette` vérifie, et pourquoi il est dans le Makefile
