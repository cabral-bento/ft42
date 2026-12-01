# Python : exceptions

## ce que c'est

Une exception est une erreur qui **interrompt** le flux et remonte jusqu'à ce
que quelqu'un l'attrape. Elle remplace le code de retour du C : au lieu de
renvoyer `-1` en espérant que quelqu'un vérifie, le programme s'arrête là où le
problème a eu lieu.

## comment on l'écrit

    try:
        n = int(texto)
    except ValueError:
        print("não é um número")

    try:
        ...
    except (ValueError, TypeError) as erro:    duas de uma vez, com o objecto
        print(erro)
    else:
        ...                                    corre se NÃO houve excepção
    finally:
        ...                                    corre sempre

    raise ValueError("a nota tem de estar entre 0 e 20")

    class NotaInvalida(Exception):             uma excepção própria
        pass

    assert n > 0, "n tem de ser positivo"      verificação interna

## comment ça marche

**Une exception remonte jusqu'à être attrapée.** Si personne ne l'attrape, le
programme se termine avec un code non nul et écrit la *trace* sur stderr — la
chaîne des appels, du dehors vers le dedans, avec la ligne exacte. C'est un
rapport de bug gratuit, et c'est plus d'information qu'un segfault.

**On attrape ce qu'on sait traiter.** `except ValueError:` traite la conversion
ratée. `except Exception:` attrape tout et c'est presque toujours une erreur :
ça cache le bug qu'on voulait voir, et ça transforme un `TypeError` en message
sur des nombres invalides. Un `except:` nu est encore pire — il attrape même le
`Ctrl-C`.

**Le `as erro` donne accès à l'objet.** `print(erro)` montre le message écrit
par celui qui l'a levée. `type(erro).__name__` donne le nom de la classe.

**Le `else` du `try` s'exécute quand il n'y a pas eu d'exception.** Il sert à ce
qui **dépend** du succès mais ne doit pas être dans le `try`, pour ne pas
attraper des exceptions qui appartiennent à un autre risque.

**Le `finally` s'exécute toujours** — avec exception, sans exception, et même
avec un `return` au milieu. C'est là qu'on libère ce qu'on a pris. Le `with`
existe précisément pour ne pas avoir à écrire le `finally` à la main.

**Lever compte autant qu'attraper.** Une fonction qui reçoit des données
invalides doit `raise`, pas renvoyer `None` ni afficher un avertissement :
l'appelant décide quoi faire. Renvoyer `None` en cas d'erreur est ce qui fait
apparaître un bug trois fonctions plus loin.

**Python préfère demander pardon que demander la permission.** « Essaie, et
traite l'erreur » (EAFP) plutôt que « vérifie avant d'essayer » (LBYL). Les deux
marchent, et la première n'a pas la fenêtre entre la vérification et l'usage :
entre le `if p.exists()` et le `open(p)`, le fichier peut disparaître.

**L'`assert` est pour le programmeur, pas pour l'utilisateur.** Il vérifie ce
qui **doit** être vrai par construction. Il disparaît avec `python -O`, donc on
ne l'utilise jamais pour valider une entrée : une validation qui disparaît n'est
pas une validation.

## exemples

Convertir ce qui vient du dehors, le cas le plus fréquent de tous :

    try:
        n = int(input())
    except ValueError:
        print("não é um inteiro")
        n = 0

La même chose avec `else`, pour séparer le risque du reste :

    try:
        n = int(input())
    except ValueError:
        print("não é um inteiro")
    else:
        print(n * 2)        # só corre se a conversão passou

Lever avec un message utile :

    def nota(valor):
        if not 0 <= valor <= 20:
            raise ValueError(f"nota fora do intervalo: {valor}")
        return valor

Sa propre exception, pour que l'appelant distingue ton erreur des autres :

    class NotaInvalida(Exception):
        pass

    try:
        nota(50)
    except NotaInvalida as erro:
        print("erro de nota:", erro)

Demander pardon plutôt que la permission :

    try:
        with open("config.txt") as f:
            texto = f.read()
    except FileNotFoundError:
        texto = ""          # não há configuração: usa a de omissão

Échouer avec un code de sortie, comme un programme Unix :

    import sys

    if len(sys.argv) != 2:
        print("uso: programa <ficheiro>", file=sys.stderr)
        sys.exit(1)

Les exceptions que tu rencontreras le plus :

| exception | quand |
|---|---|
| `ValueError` | bon type, mauvaise valeur : `int("ola")` |
| `TypeError` | mauvais type : `"2" + 2` |
| `KeyError` | une clé absente du dictionnaire |
| `IndexError` | un indice au-delà de la liste |
| `FileNotFoundError` | `open` d'un fichier absent |
| `ZeroDivisionError` | division par zéro |
| `AttributeError` | une méthode ou un attribut inexistant (souvent sur un `None`) |
| `StopIteration` | le `next()` d'un itérateur épuisé |

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| un `except:` nu | attrape tout, même le `Ctrl-C` | `except ValueError:` |
| `except Exception: pass` | le bug disparaît en silence | le traiter, ou le laisser monter |
| un `try` avec vingt lignes dedans | on ne sait pas laquelle a échoué | seulement la ligne à risque |
| renvoyer `None` en cas d'erreur | l'erreur apparaît trois fonctions plus loin | `raise` |
| `assert` pour valider une entrée | disparaît avec `python -O` | `if ...: raise` |
| `raise ValueError` sans message | la trace ne dit pas ce qui a mal tourné | `raise ValueError(f"...")` |
| attraper et réafficher la trace | deux messages pour une erreur | l'un des deux |

## voir aussi

- **Python : fichiers et chemins** — le fichier absent, et le `with`
- **Python : types, nombres et vérité** — les conversions qui lèvent `ValueError`
- **Python : fonctions** — qui renvoie `None` et qui lève
- **Python : tests automatiques** — comment on vérifie qu'une fonction **lève**
- **les codes de sortie** — le `$?` du shell, que le `sys.exit` choisit
