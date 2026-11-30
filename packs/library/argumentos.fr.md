# argc et argv

## La signature

    int main(int argc, char **argv)

| nom | est |
|---|---|
| `argc` | combien d'arguments, **y compris** le nom du programme |
| `argv` | le tableau des arguments, sous forme de chaînes |

## Ce qui arrive là-dedans

Pour `./programme salut monde` :

    argc = 3

    argv[0] = "./programme"
    argv[1] = "salut"
    argv[2] = "monde"
    argv[3] = NULL

Deux choses à retenir :

**`argv[0]` est le nom du programme.** Les vrais arguments commencent à
`argv[1]`, et c'est pour ça que `argc` vaut toujours au moins 1.

**`argv[argc]` est NULL.** Le tableau finit toujours par un pointeur nul, ce qui
permet de le parcourir sans connaître `argc` :

    i = 0;
    while (argv[i])
    {
        write(1, argv[i], strlen(argv[i]));
        i++;
    }

## Valider d'abord

    if (argc != 2)
    {
        write(2, "usage : ./programme <fichier>\n", 30);
        return (1);
    }

Un programme qui suppose qu'il a reçu ce qu'il attendait échoue de façon
déroutante. Vérifie `argc` **avant** de toucher à `argv[1]`.

Remarque deux choses : le message va vers le descripteur `2`, qui est le stderr,
et le programme sort avec `1`. C'est la convention, et c'est ce qui permet à celui
qui appelle le programme de distinguer la réussite de l'échec.

## Tout arrive sous forme de texte

    ./programme 42

`argv[1]` est la chaîne `"42"`, pas le nombre 42. Pour avoir le nombre, on le
convertit :

    int n = atoi(argv[1]);

C'est pour ça que `ft_atoi` existe si tôt dans le cursus : sans lui, un programme
ne peut pas recevoir de nombres.

## Le shell découpe les arguments

    ./programme salut monde            deux arguments
    ./programme "salut monde"          un argument

Ce qui décide où un argument se termine, c'est le **shell**, pas ton programme.
Il reçoit la liste déjà séparée.

C'est pour ça qu'un fichier avec des espaces dans son nom a besoin de guillemets
sur la ligne de commande — sinon le programme reçoit deux arguments et n'en
trouve aucun.

## char **argv

Les deux astérisques veulent dire « pointeur vers pointeur vers char » : un
tableau de chaînes.

    char **argv
      │
      ├── argv[0] ──→ ['.']['/']['p']...['\0']
      ├── argv[1] ──→ ['s']['a']['l']['u']['t']['\0']
      └── argv[2] ──→ NULL

Ça s'écrit aussi `char *argv[]`. Les deux formes sont équivalentes dans une
signature de fonction.

C'est la même structure que `ft_split` renvoie, et comprendre `argv` est la
meilleure préparation pour l'écrire.
