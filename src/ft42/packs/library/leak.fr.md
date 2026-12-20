# Les fuites de mémoire et comment les trouver

## ce que c'est

Une fuite, c'est de la mémoire demandée au système et jamais rendue. Le
programme continue de marcher — jusqu'à ce que non. À 42, une fuite fait échouer
un projet qui passe tous les tests de sortie.

## comment on l'écrit

    valgrind --leak-check=full ./programa          o relatório completo
    valgrind --leak-check=full --show-leak-kinds=all ./programa
    cc -g3 -fsanitize=address ficheiros.c          o ASan, mais rápido
    ASAN_OPTIONS=detect_leaks=1 ./a.out            ligar a detecção

    ==1234== HEAP SUMMARY:
    ==1234==     in use at exit: 42 bytes in 1 blocks
    ==1234==   total heap usage: 3 allocs, 2 frees, 1,066 bytes allocated
    ==1234==
    ==1234== 42 bytes in 1 blocks are definitely lost
    ==1234==    at 0x...: malloc (vg_replace_malloc.c:381)
    ==1234==    by 0x...: ft_strdup (ft_strdup.c:12)
    ==1234==    by 0x...: main (main.c:7)

## comment ça marche

**Chaque `malloc` a besoin d'un `free`.** Pas « à peu près » : un pour un. Le
`total heap usage` de valgrind affiche les deux nombres, et ils doivent être
égaux.

**Une fuite, c'est perdre l'adresse, pas oublier le `free`.** Après
`p = malloc(10); p = malloc(20);` le premier bloc est inatteignable : aucun
pointeur ne le tient, et aucun `free` ultérieur ne peut le rendre.

**Le système récupère tout à la fin.** Quand le processus meurt, le noyau
reprend toute sa mémoire. Une fuite dans un programme qui tourne une seconde est
invisible ; la même fuite dans un serveur qui tourne des mois mange la machine.

**« Definitely lost » et « still reachable » ne sont pas la même chose.** Le
premier est une vraie fuite. Le second est de la mémoire encore atteignable à la
fin du programme — à 42 ça compte comme une fuite, parce que le sujet exige que
tout soit libéré.

**ASan est rapide, valgrind est minutieux.** ASan instrumente à la compilation
(deux à trois fois plus lent) et attrape aussi les écritures hors du bloc.
Valgrind fait tourner le binaire sur une machine virtuelle (vingt à cinquante
fois plus lent) et voit davantage.

**Libérer deux fois est pire que ne pas libérer.** Un `free` répété corrompt les
structures internes de l'allocateur, et le crash arrive bien plus tard, dans un
`malloc` sans rapport.

## exemples

La fuite classique : la valeur de retour qu'on perd.

    char	*s;

    s = ft_strdup("ola");
    s = ft_strdup("mundo");    /* o primeiro bloco perdeu-se */
    free(s);                   /* liberta um, falta outro */

La fuite sur le chemin d'erreur, la plus fréquente :

    char	**tab;

    tab = malloc(sizeof(char *) * 3);
    if (!tab)
    	return (NULL);
    tab[0] = ft_strdup("a");
    tab[1] = ft_strdup("b");
    if (!tab[1])
    	return (NULL);         /* perde o tab e o tab[0] */

Et la correction : libérer ce qu'on tient déjà avant d'abandonner.

    if (!tab[1])
    {
    	free(tab[0]);
    	free(tab);
    	return (NULL);
    }

Libérer un `char **` est une boucle, et seulement ensuite le tableau :

    void	liberta_tab(char **tab)
    {
    	int	i;

    	if (!tab)
    		return ;
    	i = 0;
    	while (tab[i])
    	{
    		free(tab[i]);
    		i++;
    	}
    	free(tab);
    }

Le réflexe qui évite l'usage après libération :

    free(no);
    no = NULL;        /* agora um `if (no)` detecta-o */

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `free(tab)` sur un `char **` | libère le tableau, perd les chaînes | une boucle qui libère chacune |
| `return (NULL)` après avoir alloué | fuite sur le chemin d'erreur | libérer avant d'abandonner |
| `free(p)` puis utiliser `p` | *use after free* : déchets ou crash | `p = NULL` après le `free` |
| `free(p)` deux fois | corrompt l'allocateur | libérer une fois, mettre à `NULL` |
| `free(p + 1)` | ce n'est pas l'adresse rendue par `malloc` | libérer le pointeur d'origine |
| `malloc` sans vérifier le retour | segfault quand la mémoire manque | `if (!p) return (NULL);` |
| libérer de la mémoire de la pile | crash immédiat | on ne libère que ce qui vient de `malloc` |

## voir aussi

- **la mémoire dynamique (malloc, free)** — qui demande et qui rend
- **la pile et le tas** — pourquoi une seule des deux se libère
- **déboguer avec gdb et les sanitizers** — les outils, en détail
- **les listes liées** — la structure où les fuites se cachent le mieux
- **les pointeurs** — ce qu'on perd quand on perd une adresse
