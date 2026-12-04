# Les variables statiques et l'état entre appels

## ce que c'est

Une variable déclarée `static` à l'intérieur d'une fonction : elle existe une
fois, dure tout le programme, et seule cette fonction la voit. C'est le seul
mécanisme du C pour qu'une fonction se souvienne de quelque chose sans le
recevoir en paramètre ni utiliser une globale.

## comment on l'écrit

    int	contador(void)
    {
    	static int	vezes;      /* criada uma vez, começa a ZERO */

    	vezes++;
    	return (vezes);
    }

    static int	escondida = 42;   /* fora de função: só este ficheiro a vê */

    static void	ajuda(void)       /* função que não sai do ficheiro */
    {
    }

    char	*get_next_line(int fd)
    {
    	static char	*resto;       /* o que sobrou da chamada anterior */

    	/* ... */
    }

## comment ça marche

**Elle dure tout le programme, mais ne se voit que là.** La durée de vie est
globale, la visibilité est locale. C'est cette combinaison qui la rend utile :
personne de l'extérieur n'y touche, et elle ne disparaît pas quand la fonction
se termine.

**Elle commence à zéro, garanti.** Une locale commence avec ce qui traînait sur
la pile ; une `static` sans initialiseur commence à zéro (ou à `NULL`, pour les
pointeurs). C'est dans la norme, et c'est pourquoi `static int n;` sans `= 0`
est correct.

**L'initialiseur doit être une constante.** `static int n = 5;` compile ;
`static int n = f();` non. Elle est initialisée avant le démarrage du programme,
quand il n'y a encore personne pour appeler quoi que ce soit.

**Le mot `static` veut dire deux choses.** À l'intérieur d'une fonction, il
parle de durée de vie. À l'extérieur — devant une variable globale ou une
fonction — il parle de visibilité : ce fichier seulement. Même mot, deux choses
différentes.

**Ce n'est pas une globale déguisée, pour la Norme.** La Norme de 42 interdit
les variables globales et autorise `static`. La différence qu'elle protège est
réelle : une globale peut être modifiée par n'importe quel fichier du projet ;
une `static` seulement par la fonction qui la déclare.

**Elle tue la réentrance.** Une fonction avec état ne peut pas être appelée par
deux threads à la fois, ni réinitialisée, ni utilisée à deux endroits
indépendants. `get_next_line` avec un seul `static` ne peut pas lire deux
fichiers en parallèle — d'où le bonus du projet qui demande un état par
descripteur.

## exemples

Se souvenir entre les appels, le cœur de `get_next_line` :

    char	*proxima_linha(int fd)
    {
    	static char	*resto;
    	char		*linha;

    	resto = enche_ate_newline(fd, resto);
    	linha = corta_ate_newline(resto);
    	resto = avanca(resto);
    	return (linha);
    }

Initialiser une seule fois, quoi qu'il en coûte :

    int	tabela(int i)
    {
    	static int	valores[256];
    	static int	pronta;

    	if (!pronta)
    	{
    		enche(valores);
    		pronta = 1;
    	}
    	return (valores[i]);
    }

Un fichier entier gardé caché, l'usage le plus courant à 42 :

    static int	e_branco(char c)      /* não aparece nos símbolos do .o */
    {
    	return (c == ' ' || c == '\t');
    }

Et ce que `static` ne résout **pas** : deux appels indépendants.

    /* isto lê dois ficheiros e mistura-os, porque o `resto` é um só */
    linha_a = proxima_linha(fd_a);
    linha_b = proxima_linha(fd_b);

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `static char *resto;` et jamais libérer | une fuite à la fin du programme | libérer quand la lecture finit |
| compter sur une locale pour se souvenir | perdue à chaque appel | `static` |
| `static int n = calcula();` | ne compile pas | initialiser au premier appel |
| une `static` partagée par deux fds | mélange les deux fichiers | un état par descripteur |
| une globale sans `static` dans un projet 42 | échoue à la Norme | `static` |
| attendre que la `static` se réinitialise | elle dure tout le programme | une fonction qui la remet à zéro |
| `static` dans une fonction récursive | il n'y en a **qu'une** pour tous les appels | un paramètre, si c'est par appel |

## voir aussi

- **lire depuis un fichier (open, read, close)** — où la `static` prend son sens
- **la portée et la durée de vie des variables** — les autres durées
- **la pile et le tas** — où une `static` ne vit **pas**
- **la Norme de 42** — pourquoi `static` passe et global non
- **les threads** — pourquoi l'état caché devient un problème
