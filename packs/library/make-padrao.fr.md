# Makefile : les règles de motif

## La forme

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

Le `%` correspond à n'importe quel nom, et il correspond **au même nom** des deux
côtés.

Ces deux lignes remplacent quarante règles identiques. C'est le Makefile que tu
écriras pour le reste du cursus.

## Comment ça marche

Quand le make a besoin du `a.o` et ne trouve pas de règle explicite, il cherche
une règle de motif qui colle. Le `%.o` colle à `a.o` avec `%` valant `a`, et alors
la dépendance `%.c` devient `a.c`.

C'est là que le `$<` et le `$@` passent de la commodité à la nécessité : dans une
règle qui sert n'importe quel nom, il n'y a pas de nom fixe à écrire.

## Le % capture le chemin

    SRCS = main.c src/a.c src/b.c
    OBJS = $(SRCS:.c=.o)

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

Pour construire `src/a.o`, le `%` vaut `src/a` — le chemin entier, pas seulement le
nom. Il n'y a pas besoin d'une règle par dossier.

Et la substitution `$(SRCS:.c=.o)` continue de marcher, parce qu'elle ne change que
le suffixe et laisse le chemin tranquille.

## Des dépendances fixes en plus du motif

    %.o: %.c $(HEADER)
    →   $(CC) $(CFLAGS) -c $< -o $@

Le `$<` reste le `.c`, parce que c'est la première dépendance.

Cette forme est l'habituelle à la 42 et elle a une limite honnête : elle déclare
que **tous** les objets dépendent de **tous** les en-têtes. Avec trois en-têtes,
en changer un recompile tout.

C'est conservateur et correct — ça ne compile jamais contre un vieil en-tête —
mais ça recompile plus que nécessaire. La solution exacte est le `-MMD`.

## Des objets dans un sous-dossier

    OBJS = $(SRCS:%.c=obj/%.o)

    obj/%.o: %.c
    →   @mkdir -p obj
    →   $(CC) $(CFLAGS) -c $< -o $@

Deux choses :

**La substitution avec `%`.** `$(SRCS:.c=.o)` ne change que le suffixe ; pour
changer aussi le chemin il faut la forme avec `%`, qui capture le nom et le remet
de l'autre côté.

**Le dossier doit exister.** Le compilateur ne crée pas de dossiers :
`-o obj/main.o` échoue avec `No such file or directory`. D'où le `mkdir -p` dans
la recette.

## Le make a déjà une règle intégrée

Le make connaît `%.o: %.c` d'usine, donc un Makefile minimal marcherait même sans
la tienne.

Mais la règle intégrée utilise **ses** flags, pas les tiens, et un projet de la 42
doit compiler avec `-Wall -Wextra -Werror`. Écris toujours la tienne.

Pour voir les règles intégrées : `make -p`.

## Les règles de suffixe : ne les utilise pas

Tu en verras dans du vieux code :

    .c.o:
    →   $(CC) -c $<

C'est la forme préhistorique de la même chose. Ça marche, mais c'est moins clair et
moins souple. Utilise `%.o: %.c`.
