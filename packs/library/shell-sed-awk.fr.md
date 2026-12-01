# sed et awk

## ce que c'est

Les deux filtres qui ont de la **logique** dedans. Le `sed` édite un flux de
texte ligne par ligne ; le `awk` découpe chaque ligne en champs et exécute un
programme dessus. Ce sont la réponse quand le `grep` et le `cut` ne suffisent
plus.

## comment on l'écrit

    sed 's/velho/novo/' f        troca a PRIMEIRA de cada linha
    sed 's/velho/novo/g' f       troca todas
    sed 's|/usr|/opt|' f         outro delimitador, para caminhos
    sed 's/\(a\)\(b\)/\2\1/' f   grupos: \1 é o primeiro
    sed -n '3p' f                só a linha 3 (o -n cala o resto)
    sed -n '/erro/p' f           só as linhas que casam
    sed '2,4d' f                 apaga as linhas 2 a 4
    sed '/^$/d' f                apaga as linhas vazias
    sed '$d' f                   apaga a última
    sed 's/^/> /' f              põe algo no início de cada linha
    sed -i 's/a/b/g' f           muda o FICHEIRO, sem saída

    awk '{print $2}' f           o segundo campo
    awk '{print $NF}' f          o último
    awk '{print NR, $0}' f       número da linha e a linha toda
    awk -F: '{print $1}' f       separador `:`
    awk '$3 > 10' f              só as linhas cuja condição é verdadeira
    awk '/erro/ {print $1}' f    padrão e acção
    awk '{s += $2} END {print s}' f          soma uma coluna
    awk 'BEGIN {print "inicio"} {...}' f     antes da primeira linha
    awk '{c[$1]++} END {for (k in c) print k, c[k]}' f    conta por chave
    awk -v n=3 '{print $n}' f    variável de fora

## comment ça marche

**Le `sed` travaille ligne par ligne et ne garde rien.** Il lit une ligne,
applique les commandes, écrit, oublie. C'est ce qui lui permet de traiter un
fichier de n'importe quelle taille — et aussi pourquoi il ne sait ni additionner
ni compter.

**Dans `s/a/b/`, le `a` est une expression régulière et le `b` non.** À droite,
seuls `&` (tout ce qui a matché), `\1`…`\9` (les groupes) et `\n` comptent.

**Le `g` n'est pas « global dans le fichier », c'est « global dans la ligne ».**
Sans lui, `sed` remplace une fois par ligne. C'est l'erreur la plus fréquente du
`sed`.

**Le délimiteur n'est pas forcément `/`.** `sed 's|/usr/bin|/opt/bin|'` évite
l'enfer des barres échappées dans les chemins. N'importe quel caractère marche
après le `s`.

**Le `-n` coupe l'affichage automatique.** `sed -n '/x/p'` n'affiche que ce qui
matche — sans le `-n` il afficherait tout, et les lignes qui matchent deux fois.

**Le `-i` modifie le fichier sur place, et il n'y a pas de retour.** La
discipline est de lancer d'abord sans `-i`, regarder la sortie, et seulement
ensuite l'ajouter. (Sur macOS le `-i` exige un argument : `sed -i '' ...`.)

**Le `awk` est un langage.** Il a des variables, des conditions, des boucles,
des fonctions et des tableaux associatifs. Le programme est
`motif { action }`, et **l'un des deux peut manquer** : sans motif il tourne sur
toutes les lignes, sans action il affiche la ligne.

**Les champs sont `$1`, `$2`, …, et `$0` est la ligne entière.** Le `NF` est le
nombre de champs, et `$NF` est le dernier. Le `NR` est le numéro de ligne.

**Le séparateur par défaut du `awk` est « le blanc », les répétitions comptant
pour une.** C'est là qu'il gagne contre le `cut` : sur une sortie alignée avec
des espaces variables, `awk '{print $3}'` marche et `cut -f3` non.

**Le `BEGIN` tourne avant la première ligne et le `END` après la dernière.**
C'est dans le `END` qu'on affiche sommes, moyennes et comptages — et c'est ce
que le `sed` ne sait pas faire.

**Les tableaux du `awk` sont associatifs.** `c[$1]++` compte par clé sans rien
déclarer, et c'est la façon la plus courte de regrouper dans un shell.

**Lequel choisir :** s'il s'agit de chercher, `grep`. De remplacer du texte,
`sed`. S'il y a des champs, des calculs ou des conditions, `awk`. Et s'il faut
de vraies structures de données, c'est déjà Python — un `awk` de trente lignes
est un programme écrit au mauvais endroit.

## exemples

Remplacer sur toutes les lignes, et seulement sur la troisième :

    sed 's/erro/ERRO/g' registo.txt
    sed '3s/erro/ERRO/' registo.txt

Enlever l'en-tête et les lignes vides :

    sed '1d;/^$/d' dados.csv

Citer un texte, en mettant `> ` au début de chaque ligne :

    sed 's/^/> /' mensagem.txt

Échanger deux champs avec des groupes :

    echo "ana,30" | sed 's/\(.*\),\(.*\)/\2,\1/'
    30,ana

Le deuxième champ d'un CSV, et le dernier de n'importe quelle ligne :

    awk -F, '{print $2}' dados.csv
    awk '{print $NF}' dados.txt

Sommer une colonne, et en tirer la moyenne :

    awk '{s += $2} END {print s}' notas.txt
    awk '{s += $2} END {print s / NR}' notas.txt

Seulement les lignes qui remplissent une condition, avec les champs en place :

    awk -F, '$2 >= 10 {print $1}' notas.csv

Compter par clé — le `sort | uniq -c` du `awk`, en une passe :

    awk '{c[$1]++} END {for (k in c) print c[k], k}' acessos.txt | sort -rn

Un rapport avec en-tête et total :

    awk -F, 'BEGIN {print "nome nota"} {print $1, $2; s += $2}
             END {print "total", s}' notas.csv

Formater avec des largeurs, comme le `printf` du C :

    awk '{printf "%-10s %5.2f\n", $1, $2}' dados.txt

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| `sed 's/a/b/'` pour tout remplacer | remplace une fois par ligne | `sed 's/a/b/g'` |
| `sed 's/\/usr\/bin/x/'` | illisible | `sed 's\|/usr/bin\|x\|'` |
| `sed -n 's/a/b/'` | n'affiche rien | `sed 's/a/b/'`, ou `-n` avec `p` |
| `sed -i` sans regarder d'abord | fichier abîmé, sans retour | lancer sans `-i` avant |
| `awk '{print $1}'` sur un CSV | le champ est toute la ligne | `awk -F,` |
| `awk '{s += $2}'` sans `END` | n'affiche rien | le `print` va dans le `END` |
| `awk "{print \$1}"` avec guillemets doubles | le shell mange le `$1` | des apostrophes |
| un `awk` de trente lignes | personne ne le relit | un programme en Python |

## voir aussi

- **les filtres de texte du shell** — le `grep`, le `cut` et le `sort`, qui viennent avant
- **les expressions régulières** — la langue du côté gauche du `s///`
- **relier des commandes avec des tubes** — là où ces deux-là vivent
- **Python : texte et formatage** — quand le `awk` n'est plus le bon endroit
- **les scripts shell** — où l'on garde un pipeline qui vaut la peine d'être répété
