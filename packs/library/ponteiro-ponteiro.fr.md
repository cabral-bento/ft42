# Les pointeurs de pointeurs

## Deux astérisques, deux niveaux

    char **table;

Ça se lit : pointeur vers pointeur vers `char`. En pratique : **un tableau de
chaînes**.

    char **argv
      │
      ├── argv[0] ──→ ['.']['/']['p']...['\0']
      ├── argv[1] ──→ ['s']['a']['l']['u']['t']['\0']
      └── argv[2] ──→ NULL

`argv[1]` est un `char *` — une chaîne. `argv[1][0]` est un `char` — la première
lettre.

## Où il apparaît

**L'`argv` du `main`.** La première fois que tu le croises.

**Le retour du `ft_split`.** Il renvoie un tableau de chaînes, terminé par NULL.

**Modifier un pointeur dans une fonction.** Pour changer la valeur d'un `int`, on
passe `int *`. Pour changer la valeur d'un `char *`, on passe `char **` :

    void liberer(char **p)
    {
        free(*p);
        *p = NULL;          ← le pointeur de l'appelant passe à NULL
    }

    liberer(&s);

C'est pour ça que le `ft_lstadd_front` prend `t_list **lst` : il doit pouvoir
changer le pointeur de la tête de la liste.

## Le terminateur NULL

Un tableau de chaînes ne connaît pas sa taille, tout comme une chaîne ne connaît
pas sa longueur. La convention est la même : **il finit par un NULL**.

    i = 0;
    while (table[i])
    {
        utiliser(table[i]);
        i++;
    }

C'est pour ça que le `ft_split` doit mettre un NULL à la fin, et c'est pour ça que
l'`argv` a `argv[argc] == NULL`.

## Allouer un tableau de chaînes

    char **creer(int n)
    {
        char    **out;
        int     i;

        out = malloc(sizeof(char *) * (n + 1));     ← +1 pour le NULL
        if (!out)
            return (NULL);
        i = 0;
        while (i < n)
        {
            out[i] = malloc(10);
            if (!out[i])
                return (tout_liberer(out, i));      ← nettoyer le déjà fait
            i++;
        }
        out[n] = NULL;
        return (out);
    }

Trois choses qu'on rate toujours :

**Le `+ 1` dans le tableau de pointeurs**, pour que le NULL tienne.

**Le `sizeof(char *)` et pas `sizeof(char)`.** C'est 8 octets contre 1, et
utiliser le mauvais réserve huit fois moins de place qu'il ne t'en faut.

**Nettoyer quand ça échoue à mi-chemin.** Si la troisième allocation échoue, les
deux premières sont déjà faites. Renvoyer NULL sans les libérer est une fuite de
mémoire — et c'est exactement ce que les tests de `malloc` qui échoue cherchent.

## Libérer

    void liberer(char **table)
    {
        int i;

        i = 0;
        while (table[i])
        {
            free(table[i]);         ← d'abord chaque chaîne
            i++;
        }
        free(table);                ← puis le tableau
    }

**L'ordre compte.** Si tu libères la `table` d'abord, tu perds les adresses des
chaînes et tu ne peux plus les libérer : fuite garantie.

## Trois astérisques

Ils existent, et ils veulent presque toujours dire que la structure de données est
mauvaise. Si tu arrives à `char ***`, ça vaut la peine de t'arrêter et de penser à
une `struct`.
