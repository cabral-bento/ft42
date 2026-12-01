# Les scripts robustes

## ce que c'est

La différence entre un script qui marche sur ta machine et un script auquel on
peut faire confiance. Ce sont une demi-douzaine d'habitudes : échouer tôt, tout
mettre entre guillemets, nettoyer ce qu'on crée, et ne jamais faire confiance à
un nom de fichier.

## comment on l'écrit

    #!/bin/bash
    set -euo pipefail              as três linhas de defesa
    IFS=$'\n\t'                    sem o espaço como separador

    set -e      para no primeiro comando que falhe
    set -u      erro ao usar uma variável não definida
    set -o pipefail   um pipe falha se QUALQUER parte falhar
    set -x      mostra cada comando antes de o correr (depuração)

    trap 'rm -rf "$tmp"' EXIT      corre à saída, aconteça o que acontecer
    trap 'echo interrompido' INT   Ctrl-C

    tmp=$(mktemp -d)               pasta temporária com nome único
    exec > registo.txt 2>&1        redirecciona o resto do guião
    exec 3> saida.txt              abre o descritor 3
    echo x >&3                     escreve nele
    comando 2>&1                   stderr para onde o stdout vai
    comando >/dev/null 2>&1        cala tudo

    comando &                      em segundo plano
    wait                           espera por todos os filhos
    timeout 5 comando              mata-o depois de 5 segundos
    find ... -print0 | xargs -0 -P4 cmd    quatro em paralelo

## comment ça marche

**Le `set -e` s'arrête à la première erreur.** Sans lui, un script continue
joyeusement après un `cd` qui a échoué — et le `rm -rf *` de la ligne suivante
tourne dans le mauvais dossier. C'est la ligne qui sépare un script d'un
accident.

Il a des limites connues : il ne déclenche pas dans un `if`, ni à gauche d'un
`&&`, ni sur une commande dont la valeur est testée. Et il ne déclenche pas au
milieu d'un tube — c'est à ça que sert le `pipefail`.

**Le `set -u` refuse les variables non définies.** `rm -rf "$PASTA/"` avec la
variable vide vaut `rm -rf /`. Avec `set -u`, le script s'arrête avant. C'est la
protection la moins chère qui existe.

**Le `set -o pipefail` compte les échecs du milieu du tube.** Sans lui,
`commande_qui_echoue | tee f` renvoie le code du `tee`, qui a réussi — et le
script croit que tout va bien.

**Le `IFS` est ce que le shell utilise pour découper les mots.** Par défaut il
inclut l'espace, et c'est pourquoi une ligne avec des espaces se découpe en
mots. Mettre `IFS=$'\n\t'` en haut fait que les boucles parcourent des
**lignes**, pas des mots.

**Le `trap` garantit le nettoyage.** `trap 'rm -rf "$tmp"' EXIT` s'exécute quand
le script se termine — bien, mal, ou interrompu. C'est le `defer` de Go et le
`finally` de Python, et c'est la seule façon de ne pas laisser de fichiers
temporaires derrière.

**Le `mktemp` crée avec un nom unique et des permissions fermées.** Écrire dans
`/tmp/mon-fichier` est un risque : un autre processus a peut-être déjà créé un
lien de ce nom pointant ailleurs. Le `mktemp` n'a pas ce problème.

**Un nom de fichier peut contenir des espaces, des retours à la ligne et un `-`
au début.** C'est pourquoi `find -print0 | xargs -0` existe, et pourquoi
`rm ./"$f"` (avec le `./`) est plus sûr que `rm "$f"` quand le nom peut
commencer par `-`.

**Un script doit être idempotent.** Le lancer deux fois doit donner le même
résultat : `mkdir -p` au lieu de `mkdir`, `rm -f` au lieu de `rm`, vérifier
avant de créer. C'est ce qui permet de relancer après un échec à mi-chemin.

**Un script qui lit d'un autre programme ne doit pas attendre éternellement.**
Le `timeout` est ce qui empêche un script d'intégration continue de rester
pendu toute une nuit.

**Le `set -x` est la façon de déboguer.** Il montre chaque commande avec les
variables déjà développées — exactement ce qu'on veut voir quand « la variable
devait contenir le chemin ».

## exemples

Le haut de n'importe quel script qui part en production :

    #!/bin/bash
    set -euo pipefail
    IFS=$'\n\t'

Un dossier temporaire qui se nettoie tout seul :

    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT

    cp dados.csv "$tmp/"
    processar "$tmp/dados.csv" > resultado.txt
    # a limpeza acontece aqui, aconteça o que acontecer

Parcourir des fichiers sans danger, avec des noms étranges :

    find . -name '*.txt' -print0 | while IFS= read -r -d '' f; do
        echo "a tratar: $f"
    done

Garder tout ce que le script écrit dans un journal, sans toucher au reste :

    exec > >(tee registo.txt) 2>&1

Une valeur obligatoire, avec son propre message :

    : "${DESTINO:?define o DESTINO antes de correr}"

Lancer quatre choses à la fois et attendre toutes :

    for f in *.c; do
        gcc -c "$f" &
    done
    wait

Ne pas attendre éternellement un programme qui peut se bloquer :

    if ! timeout 10 ./programa_lento; then
        echo "demorou demasiado" >&2
        exit 1
    fi

Un script idempotent : le lancer deux fois est sans danger :

    mkdir -p "$destino"
    rm -f "$destino/antigo.txt"
    cp "$origem" "$destino/"

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| un script sans `set -e` | continue après une erreur | `set -euo pipefail` |
| `rm -rf "$PASTA/"` | avec la variable vide, supprime la racine | `set -u`, ou `${PASTA:?}` |
| `cd "$d"` sans vérifier | la suite tourne dans le mauvais dossier | `cd "$d" \|\| exit 1` |
| `tmp=/tmp/mien` | collisions et liens malveillants | `tmp=$(mktemp -d)` |
| des temporaires sans `trap` | des déchets laissés à chaque échec | `trap ... EXIT` |
| `echoue \| tee f` sans `pipefail` | le script croit que ça a marché | `set -o pipefail` |
| `for f in $(ls)` | découpe les noms avec espaces | `for f in *` |
| `commande &` sans `wait` | le script finit avant ses enfants | `wait` |
| `set -e` et `(( i++ ))` avec `i=0` | le script s'arrête, sans erreur visible | `i=$(( i + 1 ))` |

## voir aussi

- **les scripts shell** — le langage, avant la discipline
- **la redirection** — les descripteurs et le `2>&1`
- **trouver, archiver et comparer des fichiers** — le `find -print0` et le `xargs -0`
- **processus et signaux** — ce que le `trap` attrape
- **Python : exceptions** — le `try/finally` qui fait ce que fait le `trap`
