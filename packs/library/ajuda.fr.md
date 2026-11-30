# Demander de l'aide au système

## Personne n'apprend ça par cœur

Aucun programmeur n'apprend par cœur les options de toutes les commandes. Ce
qu'on apprend, c'est **où chercher**, et le système porte sa documentation avec
lui — sans internet.

## man — le manuel complet

    man ls

Ouvre la page de manuel. On navigue avec les flèches, on cherche avec `/mot`, et
on sort avec **`q`**.

La structure d'une page de `man` est toujours la même :

| section | ce qu'elle dit |
|---|---|
| NAME | le nom et une ligne |
| SYNOPSIS | la façon de l'appeler |
| DESCRIPTION | ce qu'elle fait, et les options une à une |
| EXAMPLES | des exemples, quand il y en a |
| SEE ALSO | les commandes apparentées |

Le **SYNOPSIS** est la partie qu'il vaut la peine d'apprendre à lire :

    ls [OPTION]... [FILE]...

Les crochets marquent ce qui est optionnel. Les `...` veulent dire « un ou
plusieurs ».

## --help — le résumé

    ls --help

Imprime un résumé et rend le prompt. Plus court que le `man`, et ça marche sur
des commandes qui n'ont pas de page de manuel.

Quand le résumé est long, combine avec `less` :

    ls --help | less

## Chercher quand tu ne connais pas le nom de la commande

    man -k copier
    apropos fichiers

Ils cherchent dans les descriptions de toutes les pages. Utile quand tu sais ce
que tu veux faire mais pas comment ça s'appelle.

## Les sections du manuel

Certains noms existent à plus d'un endroit. `man printf` te donne la **commande**
`printf` ; la **fonction** C porte le même nom et se trouve en section 3 :

    man 3 printf

Les sections qui t'intéressent :

| section | ce qu'elle contient |
|---|---|
| 1 | les commandes du terminal |
| 2 | les appels système (`open`, `read`, `write`) |
| 3 | les fonctions de bibliothèque (`malloc`, `printf`, `strlen`) |

Ce sera essentiel dans le libft : `man 3 strlen` te donne exactement le
comportement que tu dois reproduire, y compris ce qui se passe dans les cas
bizarres.

## Lire le `man`, c'est ça la compétence

La différence entre apprendre des commandes par cœur et comprendre le système est
là. Un `man` bien lu répond à des questions auxquelles une recherche sur internet
répond mal — parce que le manuel décrit **la version que tu as installée**, et
pas n'importe laquelle.
