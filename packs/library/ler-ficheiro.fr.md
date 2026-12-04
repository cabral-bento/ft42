# Lire depuis un fichier (open, read, close)

## ce que c'est

La séquence que tout programme suit pour lire sur le disque : demander un
descripteur au noyau, lire par morceaux jusqu'à la fin, et le rendre. Trois
appels système, et aucun ne te donne la ligne toute faite.

## comment on l'écrit

    #include <fcntl.h>     /* open  */
    #include <unistd.h>    /* read, close */

    int		fd;
    char	buf[BUFFER_SIZE];
    ssize_t	lidos;

    fd = open("dados.txt", O_RDONLY);
    if (fd < 0)
    	return (1);
    lidos = read(fd, buf, BUFFER_SIZE);
    while (lidos > 0)
    {
    	trata(buf, (size_t)lidos);
    	lidos = read(fd, buf, BUFFER_SIZE);
    }
    close(fd);
    if (lidos < 0)
    	return (1);           /* erro a meio: não se finge que acabou */

## comment ça marche

**`open` renvoie -1 en cas d'erreur, et `errno` dit laquelle.** Fichier
inexistant, pas la permission, c'est un dossier : tous -1, et la différence est
dans `errno`. Dans les projets de 42, traiter le -1 suffit.

**`read` avance un curseur.** Chaque lecture continue là où la précédente s'est
arrêtée. Il n'y a pas de « lire la ligne 5 » : il y a lire des octets, dans
l'ordre, et compter.

**La taille du morceau est un choix, pas une limite.** Lire un octet à la fois
marche et fait un appel système par octet — des milliers de fois plus lent. 4096
est l'habitude, parce que c'est une page de mémoire et ce que le disque livre
d'un coup.

**Un fichier n'a pas de lignes.** Il a des octets, dont certains sont `'\n'`.
Donner une ligne à qui la demande est ton travail : accumuler ce qu'on a lu,
chercher le `'\n'`, rendre jusque-là, et **garder le reste** pour l'appel
suivant.

**Ce qui reste entre deux appels doit vivre quelque part.** Dans une variable
`static`, dans une structure que l'appelant passe, ou dans un tampon global.
C'est la décision de conception de `get_next_line`, et c'est pourquoi le projet
existe.

**Ouvrir un dossier n'est pas une erreur d'`open`.** C'en est une de `read` :
`open` sur un dossier avec `O_RDONLY` réussit sous Linux, et `read` renvoie -1
avec `EISDIR`. C'est un des cas que la moulinette teste.

**La fin et l'erreur ne sont pas la même chose.** `0` veut dire « fini » ; `-1`
veut dire « je n'ai pas pu ». Un `while (read(...) > 0)` les traite pareil, et un
programme qui annonce « j'ai lu tout le fichier » quand le disque a lâché ment.

## exemples

Compter les lignes d'un fichier, c'est-à-dire `wc -l` à la main :

    int		fd;
    char	buf[4096];
    ssize_t	lidos;
    int		linhas;
    ssize_t	i;

    fd = open(caminho, O_RDONLY);
    if (fd < 0)
    	return (-1);
    linhas = 0;
    lidos = read(fd, buf, 4096);
    while (lidos > 0)
    {
    	i = 0;
    	while (i < lidos)
    	{
    		if (buf[i] == '\n')
    			linhas++;
    		i++;
    	}
    	lidos = read(fd, buf, 4096);
    }
    close(fd);
    if (lidos < 0)
    	return (-1);
    return (linhas);

Le cœur de `get_next_line` : accumuler jusqu'à avoir un `'\n'` :

    static char	*resto;            /* o que sobrou da chamada anterior */

    while (!tem_newline(resto))
    {
    	lidos = read(fd, buf, BUFFER_SIZE);
    	if (lidos <= 0)
    		break ;
    	buf[lidos] = '\0';
    	resto = junta_e_liberta(resto, buf);
    }

Ouvrir pour écrire, ce qui demande d'autres drapeaux :

    fd = open("saida.txt", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    /* O_APPEND em vez de O_TRUNC acrescenta ao fim */

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `if (fd)` | 0 est un descripteur valide | `if (fd < 0)` |
| `while (read(fd, buf, n))` | le -1 ressemble à des données | `while (lidos > 0)` |
| utiliser `buf` comme chaîne | `read` ne termine rien | `buf[lidos] = '\0'` |
| `char lidos` | -1 devient 255 | `ssize_t lidos` |
| oublier `close` | épuise les descripteurs | toujours fermer, même en erreur |
| `open` avec `O_CREAT` sans mode | permissions au hasard | `open(..., O_CREAT, 0644)` |
| garder le reste dans une locale | perdu entre les appels | `static`, ou passé par l'appelant |

## voir aussi

- **les descripteurs de fichier** — ce qu'est le nombre rendu par `open`
- **les variables statiques et l'état entre appels** — où vit le reste
- **la mémoire dynamique (malloc, free)** — la ligne rendue est allouée
- **les fuites de mémoire et comment les trouver** — `get_next_line` est leur maison
- **écrire à l'écran avec write** — la même idée, à l'envers
