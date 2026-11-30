"""Verificador do push_swap.

A correcção do push_swap não se verifica função a função: verifica-se
**aplicando as operações que ele imprime** à pilha inicial e vendo se fica
ordenada, com a pilha B vazia.

É o único oráculo possível, porque não há uma saída certa — há muitas sequências
de operações válidas para a mesma entrada, e o que importa é o efeito.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))

from ft42.core import jail, runner  # noqa: E402
from ft42.core.verdict import Finding, Severity  # noqa: E402

#: As onze operações, e o que cada uma faz às duas pilhas.
OPERACOES = {
    "sa", "sb", "ss", "pa", "pb", "ra", "rb", "rr", "rra", "rrb", "rrr",
}

#: Limites habituais do subject. Confirma no teu.
LIMITES = {100: 700, 500: 5500}


def aplicar(a: list[int], b: list[int], op: str) -> None:
    """Aplica uma operação. O topo de cada pilha é o índice 0."""
    if op in ("sa", "ss") and len(a) >= 2:
        a[0], a[1] = a[1], a[0]
    if op in ("sb", "ss") and len(b) >= 2:
        b[0], b[1] = b[1], b[0]
    if op == "pa" and b:
        a.insert(0, b.pop(0))
    if op == "pb" and a:
        b.insert(0, a.pop(0))
    if op in ("ra", "rr") and len(a) >= 2:
        a.append(a.pop(0))
    if op in ("rb", "rr") and len(b) >= 2:
        b.append(b.pop(0))
    if op in ("rra", "rrr") and len(a) >= 2:
        a.insert(0, a.pop())
    if op in ("rrb", "rrr") and len(b) >= 2:
        b.insert(0, b.pop())


def replay(valores: list[int], operacoes: list[str]) -> tuple[bool, str]:
    """Aplica as operações e diz se a pilha A ficou ordenada e a B vazia."""
    a = list(valores)
    b: list[int] = []
    for linha in operacoes:
        if linha not in OPERACOES:
            return False, f"operação desconhecida: {linha!r}"
        aplicar(a, b, linha)
    if b:
        return False, f"a pilha B não ficou vazia: {len(b)} elemento(s)"
    if a != sorted(valores):
        return False, "a pilha A não ficou ordenada"
    return True, ""


def correr(binario: Path, args: list[str]) -> runner.Result:
    script = binario.parent / ".ft42-ps.sh"
    citado = " ".join(f'"{a}"' for a in args)
    script.write_text(f'exec "{binario}" {citado}\n')
    argv, env = jail.build_command(script, binario.parent)
    return runner.run(argv, cwd=binario.parent, timeout=20, env=env)


def verificar(binario: Path, report) -> bool:
    """Corre os casos e acrescenta os achados ao relatório."""
    ok = True

    # -- entradas válidas: as operações têm de ordenar --------------------
    casos: list[list[int]] = [
        [2, 1],
        [1, 2],
        [3, 2, 1],
        [1, 2, 3],
        [2, 1, 3],
        [5, 4, 3, 2, 1],
        [1, 5, 2, 4, 3],
        [0],
        [-1, 1, 0],
        [2147483647, -2147483648, 0],
        list(range(10, 0, -1)),
    ]
    rng = random.Random(42)
    casos.append(rng.sample(range(-1000, 1000), 100))
    casos.append(rng.sample(range(-100000, 100000), 500))

    for valores in casos:
        args = [str(v) for v in valores]
        resultado = correr(binario, args)
        nome = f"{len(valores)} número(s)"

        if resultado.crashed or resultado.timed_out:
            report.add(Finding(
                severity=Severity.FAIL,
                title=f"{nome}: o programa não terminou bem",
                why=resultado.diagnosis,
                fix="Corre com `-fsanitize=address -g` para ter a linha.",
                evidence="argumentos: " + " ".join(args[:12]),
            ))
            ok = False
            continue

        if resultado.status != 0:
            report.add(Finding(
                severity=Severity.FAIL,
                title=f"{nome}: saiu com {resultado.status} numa entrada válida",
                why="Uma entrada válida tem de sair com zero.",
                fix="O código diferente de zero é só para erros de entrada.",
                evidence=resultado.stderr.strip()[:400],
            ))
            ok = False
            continue

        operacoes = resultado.stdout.split()
        certo, porque = replay(valores, operacoes)
        if not certo:
            report.add(Finding(
                severity=Severity.FAIL,
                title=f"{nome}: as operações não ordenam a pilha",
                why=porque,
                fix="Aplica as tuas operações à mão numa entrada pequena e vê "
                    "onde divergem.",
                evidence=(f"entrada: {' '.join(args[:12])}\n"
                          f"operações: {' '.join(operacoes[:20])}"),
            ))
            ok = False
            continue

        if valores == sorted(valores) and operacoes:
            report.add(Finding(
                severity=Severity.FAIL,
                title=f"{nome}: imprimiu operações para uma entrada já ordenada",
                why=f"{len(operacoes)} operação(ões) onde não era preciso nenhuma.",
                fix="Verifica se está ordenada antes de começar a ordenar.",
            ))
            ok = False

        limite = LIMITES.get(len(valores))
        if limite and len(operacoes) > limite:
            report.add(Finding(
                severity=Severity.WARN,
                title=f"{nome}: {len(operacoes)} operações, acima do limite "
                      f"habitual de {limite}",
                why="O subject dá nota pelo número de operações.",
                fix="Os limites mudam entre versões: confirma no teu subject.",
            ))

    # -- entradas inválidas: Error no stderr, saída diferente de zero -----
    invalidas = [
        (["abc"], "não é número"),
        (["1", "abc"], "um argumento não numérico"),
        (["1", "1"], "duplicado"),
        (["2147483648"], "acima do INT_MAX"),
        (["-2147483649"], "abaixo do INT_MIN"),
        (["+"], "só o sinal"),
        (["-"], "só o sinal negativo"),
        (["1x"], "número com letra no fim"),
        ([""], "argumento vazio"),
    ]
    for args, nome in invalidas:
        resultado = correr(binario, args)
        if resultado.crashed:
            report.add(Finding(
                severity=Severity.FAIL,
                title=f"entrada inválida ({nome}): rebentou",
                why=resultado.diagnosis,
                fix="Valida a entrada antes de a usar.",
            ))
            ok = False
            continue
        if resultado.status == 0:
            report.add(Finding(
                severity=Severity.FAIL,
                title=f"entrada inválida ({nome}): saiu com zero",
                why="Uma entrada inválida tem de sair com código diferente de zero.",
                fix="Valida os argumentos e sai com erro.",
                evidence="argumentos: " + " ".join(f'"{a}"' for a in args),
            ))
            ok = False
            continue
        if "Error" not in resultado.stderr:
            report.add(Finding(
                severity=Severity.FAIL,
                title=f"entrada inválida ({nome}): sem `Error` no stderr",
                why=f"O stderr tinha: {resultado.stderr.strip()[:80]!r}",
                fix="O subject pede `Error` seguido de uma mudança de linha, "
                    "**no stderr**, não no stdout.",
            ))
            ok = False
        if resultado.stdout.strip():
            report.add(Finding(
                severity=Severity.FAIL,
                title=f"entrada inválida ({nome}): escreveu no stdout",
                why=f"Imprimiu: {resultado.stdout.strip()[:60]!r}",
                fix="Numa entrada inválida, o stdout fica vazio.",
            ))
            ok = False

    # -- sem argumentos: não escreve nada, sai com zero -------------------
    resultado = correr(binario, [])
    if resultado.stdout.strip() or resultado.stderr.strip():
        report.add(Finding(
            severity=Severity.FAIL,
            title="sem argumentos: escreveu algo",
            why=f"stdout: {resultado.stdout.strip()[:40]!r}, "
                f"stderr: {resultado.stderr.strip()[:40]!r}",
            fix="Sem argumentos, o programa não escreve nada e sai com zero.",
        ))
        ok = False

    return ok
