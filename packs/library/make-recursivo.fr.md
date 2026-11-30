# Makefile : sous-dossiers et make récursif

## Appeler le make depuis un autre dossier

    $(LIBFT):
    →   $(MAKE) -C libft

À partir du ft_printf, tes projets utilisent le libft comme sous-projet, et il a
son propre Makefile.

## -C entre dans le dossier

`-C libft` change de dossier et lance le make là-bas. C'est mieux que
`cd libft && make` parce que chaque ligne de recette est un nouveau shell et le
`cd` ne persiste pas entre les lignes.

## $(MAKE) et pas make

Utilise toujours la variable, jamais le mot littéral. Deux raisons :

**Elle respecte le bon exécutable** quand il y a plus d'un make installé.

**Elle passe les options du parent au fils** — en particulier le `-j` du
parallélisme. Avec un `make` littéral, un `make -j8` perdrait le parallélisme dans
les sous-dossiers.

## Le projet complet

    NAME = programme
    LIBFT = libft/libft.a
    OBJS = $(SRCS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS) $(LIBFT)
    →   $(CC) $(OBJS) $(LIBFT) -o $@

    $(LIBFT):
    →   @$(MAKE) -C libft

    clean:
    →   rm -f $(OBJS)
    →   @$(MAKE) -C libft clean

    fclean: clean
    →   rm -f $(NAME)
    →   @$(MAKE) -C libft fclean

Le `clean` et le `fclean` **doivent descendre** dans le sous-dossier, sinon le
`fclean` laisse le `libft.a` et les objets du libft derrière, et le `git status` ne
ressort pas propre.

## L'ordre sur la ligne d'édition de liens

    $(CC) $(OBJS) $(LIBFT) -o $@

**Les objets d'abord, les bibliothèques ensuite.** Le linker lit la ligne de gauche
à droite et, quand il rencontre une bibliothèque, n'en tire que les symboles encore
manquants.

Si la bibliothèque vient d'abord, rien ne manque encore, elle est jetée, et tu
reçois `undefined reference` pour des fonctions qui sont clairement dedans.

C'est l'une des erreurs qui fait perdre le plus de temps, parce que le message ne
suggère pas la cause.

## La limite de ce modèle

    $(LIBFT):
    →   @$(MAKE) -C libft

Cette cible n'a pas de dépendances, donc le make ne la construit que si le `.a`
n'existe pas. Si tu touches à un `.c` dans le `libft/`, le make de l'extérieur **ne
s'en aperçoit pas**.

Deux solutions, toutes deux avec un coût :

**Déclarer la cible comme `.PHONY`.** Le make de l'intérieur est alors appelé
chaque fois et décide lui-même s'il y a du travail. Coût : le `$(NAME)` relie
chaque fois, parce qu'il dépend d'un phony.

**Une dépendance d'ordre seulement**, qui règle les deux :

    $(LIBFT): | libft_build

    libft_build:
    →   @$(MAKE) -C libft

    .PHONY: libft_build

Le `|` fait lancer le `libft_build` au make sans comparer sa date pour décider s'il
refait la cible. La décision de relier continue de ne dépendre que de la vraie date
du `.a`.

## Il n'y a pas de solution parfaite

Le make récursif a des limites connues : le make de l'extérieur ne voit pas le
graphe de dépendances de celui de l'intérieur, donc il ne peut ni prendre de
décisions informées ni bien paralléliser.

Les gros projets utilisent un Makefile unique qui connaît tout l'arbre. Pour la 42,
le récursif est ce que les subjects supposent et il suffit — il faut juste savoir
où sont les limites.
