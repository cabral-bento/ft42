# Les pointeurs de fonction

## ce que c'est

Une variable qui garde l'adresse d'une fonction — et qu'on peut appeler. C'est
ainsi qu'on passe du comportement à une fonction en C : `ft_lstmap` reçoit la
fonction qui transforme, `qsort` reçoit celle qui compare.

## comment on l'écrit

    int		dobro(int n) { return (n * 2); }

    int		(*f)(int);          /* ponteiro para função que recebe int e devolve int */

    f = dobro;                  /* o nome da função já é o endereço */
    f = &dobro;                 /* o mesmo, explícito */
    printf("%d", f(21));        /* chamar */
    printf("%d", (*f)(21));     /* o mesmo, à mão */

    void	ft_lstiter(t_list *lst, void (*f)(void *));
    char	*ft_strmapi(char const *s, char (*f)(unsigned int, char));

    int		(*tabela[4])(int);  /* array de 4 ponteiros para função */

## comment ça marche

**Le type est la signature.** `int (*f)(int)` se lit de l'intérieur vers
l'extérieur : `f` est un pointeur vers une fonction qui prend un `int` et rend
un `int`. Les parenthèses autour du `*` sont obligatoires — sans elles,
`int *f(int)` est une fonction qui rend un `int *`.

**Le nom d'une fonction est son adresse.** Contrairement aux tableaux, pas
besoin du `&` (même s'il marche). Et appeler à travers le pointeur n'a pas
besoin du `*` non plus : `f(21)` et `(*f)(21)` sont la même chose.

**La signature doit correspondre exactement.** Passer un `void (*)(char *)` là
où on attend un `void (*)(void *)` ne compile pas — et c'est l'avertissement le
plus déroutant du C, parce que le message montre deux types presque identiques.

**Un `typedef` rend ça lisible.** `typedef int (*t_op)(int, int);` puis
`t_op tabela[4];`. La Norme de 42 l'autorise, et c'est ce qui permet à un
minishell d'avoir une table de builtins au lieu de quinze `else if`.

**On ne peut pas le convertir en `void *` en C pur.** La norme ne garantit pas
qu'un pointeur de fonction et un pointeur de données ont la même taille. POSIX
le garantit (c'est ce qui fait marcher `dlsym`), mais le compilateur avertit.

**Le coût est un appel indirect.** Le processeur ne sait pas où il va avant de
lire le pointeur, donc il prédit moins bien le saut. Négligeable pour un appel
par élément ; mesurable dans une boucle serrée sur des millions.

## exemples

Appliquer une fonction à chaque élément — le motif `map` :

    void	aplica(int *tab, int n, int (*f)(int))
    {
    	int	i;

    	i = 0;
    	while (i < n)
    	{
    		tab[i] = f(tab[i]);
    		i++;
    	}
    }

Une table d'opérations, qui remplace une chaîne de `if` :

    typedef int	(*t_op)(int, int);

    static int	soma(int a, int b) { return (a + b); }
    static int	sub(int a, int b) { return (a - b); }

    int	calcula(char operador, int a, int b)
    {
    	const char	*nomes = "+-";
    	t_op		ops[2] = {soma, sub};
    	int			i;

    	i = 0;
    	while (nomes[i])
    	{
    		if (nomes[i] == operador)
    			return (ops[i](a, b));
    		i++;
    	}
    	return (0);
    }

Une comparaison passée de l'extérieur — ce qui rend un tri générique :

    void	ordena(int *tab, int n, int (*antes)(int, int))
    {
    	int	i;
    	int	j;
    	int	t;

    	i = 0;
    	while (i < n)
    	{
    		j = i + 1;
    		while (j < n)
    		{
    			if (!antes(tab[i], tab[j]))
    			{
    				t = tab[i];
    				tab[i] = tab[j];
    				tab[j] = t;
    			}
    			j++;
    		}
    		i++;
    	}
    }

Le `del` que la libft demande, et la raison de son existence :

    void	ft_lstclear(t_list **lst, void (*del)(void *));
    /* a lista não sabe o que guarda, por isso não sabe como o libertar */

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `int *f(int)` | déclare une fonction qui rend `int *` | `int (*f)(int)` |
| `f = dobro()` | l'appelle et garde le résultat | `f = dobro` |
| une signature avec un paramètre de trop | ne compile pas, erreur déroutante | copier la signature du prototype |
| `void *` pour garder une fonction | non garanti par la norme | un pointeur de fonction |
| appeler `f` sans vérifier `NULL` | saut à l'adresse 0 | `if (f) f(x);` |
| passer une fonction `static` vers l'extérieur | marche, et le nom reste invisible | c'est correct : c'est l'adresse qui voyage |
| pas de `typedef` pour un tableau | `int (*t[4])(int)` est illisible | `typedef` et `t_op t[4]` |

## voir aussi

- **déclarer et appeler des fonctions** — ce qu'est une fonction avant d'être une adresse
- **les pointeurs** — ce qu'est une adresse
- **les listes liées** — où `del` et `f` apparaissent dans la libft
- **les structures** — garder du comportement à côté des données
- **les algorithmes de tri et la complexité** — pourquoi la comparaison vient de l'extérieur
