# Les filtres de texte du shell

## ce que c'est

Des programmes qui lisent des lignes, les transforment et écrivent des lignes.
Chacun fait une chose ; les tubes les combinent. C'est l'idée centrale d'Unix,
et avec une demi-douzaine d'entre eux on répond à presque toutes les questions
sur un fichier texte.

## comment on l'écrit

    grep -c PADRAO f        quantas linhas casam
    grep -o PADRAO f        só a parte que casa, uma por linha
    grep -w palavra f       palavra inteira, não um pedaço
    grep -n PADRAO f        com o número da linha
    grep -E 'a|b' f         expressão regular estendida
    grep -rl PADRAO .       que ficheiros contêm, abaixo daqui
    grep -A2 -B1 PADRAO f   com duas linhas depois e uma antes

    sort -n                 numérico (9 antes de 10)
    sort -r                 ao contrário
    sort -u                 ordena e deixa cair repetidos
    sort -t: -k3 -n         pelo 3.º campo, separado por `:`, numérico

    uniq -c                 conta repetidos SEGUIDOS
    uniq -d                 só os que se repetem
    uniq -u                 só os que aparecem uma vez

    cut -c1-5               por caracteres
    cut -d, -f2,4           por campos, com separador

    tr a-z A-Z              troca caracteres
    tr -d '\r'              apaga
    tr -s ' '               esmaga repetidos num só

    wc -l  -w  -c           linhas, palavras, caracteres
    head -5   tail -5       as primeiras / últimas
    tail -n +3              da terceira linha até ao fim
    tee f                   escreve no ficheiro E continua o pipe
    paste a b               lado a lado, separados por tabulação
    comm -12 a b            o que está nos dois (ficheiros ordenados)
    nl                      numera as linhas
    column -t               alinha em colunas

## comment ça marche

**Tous lisent l'entrée standard quand on ne leur donne pas de fichier.** C'est
ce qui les rend enchaînables : `grep x f` et `cat f | grep x` font la même
chose, et le second peut avoir d'autres étapes au milieu.

**Le `uniq` ne voit que les doublons **consécutifs**.** C'est le piège qui
attrape tout le monde : `uniq` sur un fichier non trié n'enlève rien. D'où
l'idiome `sort | uniq -c`, et d'où `sort -u` comme forme courte de « trie et
jette les doublons ».

**Le `sort` est alphabétique par défaut**, et alphabétiquement `10` vient avant
`9`. C'est à ça que sert le `-n`, et l'oublier est l'erreur la plus fréquente
dans n'importe quel pipeline de comptage.

**Le `sort -k` compte les champs à partir de 1**, et sans `-t` le séparateur est
« blanc », les espaces initiaux comptant dans le champ. Avec des données
séparées par `:` ou `,`, le `-t` n'est pas optionnel.

**Le `cut -f` sans `-d` utilise la tabulation**, pas l'espace. C'est pourquoi
`cut -f2` sur une ligne séparée par des espaces renvoie la ligne entière.

**Le `grep -w` existe parce que `grep ana` attrape aussi `banana`.** Et le
`grep -o` change ce qui sort : au lieu de la ligne, seulement la partie qui a
matché — c'est ce qui transforme le `grep` en extracteur.

**Le `tr` travaille sur des caractères, pas sur des mots.** `tr abc xyz`
échange `a` contre `x`, `b` contre `y`, `c` contre `z`, un par un. Il ne
remplace pas du texte : ça, c'est `sed`.

**Le `tee` sert à voir ce qui passe au milieu d'un pipeline** sans
l'interrompre. C'est l'outil de débogage des pipelines.

**L'ordre dans le pipeline change le coût.** Filtrer d'abord et trier ensuite
est toujours moins cher que l'inverse : `grep ERRO enorme.log | sort` trie peu
de lignes, `sort enorme.log | grep ERRO` les trie toutes.

## exemples

La recette la plus utilisée de toutes — « ce qui revient le plus souvent » :

    sort f | uniq -c | sort -rn | head -3

Les dix mots les plus fréquents d'un texte :

    tr -s ' ' '\n' < texto.txt | sort | uniq -c | sort -rn | head -10

Combien d'utilisateurs ont bash comme shell :

    grep -c '/bin/bash$' /etc/passwd

Juste les noms, depuis le fichier des mots de passe :

    cut -d: -f1 /etc/passwd | sort

Trier par taille, du plus grand au plus petit, avec les champs à leur place :

    ls -l | sort -k5 -rn

Extraire tous les nombres d'un fichier, un par ligne :

    grep -o '[0-9]\+' f

Voir le milieu d'un pipeline sans le casser :

    gerar | tee visto.txt | processar

Ce qui est dans les deux fichiers, et ce qui n'est que dans le premier :

    comm -12 <(sort a) <(sort b)
    comm -23 <(sort a) <(sort b)

Aligner une sortie en colonnes :

    printf 'a 1\nbbbb 22\n' | column -t

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `uniq f` sur un fichier non trié | n'enlève rien | `sort f \| uniq` |
| `sort` pour des nombres | `10` avant `9` | `sort -n` |
| `cut -f2` avec des espaces | renvoie toute la ligne | `cut -d' ' -f2`, ou `awk` |
| `grep ana` | attrape `banana` | `grep -w ana` |
| `sort f \| grep x` sur un fichier énorme | trie tout pour rien | `grep x f \| sort` |
| `tr 'ola' 'adeus'` | échange lettre par lettre | `sed 's/ola/adeus/'` |
| `cat f \| grep x` | un processus de trop | `grep x f` |
| `wc -c` en attendant des caractères | compte des **octets** | `wc -m` |

## voir aussi

- **relier des commandes avec des tubes** — ce qui réunit tout ça
- **la redirection** — le `>`, le `<` et le `2>`
- **sed et awk** — quand le filtre a besoin de logique
- **trouver des fichiers (find)** — la même idée, pour des noms au lieu de lignes
- **les expressions régulières** — la langue que parle `grep -E`
