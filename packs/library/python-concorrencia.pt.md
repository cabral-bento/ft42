# Python: concorrência e assincronia

## o que é

Fazer mais do que uma coisa ao mesmo tempo — ou **parecer** fazê-lo. Em Python
há três formas, e escolher a errada é a diferença entre um programa duas vezes
mais rápido e um programa igual com mais bugs.

## como se escreve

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

## como funciona

**Há um bloqueio global do interpretador (GIL).** Só um fio executa *bytecode*
Python de cada vez. Daí a regra que decide tudo:

- **espera** (rede, disco, outro programa) → `threading` ou `asyncio`: enquanto
  um espera, outro trabalha;
- **cálculo** (comprimir, somar milhões, processar imagens) → `multiprocessing`:
  processos a sério, um por CPU.

Usar fios para cálculo é a desilusão clássica: o programa fica igual ou mais
lento, porque os fios disputam o mesmo bloqueio.

**Com fios, qualquer estado partilhado precisa de protecção.** `contador += 1`
parece uma operação e são três — ler, somar, escrever — e dois fios podem ler o
mesmo valor antes de qualquer um escrever. O resultado é uma contagem que falha
**às vezes**, com números diferentes a cada execução. Um `Lock` resolve; não
partilhar resolve melhor.

**O `asyncio` é concorrência sem fios.** Há um laço de eventos e um só fio: cada
`await` é um ponto onde a corotina **devolve o controlo** voluntariamente. Não
há condições de corrida entre dois `await`, porque nada corre ao mesmo tempo —
e é por isso que é mais fácil de raciocinar.

**Uma corotina não corre quando se chama.** `buscar(1)` devolve um objecto;
só o `await` ou o `asyncio.run` a executam. Chamar e esquecer o `await` é o erro
número um, e o Python avisa: `coroutine was never awaited`.

**Uma chamada bloqueante dentro de uma corotina para o laço todo.** Um
`time.sleep(1)` num `async def` bloqueia **tudo** durante um segundo. O
equivalente é `await asyncio.sleep(1)`.

**O `gather` devolve os resultados na ordem em que foram pedidos**, não na ordem
em que acabaram. É o que torna a saída previsível — e é o que permite testar
código assíncrono.

**Nada disto torna um programa errado mais rápido.** A primeira pergunta é
sempre se o programa está à espera de algo ou a calcular algo. A resposta decide
a ferramenta; e muitas vezes a resposta é «nenhuma das três».

## exemplos

Dois fios e um contador protegido:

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

Sem o `lock`, aquele `print` dá 2000 quase sempre e 1997 de vez em quando. É o
pior tipo de bug: o que passa nos testes.

Duas corotinas, com a ordem garantida:

    import asyncio

    async def dobro(n):
        await asyncio.sleep(0)
        return n * 2

    async def main():
        print(await asyncio.gather(dobro(1), dobro(2)))

    asyncio.run(main())    # [2, 4]

Cálculo a sério, em processos:

    from multiprocessing import Pool

    def quadrado(n):
        return n * n

    if __name__ == "__main__":
        with Pool(4) as p:
            print(p.map(quadrado, range(10)))

O `if __name__` não é opcional aqui: no Windows e no macOS, cada processo filho
**importa** o módulo, e sem o guarda o programa cria processos para sempre.

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| fios para cálculo | igual ou mais lento (GIL) | `multiprocessing` |
| `contador += 1` em dois fios | contagem errada, às vezes | `with lock:` |
| `buscar(1)` sem `await` | nada corre; aviso de corotina | `await buscar(1)` |
| `time.sleep` num `async def` | bloqueia o laço todo | `await asyncio.sleep` |
| `asyncio.run` dentro de outra corotina | `RuntimeError` | `await`, directamente |
| fios sem `join` | o programa acaba antes deles | `f.join()` |
| `Pool` sem `if __name__` | processos sem fim, fora do Linux | o guarda |

## ver também

- **Python: funções** — a corotina é uma função com `async`
- **Python: classes e objectos** — onde o estado partilhado costuma viver
- **Python: módulos e biblioteca padrão** — o `threading`, o `asyncio`, o `multiprocessing`
- **processos e sinais** — o que o `multiprocessing` faz por baixo
- **servir muitos clientes ao mesmo tempo** — o problema que o `webserv` resolve
