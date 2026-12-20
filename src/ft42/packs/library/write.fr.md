# Écrire à l'écran avec write

## L'appel

    #include <unistd.h>

    write(1, "salut\n", 6);

Trois arguments : **vers où**, **quoi**, **combien d'octets**.

    ssize_t write(int fd, const void *buf, size_t count);

## Le premier argument est un descripteur

| numéro | est |
|---|---|
| 0 | stdin |
| 1 | stdout — l'écran |
| 2 | stderr — les erreurs |

`write(1, ...)` écrit à l'écran. `write(2, ...)` écrit dans les erreurs, ce qui
est juste pour les messages d'erreur : comme ça, celui qui redirige la sortie
continue de les voir.

## Le troisième argument compte des octets

    write(1, "salut\n", 6);

Six, pas cinq : `s`, `a`, `l`, `u`, `t` et le retour à la ligne. Le `\n` est
**un** caractère.

Compter à la main est une source d'erreurs. Pour une chaîne, utilise la longueur :

    write(1, s, strlen(s));

Et pour un caractère :

    write(1, &c, 1);

Le `&` est obligatoire : le `write` veut une adresse, et `c` est une valeur. Sans
le `&`, le compilateur se plaint — et il a raison.

## Ce que le write renvoie

Il renvoie combien d'octets il a écrits, ou `-1` en cas d'erreur.

Ça compte dans le `ft_printf`, qui doit renvoyer le nombre de caractères
imprimés. On additionne les retours de chaque `write`, et `-1` se propage comme un
échec :

    n = write(1, s, len);
    if (n == -1)
        return (-1);

## write n'a pas de tampon. printf en a un.

C'est la différence qui embrouille le plus, et elle donne des bugs difficiles à
voir.

Le `printf` accumule ce que tu écris dans un tampon et ne le livre au système que
quand le tampon se remplit, quand un `\n` apparaît, ou quand le programme se
termine. Le `write` le livre immédiatement.

Mélanger les deux dans le même programme produit une sortie **dans le mauvais
ordre** :

    printf("A");
    write(1, "B", 1);
    printf("C");

Ça imprime `BAC` : le `B` sort tout de suite, et le `A` et le `C` restent dans le
tampon jusqu'à la fin.

C'est pour ça qu'on ne peut pas comparer un `ft_printf` avec le vrai `printf` dans
le même processus. Pour comparer, chacun tourne dans son processus, ou on appelle
`fflush(stdout)` avant chaque `write`.

## Pourquoi la 42 utilise write

Dans les premiers projets, le `printf` n'est pas autorisé. La raison est
pédagogique : le `printf` fait du formatage, de la conversion de nombres et de la
gestion de tampon — et c'est exactement ce qu'on va te demander d'écrire
toi-même, dans le `ft_printf`.

Avec le `write`, tu commences par l'opération la plus simple qui existe : livrer
des octets au système.
