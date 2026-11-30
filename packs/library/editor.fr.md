# Écrire dans un éditeur de texte

## En choisir un, et savoir sortir des autres

Tu vas devoir éditer des fichiers dans le terminal. Il y a plusieurs éditeurs et
peu importe lequel tu choisis — ce qui importe, c'est de savoir **sortir** de
celui dans lequel tu es tombé par accident.

## nano — le simple

    nano fichier.txt

Tu écris comme dans un éditeur normal. Les touches apparaissent en bas de
l'écran, où `^` veut dire Ctrl :

| touche | fait |
|---|---|
| Ctrl+O | enregistrer |
| Ctrl+X | sortir |
| Ctrl+W | chercher |
| Ctrl+K | couper la ligne |

C'est l'éditeur à recommander si tu n'en as jamais utilisé. Pas de modes, pas de
surprises.

## vim — celui que tu vas croiser

    vim fichier.txt

vim a des **modes**, et c'est ça qui embrouille tout le monde la première fois.
Quand il s'ouvre, tu es en mode commande : les lettres que tu tapes sont des
ordres, pas du texte.

Le minimum pour survivre :

| touche | fait |
|---|---|
| `i` | entrer en mode insertion (là tu écris du texte) |
| Échap | revenir au mode commande |
| `:w` | enregistrer |
| `:q` | sortir |
| `:wq` | enregistrer et sortir |
| `:q!` | sortir **sans** enregistrer |

**Si tu es coincé dans vim :** appuie sur Échap, puis tape `:q!` et Entrée. Il
sort sans rien enregistrer.

Ce n'est pas une blague récurrente par hasard — vim est l'éditeur par défaut sur
beaucoup de systèmes, et `git commit` sans message l'ouvre.

## Pourquoi Échap est la touche la plus importante

En mode insertion, Échap revient aux commandes. En mode commande, Échap ne fait
aucun mal. Donc : **quand tu ne sais pas où tu es, appuie sur Échap**.

## Tu n'as pas besoin de maîtriser un éditeur de terminal

Pour écrire du code, utilise l'éditeur graphique que tu préfères — VS Code, ce
que tu veux. Ce dont tu as besoin de nano ou de vim, c'est pour les retouches
rapides : corriger une ligne dans un Makefile, écrire un message de commit,
changer un réglage sur une machine distante qui n'a pas d'environnement
graphique.

Apprends nano pour de bon et le minimum de vim. Ça suffit.
