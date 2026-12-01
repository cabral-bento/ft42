# Python: concurrency and async

## what it is

Doing more than one thing at a time — or **appearing** to. Python has three
ways, and picking the wrong one is the difference between a program twice as
fast and the same program with more bugs.

## how you write it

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

## how it works

**There is a global interpreter lock (GIL).** Only one thread runs Python
bytecode at a time. Hence the rule that decides everything:

- **waiting** (network, disk, another program) → `threading` or `asyncio`: while
  one waits, another works;
- **computing** (compressing, summing millions, processing images) →
  `multiprocessing`: real processes, one per CPU.

Using threads for computation is the classic disappointment: the program ends up
the same or slower, because the threads fight over the same lock.

**With threads, any shared state needs protection.** `contador += 1` looks like
one operation and is three — read, add, write — and two threads can read the
same value before either writes. The result is a count that is wrong
**sometimes**, with different numbers on each run. A `Lock` fixes it; not
sharing fixes it better.

**`asyncio` is concurrency without threads.** There is an event loop and a
single thread: every `await` is a point where the coroutine **gives up control**
voluntarily. There are no races between two `await`s, because nothing runs at
the same time — and that is why it is easier to reason about.

**A coroutine does not run when you call it.** `buscar(1)` returns an object;
only `await` or `asyncio.run` executes it. Calling and forgetting the `await` is
mistake number one, and Python warns: `coroutine was never awaited`.

**A blocking call inside a coroutine stops the whole loop.** A `time.sleep(1)`
in an `async def` blocks **everything** for a second. The equivalent is
`await asyncio.sleep(1)`.

**`gather` returns results in the order they were requested**, not the order
they finished. That is what makes the output predictable — and what makes async
code testable.

**None of this makes a wrong program faster.** The first question is always
whether the program is waiting for something or computing something. The answer
picks the tool; and often the answer is "none of the three".

## examples

Two threads and a protected counter:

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

Without the `lock`, that `print` gives 2000 almost always and 1997 now and then.
It is the worst kind of bug: the one that passes the tests.

Two coroutines, with guaranteed order:

    import asyncio

    async def dobro(n):
        await asyncio.sleep(0)
        return n * 2

    async def main():
        print(await asyncio.gather(dobro(1), dobro(2)))

    asyncio.run(main())    # [2, 4]

Real computation, in processes:

    from multiprocessing import Pool

    def quadrado(n):
        return n * n

    if __name__ == "__main__":
        with Pool(4) as p:
            print(p.map(quadrado, range(10)))

The `if __name__` is not optional here: on Windows and macOS every child process
**imports** the module, and without the guard the program spawns processes
forever.

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| threads for computation | same or slower (GIL) | `multiprocessing` |
| `contador += 1` in two threads | wrong count, sometimes | `with lock:` |
| `buscar(1)` with no `await` | nothing runs; coroutine warning | `await buscar(1)` |
| `time.sleep` in an `async def` | blocks the whole loop | `await asyncio.sleep` |
| `asyncio.run` inside another coroutine | `RuntimeError` | `await`, directly |
| threads with no `join` | the program ends before them | `f.join()` |
| `Pool` with no `if __name__` | endless processes, outside Linux | the guard |

## see also

- **Python: functions** — a coroutine is a function with `async`
- **Python: classes and objects** — where shared state usually lives
- **Python: modules and the standard library** — `threading`, `asyncio`, `multiprocessing`
- **processes and signals** — what `multiprocessing` does underneath
- **serving many clients at once** — the problem `webserv` solves
