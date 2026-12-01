# Python : concurrence et asynchrone

## ce que c'est

Faire plus d'une chose à la fois — ou **avoir l'air** de le faire. Python a
trois façons, et choisir la mauvaise fait la différence entre un programme deux
fois plus rapide et le même programme avec plus de bugs.

## comment on l'écrit

    import threading
    fio = threading.Thread(target=funcao, args=(1,))
    fio.start()
    fio.join()                     espera que acabe

    lock = threading.Lock()
    with lock:                     só um fio aqui dentro de cada vez
        contador += 1

    import asyncio
    async def buscar(n):           uma corotina
        await asyncio.sleep(0)     devolve o controlo ao laço
        return n * 2

    async def main():
        valores = await asyncio.gather(buscar(1), buscar(2))
        print(valores)             [2, 4] -- na ordem em que foram pedidos

    asyncio.run(main())

    from multiprocessing import Pool
    with Pool(4) as p:             quatro processos, quatro CPUs
        print(p.map(funcao, dados))

## comment ça marche

**Il y a un verrou global de l'interpréteur (GIL).** Un seul fil exécute du
*bytecode* Python à la fois. D'où la règle qui décide tout :

- **attendre** (réseau, disque, autre programme) → `threading` ou `asyncio` :
  pendant qu'un attend, un autre travaille ;
- **calculer** (compresser, sommer des millions, traiter des images) →
  `multiprocessing` : de vrais processus, un par CPU.

Utiliser des fils pour calculer est la déception classique : le programme reste
pareil ou devient plus lent, parce que les fils se disputent le même verrou.

**Avec des fils, tout état partagé a besoin d'une protection.**
`contador += 1` ressemble à une opération et en fait trois — lire, additionner,
écrire — et deux fils peuvent lire la même valeur avant que l'un des deux
écrive. Le résultat est un compte faux **parfois**, avec des nombres différents
à chaque exécution. Un `Lock` règle ça ; ne pas partager le règle mieux.

**L'`asyncio` est de la concurrence sans fils.** Il y a une boucle d'événements
et un seul fil : chaque `await` est un point où la coroutine **rend le
contrôle** volontairement. Il n'y a pas de course entre deux `await`, parce que
rien ne tourne en même temps — et c'est pourquoi c'est plus facile à raisonner.

**Une coroutine ne s'exécute pas quand on l'appelle.** `buscar(1)` renvoie un
objet ; seuls `await` ou `asyncio.run` l'exécutent. Appeler et oublier le
`await` est l'erreur numéro un, et Python prévient :
`coroutine was never awaited`.

**Un appel bloquant dans une coroutine arrête toute la boucle.** Un
`time.sleep(1)` dans un `async def` bloque **tout** pendant une seconde.
L'équivalent est `await asyncio.sleep(1)`.

**Le `gather` renvoie les résultats dans l'ordre où ils ont été demandés**, pas
dans celui où ils ont fini. C'est ce qui rend la sortie prévisible — et ce qui
rend le code asynchrone testable.

**Rien de tout ça ne rend un programme faux plus rapide.** La première question
est toujours de savoir si le programme attend quelque chose ou calcule quelque
chose. La réponse choisit l'outil ; et souvent la réponse est « aucun des
trois ».

## exemples

Deux fils et un compteur protégé :

    import threading

    contador = 0
    lock = threading.Lock()

    def trabalhar():
        global contador
        for _ in range(1000):
            with lock:
                contador += 1

    fios = [threading.Thread(target=trabalhar) for _ in range(2)]
    for f in fios:
        f.start()
    for f in fios:
        f.join()
    print(contador)        # 2000, sempre

Sans le `lock`, ce `print` donne 2000 presque toujours et 1997 de temps en
temps. C'est le pire type de bug : celui qui passe les tests.

Deux coroutines, avec l'ordre garanti :

    import asyncio

    async def dobro(n):
        await asyncio.sleep(0)
        return n * 2

    async def main():
        print(await asyncio.gather(dobro(1), dobro(2)))

    asyncio.run(main())    # [2, 4]

Du vrai calcul, en processus :

    from multiprocessing import Pool

    def quadrado(n):
        return n * n

    if __name__ == "__main__":
        with Pool(4) as p:
            print(p.map(quadrado, range(10)))

Le `if __name__` n'est pas optionnel ici : sous Windows et macOS chaque
processus fils **importe** le module, et sans la garde le programme crée des
processus à l'infini.

## erreurs fréquentes

| ce qu'on écrit | ce qui arrive | ce qu'on voulait |
|---|---|---|
| des fils pour calculer | pareil ou plus lent (GIL) | `multiprocessing` |
| `contador += 1` dans deux fils | compte faux, parfois | `with lock:` |
| `buscar(1)` sans `await` | rien ne tourne ; avertissement de coroutine | `await buscar(1)` |
| `time.sleep` dans un `async def` | bloque toute la boucle | `await asyncio.sleep` |
| `asyncio.run` dans une autre coroutine | `RuntimeError` | `await`, directement |
| des fils sans `join` | le programme finit avant eux | `f.join()` |
| `Pool` sans `if __name__` | des processus sans fin, hors Linux | la garde |

## voir aussi

- **Python : fonctions** — une coroutine est une fonction avec `async`
- **Python : classes et objets** — là où vit d'habitude l'état partagé
- **Python : modules et bibliothèque standard** — `threading`, `asyncio`, `multiprocessing`
- **processus et signaux** — ce que fait `multiprocessing` en dessous
- **servir beaucoup de clients à la fois** — le problème que `webserv` résout
