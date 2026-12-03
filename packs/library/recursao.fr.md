# La récursion

## ce que c'est

Une fonction qui s'appelle elle-même. Elle sert aux problèmes qui contiennent
une version plus petite d'eux-mêmes : parcourir une liste, descendre un arbre,
afficher un nombre chiffre par chiffre.

## comment on l'écrit

    int	factorial(int n)
    {
    	if (n <= 1)
    		return (1);              /* o caso base: para aqui */
    	return (n * factorial(n - 1));   /* o caso recursivo */
    }

    void	ft_putnbr(int n)
    {
    	if (n >= 10)
    		ft_putnbr(n / 10);       /* primeiro os dígitos de cima */
    	ft_putchar(n % 10 + '0');    /* depois este */
    }

    int	tamanho(t_list *lst)
    {
    	if (!lst)
    		return (0);
    	return (1 + tamanho(lst->next));
    }

## comment ça marche

**Toute récursion a besoin d'un cas de base.** C'est la branche qui ne
s'appelle pas elle-même. Sans lui, la fonction descend pour toujours — jusqu'à
épuiser la pile.

**Chaque appel a ses propres variables.** Un `int i` dans une fonction
récursive existe une fois par appel, dans un cadre à lui sur la pile. C'est ce
qui rend la récursion possible, et c'est ce qui la rend coûteuse.

**La limite est la pile, pas la patience.** La pile d'un processus fait
quelques mégaoctets (8 Mo est la norme sous Linux). Chaque appel prend quelques
dizaines d'octets, donc la profondeur maximale est de l'ordre des centaines de
milliers. Au-delà, le programme meurt avec `SIGSEGV` — un débordement de pile.

**Le travail avant ou après l'appel change l'ordre.** Dans `ft_putnbr`, l'appel
vient avant le `ft_putchar`, et c'est ce qui fait sortir les chiffres dans le
bon ordre. Échanger les deux lignes affiche le nombre à l'envers.

**La récursion terminale n'est pas optimisée en C — pas avec garantie.** Dans
les langages fonctionnels, un appel qui est la dernière chose que fait la
fonction devient une boucle. GCC le fait avec `-O2`, parfois. On ne peut pas
compter dessus.

**Toute récursion peut s'écrire comme une boucle.** Avec une pile explicite,
toujours. La récursion n'est pas plus puissante — elle est plus courte quand le
problème a la bonne forme, et plus confuse quand il ne l'a pas.

## exemples

La somme d'une liste liée, qui est une récursion naturelle :

    int	soma(t_list *lst)
    {
    	if (!lst)
    		return (0);
    	return (*(int *)lst->content + soma(lst->next));
    }

Chercher dans un arbre binaire — le cas où la récursion est clairement
meilleure :

    t_no	*procura(t_no *raiz, int valor)
    {
    	if (!raiz || raiz->valor == valor)
    		return (raiz);
    	if (valor < raiz->valor)
    		return (procura(raiz->esquerda, valor));
    	return (procura(raiz->direita, valor));
    }

Fibonacci récursif — l'exemple qui montre le danger :

    int	fib(int n)
    {
    	if (n < 2)
    		return (n);
    	return (fib(n - 1) + fib(n - 2));
    }
    /* fib(40) faz mais de 300 milhões de chamadas */

Le même, itératif, en `n` étapes :

    int	fib(int n)
    {
    	int	a = 0;
    	int	b = 1;
    	int	t;

    	while (n-- > 0)
    	{
    		t = a + b;
    		a = b;
    		b = t;
    	}
    	return (a);
    }

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| une récursion sans cas de base | débordement de pile et `SIGSEGV` | un `if` qui retourne sans appeler |
| le cas de base après l'appel | il n'est jamais atteint | tester **avant** de descendre |
| `f(n)` au lieu de `f(n - 1)` | appel infini avec la même valeur | se rapprocher du cas de base |
| `fib` récursif pour un grand `n` | des minutes ou des heures | version itérative, ou mémoïsation |
| une récursion sur un grand tableau | pile épuisée | une boucle |
| oublier le `return` avant l'appel | retourne n'importe quoi | `return (f(...));` |
| allouer avant le cas d'erreur récursif | une fuite à chaque niveau | libérer en remontant |

## voir aussi

- **les listes liées** — la structure où la récursion se lit le mieux
- **la pile et le tas** — où vivent les cadres d'appel
- **les arbres syntaxiques** — la vraie récursion, dans minishell
- **les boucles (while, for)** — l'alternative, toujours possible
- **déclarer et appeler des fonctions** — ce qui se passe dans un appel
