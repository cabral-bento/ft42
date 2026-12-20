# Les descripteurs de fichier

## ce que c'est

Un entier que le noyau te donne pour désigner quelque chose qu'on lit ou qu'on
écrit : un fichier, le terminal, un tube, une connexion réseau. En Unix c'est
tout la même chose, et c'est pourquoi `write` sert à l'écran comme à un fichier.

## comment on l'écrit

    0    STDIN_FILENO    a entrada  — o que te escrevem
    1    STDOUT_FILENO   a saída    — o resultado
    2    STDERR_FILENO   os erros   — as mensagens

    int	fd = open("dados.txt", O_RDONLY);
    if (fd < 0)
    	return (1);                  /* -1 é o único sinal de erro */

    char	buf[64];
    ssize_t	lidos = read(fd, buf, 64);   /* 0 = fim, -1 = erro */

    write(2, "erro\n", 5);               /* para o stderr */
    close(fd);

## comment ça marche

**C'est un indice, pas un pointeur.** Le noyau tient une table par processus ;
le nombre est une position dedans. D'où le fait qu'un `fd` d'un processus ne
veut rien dire dans un autre, et qu'il survit à un `fork` (la table est copiée).

**Les trois premiers sont déjà ouverts.** Tout programme démarre avec 0, 1 et 2
prêts. Un nouvel `open` reçoit **le plus petit numéro libre** — après avoir
fermé le 3, le prochain `open` redonne 3. C'est ce qui fait marcher les
redirections.

**`read` renvoie trois choses différentes.** Un nombre positif (combien
d'octets il a lus, **possiblement moins** que demandé), `0` (fin de fichier) ou
`-1` (erreur). Traiter les trois, c'est ce qui sépare du code qui marche de du
code qui marche sur ton fichier de test.

**Une lecture partielle n'est pas une erreur.** D'un fichier, `read` donne
d'habitude ce qu'on a demandé ; d'un tube, d'un terminal ou d'une socket, il
donne ce qu'il y avait. Qui suppose que `read(fd, buf, 100)` renvoie 100 a
écrit un bug qui apparaît en production.

**Il n'y a pas de tampon.** `read` et `write` sont des appels système : chacun
est un voyage dans le noyau. Le `printf` de la libc rassemble tout dans un
tampon et écrit d'un coup — d'où le désordre quand on mélange `printf` et
`write(1, ...)`.

**Fermer rend le numéro.** Un processus a une limite (typiquement 1024 ou
plus) ; oublier `close` dans une boucle l'épuise et `open` finit par renvoyer
-1.

**Le terminateur n'existe pas.** `read` ne met pas de `'\0'` à la fin : il
écrit les octets lus, et rien d'autre. Utiliser le tampon comme une chaîne sans
le terminer lit ce qui traînait en mémoire après.

## exemples

Lire un fichier entier, en traitant les trois retours :

    int		fd;
    char	buf[1024];
    ssize_t	lidos;

    fd = open("dados.txt", O_RDONLY);
    if (fd < 0)
    	return (1);
    lidos = read(fd, buf, 1023);
    while (lidos > 0)
    {
    	buf[lidos] = '\0';          /* o read não termina nada */
    	write(1, buf, (size_t)lidos);
    	lidos = read(fd, buf, 1023);
    }
    close(fd);
    if (lidos < 0)
    	return (1);

Écrire sur la sortie d'erreur, ce que mérite un message d'erreur :

    write(2, "push_swap: Error\n", 17);

Lire l'entrée standard, qui n'est que le descripteur 0 :

    lidos = read(0, buf, 64);

Ce que `get_next_line` doit encaisser, et pourquoi :

    /* BUFFER_SIZE = 1       → uma chamada por byte            */
    /* BUFFER_SIZE = 42      → o caso normal                   */
    /* BUFFER_SIZE = 9999999 → o ficheiro inteiro numa chamada */
    /* fd inválido           → read devolve -1, e não se mente */

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `if (fd)` pour tester `open` | 0 est un fd valide | `if (fd < 0)` |
| `if (read(...))` seul | confond erreur et fin | distinguer `0` de `-1` |
| supposer qu'il a tout lu | échoue sur tubes et sockets | boucler jusqu'à `0` |
| utiliser le tampon comme chaîne | lit la mémoire d'après | `buf[lidos] = '\0'` |
| `char lidos = read(...)` | -1 et 255 se confondent | `ssize_t` |
| oublier `close` dans une boucle | épuise les descripteurs | toujours fermer |
| mélanger `printf` et `write` | sortie en désordre | choisir l'un des deux |

## voir aussi

- **lire depuis un fichier (open, read, close)** — la séquence complète
- **écrire à l'écran avec write** — l'autre côté
- **les variables statiques et l'état entre appels** — comment get_next_line se souvient
- **les tubes au niveau système** — des descripteurs qui relient des processus
- **les processus et fork** — ce qui arrive à la table des descripteurs
