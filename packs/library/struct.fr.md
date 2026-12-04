# Les structures

## ce que c'est

Une `struct` est un type que tu construis toi-même : plusieurs valeurs nommées,
stockées ensemble et manipulées comme une seule. C'est ainsi qu'on arrête de
passer sept paramètres à chaque fonction.

## comment on l'écrit

    typedef struct s_pilha
    {
    	int		*valores;
    	int		tamanho;
    	char	nome;
    }	t_pilha;

    t_pilha		a;
    t_pilha		*p;

    a.tamanho = 0;        /* num valor: ponto */
    p->tamanho = 0;       /* num ponteiro: flecha */
    (*p).tamanho = 0;     /* o mesmo, escrito à mão */

    t_pilha		vazia;

    vazia = (t_pilha){0};              /* tudo a zeros */
    ft_memset(&a, 0, sizeof(a));       /* o mesmo, à moda antiga */

## comment ça marche

**Le `typedef` est ce qui t'évite d'écrire `struct` à chaque usage.** Sans lui,
tu écris `struct s_pilha a;` toute ta vie. La Norme de 42 exige que les noms de
`struct` commencent par `s_` et ceux de `typedef` par `t_` : d'où la paire
qu'on voit partout.

**Le point et la flèche sont la même chose.** `p->x` est exactement `(*p).x`.
La flèche existe parce que la version à la main a besoin de parenthèses — sans
elles, `*p.x` essaierait de déréférencer `p.x`.

**Une structure se copie par valeur.** La passer à une fonction copie tous ses
octets, et la fonction travaille sur la copie. C'est pourquoi on passe presque
toujours un pointeur : pour le coût, et pour que la fonction puisse modifier
l'original.

**Le compilateur ajoute des trous.** Entre un `char` et un `int` il y a trois
octets de remplissage, pour que l'`int` tombe sur une adresse multiple de 4.
D'où un `sizeof` plus grand que la somme des champs, et d'où le fait que
comparer deux structures avec `memcmp` peut les déclarer différentes alors que
les champs sont identiques — le remplissage contient n'importe quoi.

**L'ordre des champs change la taille.** `char, int, char` prend 12 octets ;
`char, char, int` en prend 8. Déclarer du plus grand au plus petit est
l'habitude qui évite le gaspillage.

**Un pointeur vers une structure incomplète suffit pour déclarer.** Tu peux
écrire `struct s_no *next;` à l'intérieur de `struct s_no` elle-même : un
pointeur a une taille connue même quand le type n'est pas encore fermé. C'est ce
qui rend les listes liées possibles.

## exemples

Le `t_list` de la libft, la structure que tu verras le plus souvent :

    typedef struct s_list
    {
    	void			*content;
    	struct s_list	*next;
    }	t_list;

Passer par pointeur pour pouvoir modifier :

    void	empurra(t_pilha *p, int valor)
    {
    	p->valores[p->tamanho] = valor;
    	p->tamanho++;
    }

    empurra(&a, 42);      /* o & dá o endereço */

Une structure qui regroupe tout ce dont un programme a besoin — le motif du
minishell :

    typedef struct s_estado
    {
    	char	**ambiente;
    	int		ultimo_codigo;
    	int		entrada;
    	int		saida;
    }	t_estado;

    int	executa(t_estado *estado, char **comando);

Initialiser sans oublier de champ :

    t_pilha	nova;

    nova = (t_pilha){0};          /* C99: tudo a zeros, campo novo incluído */
    nova.valores = malloc(sizeof(int) * 100);
    if (!nova.valores)
    	return (0);

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `p.campo` sur un pointeur | ne compile pas | `p->campo` |
| `*p.campo` | déréférence la mauvaise chose | `(*p).campo` ou `p->campo` |
| passer la structure et attendre un changement | la fonction modifie la copie | passer `&a` |
| `memcmp(&a, &b, sizeof(a))` | le remplissage contient des déchets | comparer champ par champ |
| `t_pilha a;` puis lire `a.tamanho` | déchets de la pile | initialiser avant de lire |
| `struct s_no next;` à l'intérieur d'elle-même | type incomplet : ne compile pas | `struct s_no *next;` |
| `sizeof(p)` pour la taille de la structure | donne 8, celle du pointeur | `sizeof(*p)` ou `sizeof(t_pilha)` |

## voir aussi

- **les listes liées** — des structures qui pointent vers des structures
- **les pointeurs** — ce que la flèche fait en dessous
- **la mémoire dynamique (malloc, free)** — où vivent les structures qui durent
- **les fichiers d'en-tête et les gardes d'inclusion** — où se déclare une structure
- **la Norme de 42** — les règles de nommage `s_` et `t_`
