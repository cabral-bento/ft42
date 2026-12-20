# Python: excepções

## o que é

Uma excepção é um erro que **interrompe** o fluxo e sobe até alguém o apanhar.
Substitui o código de retorno do C: em vez de devolver `-1` e esperar que
alguém verifique, o programa pára no sítio onde o problema aconteceu.

## como se escreve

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

## como funciona

**Uma excepção sobe até ser apanhada.** Se ninguém a apanhar, o programa
termina com código diferente de zero e escreve o *traceback* no stderr — a
lista de chamadas, de fora para dentro, com a linha exacta. É um relatório de
bug gratuito, e é mais informação do que um segfault dá.

**Apanha-se o que se sabe tratar.** `except ValueError:` trata a conversão
falhada. `except Exception:` apanha tudo e é quase sempre um erro: esconde o
bug que querias ver, e transforma um `TypeError` numa mensagem sobre números
inválidos. `except:` sozinho é pior ainda — apanha até o `Ctrl-C`.

**O `as erro` dá acesso ao objecto.** `print(erro)` mostra a mensagem que quem
a levantou escreveu. `type(erro).__name__` dá o nome da classe.

**O `else` do `try` corre quando não houve excepção.** Serve para o que
**depende** do êxito mas não deve estar dentro do `try`, para não apanhar
excepções que não são daquele risco.

**O `finally` corre sempre** — com excepção, sem excepção, e até com um
`return` pelo meio. É onde se liberta o que se tomou. O `with` existe
precisamente para não se ter de escrever o `finally` à mão.

**Levantar é tão importante como apanhar.** Uma função que recebe dados
inválidos deve `raise`, não devolver `None` nem imprimir um aviso: quem a chama
decide o que fazer. Devolver `None` em erro é o que faz um bug aparecer três
funções mais à frente.

**O Python prefere pedir perdão a pedir licença.** «Tenta, e trata o erro»
(EAFP) em vez de «verifica antes de tentar» (LBYL). As duas formas funcionam, e
a primeira não tem a janela entre a verificação e o uso: entre o
`if p.exists()` e o `open(p)`, o ficheiro pode desaparecer.

**O `assert` é para o programador, não para o utilizador.** Verifica o que
**deve** ser verdade por construção. Desaparece com `python -O`, por isso nunca
se usa para validar entrada: a validação que desaparece não é validação.

## exemplos

Converter o que vem de fora, que é o caso mais comum de todos:

    try:
        n = int(input())
    except ValueError:
        print("não é um inteiro")
        n = 0

A mesma coisa com `else`, para separar o risco do resto:

    try:
        n = int(input())
    except ValueError:
        print("não é um inteiro")
    else:
        print(n * 2)        # só corre se a conversão passou

Levantar com uma mensagem útil:

    def nota(valor):
        if not 0 <= valor <= 20:
            raise ValueError(f"nota fora do intervalo: {valor}")
        return valor

Uma excepção própria, para quem chama distinguir o teu erro dos outros:

    class NotaInvalida(Exception):
        pass

    try:
        nota(50)
    except NotaInvalida as erro:
        print("erro de nota:", erro)

Pedir perdão em vez de licença:

    try:
        with open("config.txt") as f:
            texto = f.read()
    except FileNotFoundError:
        texto = ""          # não há configuração: usa a de omissão

Falhar com código de saída, como um programa de Unix:

    import sys

    if len(sys.argv) != 2:
        print("uso: programa <ficheiro>", file=sys.stderr)
        sys.exit(1)

As excepções que vais encontrar mais:

| excepção | quando |
|---|---|
| `ValueError` | o tipo está certo, o valor não: `int("ola")` |
| `TypeError` | o tipo está errado: `"2" + 2` |
| `KeyError` | chave que não existe num dicionário |
| `IndexError` | índice fora da lista |
| `FileNotFoundError` | `open` de um ficheiro que não existe |
| `ZeroDivisionError` | divisão por zero |
| `AttributeError` | método ou atributo que não existe (muitas vezes num `None`) |
| `StopIteration` | o `next()` de um iterador esgotado |

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `except:` sozinho | apanha tudo, até o `Ctrl-C` | `except ValueError:` |
| `except Exception: pass` | o bug desaparece em silêncio | tratar, ou deixar subir |
| `try` com vinte linhas dentro | não se sabe qual delas falhou | só a linha de risco |
| devolver `None` em erro | o erro aparece três funções à frente | `raise` |
| `assert` para validar entrada | desaparece com `python -O` | `if ...: raise` |
| `raise ValueError` sem mensagem | o traceback não diz o que correu mal | `raise ValueError(f"...")` |
| apanhar e voltar a imprimir o traceback | duas mensagens para um erro | uma das duas |

## ver também

- **Python: ficheiros e caminhos** — o ficheiro que não existe, e o `with`
- **Python: tipos, números e verdade** — as conversões que levantam `ValueError`
- **Python: funções** — quem devolve `None` e quem levanta
- **Python: testes automáticos** — como se verifica que uma função **levanta**
- **código de saída** — o `$?` da shell, que é o que o `sys.exit` escolhe
