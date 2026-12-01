# Python: exceptions

## what it is

An exception is an error that **interrupts** the flow and travels up until
someone catches it. It replaces C's return code: instead of returning `-1` and
hoping somebody checks, the program stops where the problem happened.

## how you write it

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

## how it works

**An exception travels up until it is caught.** If nobody catches it, the
program exits with a non-zero code and writes the *traceback* to stderr — the
call chain, outside in, with the exact line. It is a free bug report, and it is
more information than a segfault gives.

**Catch what you know how to handle.** `except ValueError:` handles the failed
conversion. `except Exception:` catches everything and is almost always wrong:
it hides the bug you wanted to see, and turns a `TypeError` into a message about
invalid numbers. A bare `except:` is worse — it catches even `Ctrl-C`.

**`as erro` gives you the object.** `print(erro)` shows the message whoever
raised it wrote. `type(erro).__name__` gives the class name.

**The `try`'s `else` runs when there was no exception.** It is for what
**depends** on success but should not sit inside the `try`, so you do not catch
exceptions that belong to another risk.

**`finally` always runs** — with an exception, without one, and even with a
`return` in between. It is where you release what you took. `with` exists
precisely so you do not have to write the `finally` by hand.

**Raising matters as much as catching.** A function that receives invalid data
should `raise`, not return `None` nor print a warning: the caller decides what
to do. Returning `None` on error is what makes a bug show up three functions
later.

**Python prefers asking forgiveness to asking permission.** "Try, and handle the
error" (EAFP) instead of "check before trying" (LBYL). Both work, and the first
has no window between the check and the use: between `if p.exists()` and
`open(p)`, the file can vanish.

**`assert` is for the programmer, not the user.** It checks what **must** be
true by construction. It disappears with `python -O`, so never use it to
validate input: validation that disappears is not validation.

## examples

Converting what comes from outside, the most common case of all:

    try:
        n = int(input())
    except ValueError:
        print("não é um inteiro")
        n = 0

The same with `else`, to separate the risk from the rest:

    try:
        n = int(input())
    except ValueError:
        print("não é um inteiro")
    else:
        print(n * 2)        # só corre se a conversão passou

Raising with a useful message:

    def nota(valor):
        if not 0 <= valor <= 20:
            raise ValueError(f"nota fora do intervalo: {valor}")
        return valor

Your own exception, so the caller can tell your error from the others:

    class NotaInvalida(Exception):
        pass

    try:
        nota(50)
    except NotaInvalida as erro:
        print("erro de nota:", erro)

Asking forgiveness instead of permission:

    try:
        with open("config.txt") as f:
            texto = f.read()
    except FileNotFoundError:
        texto = ""          # não há configuração: usa a de omissão

Failing with an exit code, like a Unix program:

    import sys

    if len(sys.argv) != 2:
        print("uso: programa <ficheiro>", file=sys.stderr)
        sys.exit(1)

The exceptions you will meet most:

| exception | when |
|---|---|
| `ValueError` | right type, wrong value: `int("ola")` |
| `TypeError` | wrong type: `"2" + 2` |
| `KeyError` | a key that is not in the dictionary |
| `IndexError` | an index past the list |
| `FileNotFoundError` | `open` of a file that is not there |
| `ZeroDivisionError` | division by zero |
| `AttributeError` | a method or attribute that does not exist (often on a `None`) |
| `StopIteration` | `next()` on an exhausted iterator |

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| a bare `except:` | catches everything, even `Ctrl-C` | `except ValueError:` |
| `except Exception: pass` | the bug vanishes silently | handle it, or let it rise |
| a `try` with twenty lines in it | you cannot tell which one failed | only the risky line |
| returning `None` on error | the error shows up three functions later | `raise` |
| `assert` to validate input | disappears with `python -O` | `if ...: raise` |
| `raise ValueError` with no message | the traceback does not say what went wrong | `raise ValueError(f"...")` |
| catching and re-printing the traceback | two messages for one error | one of the two |

## see also

- **Python: files and paths** — the missing file, and `with`
- **Python: types, numbers and truth** — the conversions that raise `ValueError`
- **Python: functions** — who returns `None` and who raises
- **Python: automated tests** — how you check that a function **raises**
- **exit codes** — the shell's `$?`, which is what `sys.exit` picks
