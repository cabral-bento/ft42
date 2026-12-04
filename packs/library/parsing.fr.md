# L'analyse syntaxique de texte

## ce que c'est

Transformer du texte en quelque chose avec quoi le programme peut travailler :
des nombres, des mots, des commandes, un arbre. Ça commence à un `atoi` qui sait
échouer et ça finit au minishell.

## comment on l'écrit

    /* 1. medir, 2. validar, 3. converter — por esta ordem */

    int	le_numero(const char *s, int *fora)
    {
    	long	valor;
    	int		digitos;

    	valor = 0;
    	digitos = 0;
    	while (*s >= '0' && *s <= '9')
    	{
    		valor = valor * 10 + (*s - '0');
    		s++;
    		digitos++;
    	}
    	if (!digitos || *s)        /* nada, ou lixo depois */
    		return (0);
    	*fora = (int)valor;
    	return (1);
    }

    /* o ciclo de qualquer parser: salta separadores, lê um campo, repete */
    while (*s)
    {
    	while (*s && separador(*s))
    		s++;
    	inicio = s;
    	while (*s && !separador(*s))
    		s++;
    	trata(inicio, s - inicio);
    }

## comment ça marche

**Valider n'est pas optionnel, c'est le travail.** Un parser qui accepte tout
n'est pas un parser, c'est une conversion optimiste. La différence entre `atoi`
et un parser, c'est que le second sait dire « ceci n'est pas un nombre ».

**Dis **quoi** et **où**.** La bonne valeur de retour d'un parser est rarement
la seule valeur : c'est la valeur et si ça a marché, ou la valeur et où il s'est
arrêté. D'où le `char **endptr` de `strtol` — pour que l'appelant sache jusqu'où
on a lu.

**Sépare mesurer de construire.** Compter les mots dans une première passe et
allouer d'un coup est plus simple et plus sûr que grandir au fur et à mesure.
C'est ce qui fait tenir `ft_split` dans la tête.

**L'état devient inévitable à partir d'un certain point.** « Je suis dans un
mot », « je suis entre guillemets », « le précédent était une barre oblique
inverse ». Quand les drapeaux passent trois, ce qu'on a est une **machine à
états** — et l'écrire comme telle est plus court que la chaîne de `if`.

**Les guillemets changent tout.** `echo "a b"` a deux arguments pour un parser
naïf et un seul pour le correct. Découper sur les espaces ne marche que
jusqu'à ce que quelqu'un puisse écrire un espace dans un champ — et c'est là que
le minishell commence à être difficile.

**Échouer tôt vaut mieux qu'échouer tard.** Un parser qui valide tout avant
d'agir peut refuser sans rien défaire. Celui qui convertit au fil de l'eau doit
nettoyer ce qu'il a déjà fait — et c'est là que naissent les fuites.

## exemples

`push_swap` : valider **tous** les arguments avant d'en empiler aucun.

    int	i;
    int	valor;

    i = 1;
    while (i < ac)
    {
    	if (!le_numero(av[i], &valor))
    		return (erro());       /* nada foi construído ainda */
    	i++;
    }
    /* só agora se constrói a pilha */

Découper une ligne en champs, sans allouer :

    const char	*inicio;

    while (*s)
    {
    	while (*s == ',')
    		s++;
    	inicio = s;
    	while (*s && *s != ',')
    		s++;
    	usa(inicio, (size_t)(s - inicio));
    }

Une petite machine à états, ce qu'exigent les guillemets :

    int		dentro;    /* 0 fora, 1 em ', 2 em " */
    char	c;

    dentro = 0;
    while (*s)
    {
    	c = *s;
    	if (!dentro && (c == '\'' || c == '"'))
    		dentro = 1 + (c == '"');
    	else if ((dentro == 1 && c == '\'') || (dentro == 2 && c == '"'))
    		dentro = 0;
    	else
    		acumula(c);
    	s++;
    }

Et la question qui décide la conception : à qui appartient le résultat ?

    char	**ft_split(const char *s, char c);   /* devolve memória nova */
    void	percorre(const char *s, void (*f)(const char *, size_t));
    /* a segunda não aloca nada — e por isso não pode falhar */

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `atoi` pour valider | `atoi("abc")` donne 0, comme `atoi("0")` | un parser qui renvoie un succès |
| accepter `"12abc"` comme 12 | la boucle finit et personne ne vérifie | exiger `'\0'` à la fin |
| ne pas exiger un chiffre | `"-"` et `""` passent | compter les chiffres |
| construire et valider en même temps | doit nettoyer en cas d'erreur | tout valider d'abord |
| découper sur les espaces avec des guillemets | `"a b"` devient deux champs | une machine à états |
| ignorer le débordement | `"99999999999"` donne n'importe quoi | accumuler en `long` et comparer |
| chaque champ dans une allocation neuve sans plan | fuite sur le chemin d'erreur | mesurer, allouer, remplir |

## voir aussi

- **les chaînes en C et le terminateur nul** — la matière première
- **les caractères et la table ASCII** — de `'7'` à 7
- **argc et argv** — l'entrée la plus courante d'un parser
- **les arbres syntaxiques** — où ça mène, dans minishell
- **la mémoire dynamique (malloc, free)** — à qui appartient le résultat
