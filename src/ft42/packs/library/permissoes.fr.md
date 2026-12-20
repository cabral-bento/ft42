# Les droits des fichiers

## Lire ce que montre `ls -l`

    -rwxr-xr-x  1 cabral cabral  8976 Nov 30 10:00 programme
    │└┬┘└┬┘└┬┘
    │ │  │  └── les autres : r-x  lire et exécuter
    │ │  └───── le groupe :  r-x  lire et exécuter
    │ └──────── le propriétaire : rwx  lire, écrire et exécuter
    └────────── le type :    -    fichier normal (d serait un dossier)

Trois droits — lire (`r`), écrire (`w`), exécuter (`x`) — pour trois groupes : le
propriétaire, le groupe, et tous les autres.

## chmod — changer les droits

Il y a deux notations et ça vaut la peine de connaître les deux.

**Symbolique**, pour des changements ponctuels :

    chmod +x script.sh      ajoute l'exécution pour tous
    chmod u+x script.sh     seulement pour le propriétaire
    chmod -w fichier        enlève l'écriture
    chmod g+rw fichier      donne lecture et écriture au groupe

**Octale**, pour tout définir d'un coup :

    chmod 755 programme
    chmod 644 donnees.txt

Chaque chiffre est la somme de : 4 pour lire, 2 pour écrire, 1 pour exécuter.

| chiffre | droits |
|---|---|
| 7 | rwx (4+2+1) |
| 6 | rw- (4+2) |
| 5 | r-x (4+1) |
| 4 | r-- |
| 0 | --- |

`755` veut dire propriétaire 7 (rwx), groupe 5 (r-x), autres 5 (r-x).

**Deux combinaisons couvrent presque tout :** `755` pour les programmes et les
dossiers, `644` pour les fichiers de données.

## Ce que le `x` veut dire sur un dossier

Sur un fichier, `x` c'est « peut être exécuté ». Sur un dossier, `x` c'est « peut
être ouvert ».

Un dossier avec `r` mais sans `x` te laisse lister les noms et ne te laisse pas
accéder à ce qui est dedans. Un dossier avec `x` mais sans `r` te laisse entrer si
tu connais le nom, mais pas lister. C'est utilisé pour de vrai sur les serveurs.

## Pourquoi un script a besoin de +x

Un fichier texte n'est pas exécutable par défaut, même s'il a un shebang. Écrire
le script est une étape ; lui donner le droit en est une autre :

    chmod +x lancer.sh
    ./lancer.sh

Sans le `chmod`, tu reçois `Permission denied`.

Une alternative sans droits : `bash lancer.sh` — ici l'exécutable est le `bash`,
et ton script n'est qu'un argument qu'il lit.

## Le `./` est obligatoire

    ./lancer.sh      marche
    lancer.sh        command not found

Le shell ne cherche les programmes que dans les dossiers listés dans la variable
`PATH`, et le dossier courant n'y est **pas** — exprès, par sécurité : sinon, un
fichier appelé `ls` dans n'importe quel dossier se mettrait à tourner à la place
du vrai `ls`.

Le `./` dit explicitement « ce fichier, ici ».
