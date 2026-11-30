# Ce qu'est un terminal

## L'idée

Le terminal est une façon de donner des ordres à l'ordinateur en écrivant au lieu
de cliquer.

Tout ce que tu fais à la souris — ouvrir des dossiers, copier des fichiers,
installer des programmes — se fait aussi en écrivant. Et beaucoup de choses qui
ne se font **pas** à la souris ne se font que comme ça.

Quand tu ouvres un terminal, tu vois quelque chose comme :

    cabral@machine:~$

Cela s'appelle le **prompt**. Ça veut dire « j'attends ». Tu écris une commande,
tu appuies sur Entrée, et l'ordinateur fait ce que tu as demandé.

## Pourquoi ça vaut la peine

Trois raisons concrètes, pas philosophiques.

**Ça se répète.** Une commande peut être enregistrée dans un fichier et lancée
mille fois. Une suite de clics, non.

**Ça se combine.** Tu peux brancher des commandes les unes sur les autres et
construire des choses que personne n'a écrites. C'est ce que tu apprendras avec
les pipes.

**C'est ce qu'il y a sur les serveurs.** Une machine qui sert des pages web n'a
pas d'écran. Tout ce qu'on y fait se fait au terminal.

## L'anatomie d'une commande

    ls -l /home
    │  │   │
    │  │   └── argument : sur quoi elle travaille
    │  └────── option : comment elle travaille
    └───────── la commande : quoi faire

Les options commencent par `-` et changent le comportement. Les arguments disent
sur quoi. Beaucoup de commandes marchent sans ni l'un ni l'autre.

## Des choses qui vont te faire gagner du temps

**Tab complète.** Écris `tel` et appuie sur Tab : ça devient `telechargements/`.
Utilise-le toujours. En plus d'être plus rapide, ça évite les fautes de frappe —
et un nom mal écrit dans une commande qui supprime des fichiers, c'est un vrai
problème.

**Les flèches parcourent l'historique.** La flèche du haut ramène la commande
précédente. Ne réécris pas ce que tu as déjà écrit.

**Ctrl+C interrompt.** Si une commande reste bloquée ou imprime sans s'arrêter,
Ctrl+C la tue.

**Ctrl+L efface l'écran.** Comme la commande `clear`, mais plus rapide.

## Ce que ce n'est pas

Le terminal n'est pas plus dangereux que le gestionnaire de fichiers. Il est plus
**direct** : il fait exactement ce que tu dis, sans demander « êtes-vous sûr ? ».
Toute la différence est là, et c'est pour ça que lire une commande avant
d'appuyer sur Entrée en vaut la peine.
