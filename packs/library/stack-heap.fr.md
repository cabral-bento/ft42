# La pile et le tas

## Deux zones de mémoire, avec des règles différentes

| | la pile (*stack*) | le tas (*heap*) |
|---|---|---|
| qui la gère | le compilateur | toi |
| durée de vie | jusqu'à ce que la fonction sorte | jusqu'à ton `free` |
| taille | petite (dans les 8 Mo) | limitée par la machine |
| vitesse | très rapide | plus lente |
| comment on l'utilise | `int x;` | `malloc` |

## La pile

Chaque appel de fonction empile un **frame** : les variables locales, les
arguments, et l'adresse de retour. Quand la fonction se termine, le frame est
dépilé.

    void f(void)
    {
        int x = 1;      vit dans le frame de f
    }                   disparaît ici

C'est rapide parce que ça ne fait que déplacer un pointeur. Et c'est automatique :
il n'y a pas moyen d'oublier de libérer.

La limitation, c'est la durée de vie. L'adresse d'une variable locale cesse d'être
valide quand la fonction sort :

    char *mauvais(void)
    {
        char buffer[10];
        return (buffer);        ← invalide
    }

## Le débordement de pile

La pile est petite. Deux façons de l'épuiser :

**Une récursion sans fin.** Chaque appel empile un frame ; sans cas d'arrêt, la
pile se remplit.

    void f(void) { f(); }       stack overflow

**Des tableaux locaux énormes.**

    void f(void)
    {
        int enorme[10000000];   10 Mo sur la pile : ça éclate
    }

Pour les grosses données, le tas.

## Le tas

    char *s = malloc(100);
    ...
    free(s);

Tu demandes un bloc, tu l'utilises, tu le rends. Le bloc vit jusqu'au `free`, peu
importe quelles fonctions sont entrées et sorties.

C'est ce qui permet à une fonction de renvoyer de la mémoire :

    char *bon(void)
    {
        char *s = malloc(10);

        if (!s)
            return (NULL);
        s[0] = '\0';
        return (s);           ← valide : la mémoire est sur le tas
    }

**Celui qui la reçoit devient responsable de la libérer.** C'est un contrat
implicite, et ça vaut la peine de le documenter : « l'appelant doit libérer le
résultat ».

## Les problèmes du tas

**La fuite de mémoire.** Allouer et ne pas libérer. Le programme grandit jusqu'à
épuiser la mémoire. Dans un exercice on ne le remarque pas ; sur un serveur qui
tourne des mois, ça tue la machine.

**Le double free.** Libérer deux fois le même bloc. Ça corrompt les structures
internes de l'allocateur et le programme avorte, souvent bien loin de la cause.

**Le use after free.** Utiliser le pointeur après le `free`. L'adresse est
toujours là, la mémoire n'est plus à toi.

L'habitude qui évite les deux derniers : **mettre le pointeur à NULL après avoir
libéré.**

    free(s);
    s = NULL;

`free(NULL)` est sûr et ne fait rien, donc un double free devient inoffensif.

## Comment on les trouve

    cc -fsanitize=address -g main.c -o programme
    ./programme

    valgrind --leak-check=full ./programme

Le sanitizer est plus rapide et donne la ligne exacte. Le valgrind n'a pas besoin
de recompiler et trouve plus de types de problèmes. Utilise les deux.

## Où vivent les autres choses

En plus de la pile et du tas, un programme a :

- la zone de **code**, en lecture seule ;
- les **constantes**, y compris les chaînes littérales — c'est pour ça que
  `char *s = "salut"; s[0] = 'S';` plante ;
- les variables **globales et `static`**, qui durent tout le programme.
