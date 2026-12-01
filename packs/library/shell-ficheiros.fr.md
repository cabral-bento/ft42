# Trouver, archiver et comparer des fichiers

## ce que c'est

Les opérations sur les fichiers **en tant qu'objets** — nom, taille, date,
permissions — au lieu du texte qu'ils contiennent. C'est le `find` et sa
famille : celui qui cherche, celui qui exécute, celui qui archive et celui qui
compare.

## comment on l'écrit

    find . -name '*.c'            por nome, com glob (entre aspas!)
    find . -type f                só ficheiros; -type d só pastas
    find . -maxdepth 1            sem descer
    find . -size +1k              maiores que 1 KiB
    find . -newer outro           modificados depois daquele
    find . -name '*.o' -delete    apaga o que encontrou
    find . -name '*.c' -exec wc -l {} \;     corre um comando por ficheiro
    find . -name '*.c' -exec wc -l {} +      corre um comando com todos
    find . -print0 | xargs -0 cmd            à prova de nomes com espaços

    xargs cmd                     constrói linhas de comando a partir do stdin
    xargs -n1 cmd                 um argumento por chamada
    xargs -I{} cmd {} fim         com o argumento no meio

    chmod 644 f    chmod u+x f    permissões: número ou símbolo
    ln -s destino nome            ligação simbólica
    stat -c '%s %n' f             tamanho e nome, no formato que quiseres
    du -sh pasta                  quanto ocupa
    basename /a/b.c   dirname /a/b.c
    tar -cf a.tar pasta           arquivar (sem comprimir)
    tar -tf a.tar                 listar o que está dentro
    tar -xf a.tar                 extrair
    gzip f     gunzip f.gz        comprimir e descomprimir
    diff a b      diff -u a b     o que muda; -u é o formato dos patches
    cmp a b       md5sum f        iguais byte a byte; a impressão digital

## comment ça marche

**Le `find` parcourt l'arbre et évalue des expressions.** `-name`, `-type`,
`-size` sont des tests ; `-print`, `-delete`, `-exec` sont des actions. Sans
aucune action, le `-print` est implicite. Et l'ordre **compte** :
`find . -name '*.c' -type f` teste le nom d'abord, ce qui est plus rapide.

**Le glob du `-name` va entre apostrophes.** Sans elles, c'est le **shell** qui
développe le `*.c` avec les fichiers du dossier courant avant que le `find` ne
le voie — et le `find` reçoit un nom concret au lieu d'un motif. C'est l'erreur
numéro un du `find`.

**Le `-exec {} \;` lance la commande une fois par fichier ; le `-exec {} +` la
lance une fois avec tous.** Le second est bien plus rapide, et c'est ce que fait
le `xargs`.

**Le `xargs` lit des mots et construit des lignes de commande.** Par défaut il
coupe sur les blancs, ce qui casse en deux les noms avec espaces. La forme sûre
est `find -print0 | xargs -0` : un `\0` ne peut pas apparaître dans un nom de
fichier.

**Les permissions sont trois groupes de trois bits** — propriétaire, groupe,
autres ; lire, écrire, exécuter. D'où les nombres : `644` vaut `rw-r--r--` et
`755` vaut `rwxr-xr-x`. Sur un dossier, le bit d'exécution veut dire « peut
entrer ».

**Un lien symbolique est un fichier qui contient un chemin.** Si la cible
disparaît, il pend dans le vide. Un lien **dur** est un autre nom pour le même
contenu : supprimer un des noms ne supprime pas le contenu tant qu'il reste un
autre nom.

**Le `tar` n'archive que ; le `gzip` ne compresse que.** `tar -czf` fait les
deux parce que le `tar` appelle le `gzip`. C'est pourquoi `.tar`, `.gz` et
`.tar.gz` existent tous au lieu d'un seul format.

**Le `diff -u` est la langue des patches et de `git`.** Les lignes avec `-`
sortent, celles avec `+` entrent, et le `@@` dit où. Lire un `diff -u`, c'est
lire n'importe quelle revue de code.

**Le `md5sum` répond « est-ce le même contenu ? » sans comparer les fichiers
côte à côte** — et c'est pourquoi il marche entre machines. Pour une vraie
intégrité on prend `sha256sum` ; le MD5 suffit pour repérer un changement
accidentel.

## exemples

Tous les `.c` du projet, sans entrer dans le `.git` :

    find . -name '*.c' -not -path './.git/*'

Supprimer les objets, et seulement les objets :

    find . -name '*.o' -delete

Compter les lignes de chaque source, en un seul appel :

    find . -name '*.c' -exec wc -l {} +

La même chose, à l'épreuve des noms avec espaces :

    find . -name '*.c' -print0 | xargs -0 wc -l

Une commande par fichier, avec le nom au milieu :

    find . -name '*.txt' -print0 | xargs -0 -I{} cp {} /tmp/copias/

Les cinq dossiers qui prennent le plus de place :

    du -sh */ | sort -h | tail -5

Rendre un script exécutable, et voir le résultat :

    chmod +x script.sh && ls -l script.sh

Archiver un dossier et voir ce qui est dedans :

    tar -cf copia.tar projeto && tar -tf copia.tar

Voir ce qui a changé entre deux versions :

    diff -u antes.c depois.c

Confirmer que deux fichiers ont le même contenu :

    md5sum a b
    cmp -s a b && echo iguais

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `find . -name *.c` | le shell développe d'abord | `find . -name '*.c'` |
| `find . \| xargs rm` avec des espaces | supprime les mauvais fichiers | `find -print0 \| xargs -0` |
| `chmod 777 f` | « règle » le problème et ouvre la porte à tous | `644`, ou `755` si exécutable |
| `tar -xf` sans regarder d'abord | inonde le dossier courant | `tar -tf` avant |
| `rm -rf $PASTA/` avec la variable vide | supprime la racine | `rm -rf "${PASTA:?}/"` |
| `ln` quand on voulait `ln -s` | lien dur, surprises à la suppression | `ln -s` |
| `diff a b` pour lire un patch | vieux format, illisible | `diff -u a b` |
| `find / -name x` sans `2>/dev/null` | la moitié de la sortie, des erreurs de permission | rediriger stderr |

## voir aussi

- **les filtres de texte du shell** — la même idée, pour des lignes au lieu de noms
- **chemins, dossiers et fichiers** — ce que le `find` parcourt
- **les permissions et le chmod** — les trois groupes de trois bits, pour de vrai
- **les scripts shell** — là où un `find` qui vaut la peine va vivre
- **git** — le `diff -u` qu'on lit tous les jours
