#!/usr/bin/env python3
"""Imports the 42_examshell exam exercises into ft42's format.

It runs once, and the result — `packs/exames/*.toml` — is what stays in the
repository. The importer is kept so we can reimport when the upstream adds
exercises.

The exercises are not original to ft42: they are included with an authorisation
that is for ft42 only, and remain the work of their authors (see NOTICE).

What is imported from each exercise:

- `sub.txt`     the statement, and the list of allowed functions
- `<name>.c`    the reference solution, which becomes the oracle
- `main.c`      the `main` the statement gives, when there is one
- `*.h`         the statement's headers
- `tester.sh`   the test arguments

The rest of `tester.sh` is discarded, because it is precisely the part that was
wrong — it did not check compilation, dropped stderr and did not detect signals.

Usage:
    python3 tools/importar_exames.py ~/Documents/42_examshell
"""

from __future__ import annotations

import re
import shlex
import sys
from pathlib import Path

#: Exercícios cujos casos (e, nalguns, a referência) foram escritos à mão
#: depois de importar, porque o upstream não os dava numa forma que este
#: importador leia. Reimportar por cima perde esse trabalho: compara antes.
CORRIGIDOS_A_MAO = (
    "broken_gnl", "filter", "n_queens", "permutations", "powerset", "rip",
    "tsp", "argo", "vbc", "bsq", "life", "max", "ft_popen", "ft_strcmp",
    #: These only gained cases: a second `main.c`, or other arguments.
    "ft_swap", "search_and_replace", "ft_list_size", "hidenp", "flood_fill",
    "fprime", "ft_list_foreach", "ft_list_remove_if", "rostring",
    "sort_int_tab", "sort_list", "picoshell", "sandbox",
)

#: `./out1 "a" "b" > out1.txt` — a linha que corre a referência.
RUN = re.compile(r"^\s*\./out1\b(?P<args>[^>|\n]*)")

#: Os níveis do examshell não correspondem aos do ft42. Mapeamos.
LEVEL_BY_RANK = {
    ("rank02", "level0"): 2,
    ("rank02", "level1"): 2,
    ("rank02", "level2"): 3,
    ("rank02", "level3"): 3,
    ("rank03", "level1"): 3,
    ("rank03", "level2"): 4,
    ("rank04", "level1"): 4,
    ("rank04", "level2"): 4,
    ("rank05", "level1"): 5,
    ("rank05", "level2"): 5,
    ("rank06", ""): 5,
}

#: Conceitos do ft42 que cada nível de exame pressupõe e exercita. Grosseiro de
#: propósito: o valor está nos exercícios, não numa taxonomia fina.
CONCEPTS_BY_LEVEL = {
    # Os exames SÃO a prática de C do ft42: não há um trilho de C básico, e os
    # alunos reais aprendem-no na Piscine. Por isso é cada nível de exame que
    # ensina os conceitos que exercita, em vez de os exigir de um trilho
    # inexistente — que era o que os deixava trancados para sempre.
    2: (
        ("main", "tipos", "operadores", "condicao", "ciclo", "funcao",
         "array", "string", "write", "escopo"),
        ("compilar",),
    ),
    3: (
        ("ponteiro", "aritmetica-ponteiros", "argumentos"),
        ("funcao", "array", "string"),
    ),
    4: (
        ("stack-heap", "malloc", "ponteiro-ponteiro"),
        ("ponteiro",),
    ),
    5: ((), ("malloc", "ponteiro-ponteiro")),
}


def extract_args(tester: Path) -> list[list[str]]:
    """Os conjuntos de argumentos com que a referência é corrida.

    Usa o `shlex` para respeitar as aspas, que é o que distingue
    `"uma frase longa"` de cinco argumentos.
    """
    found: list[list[str]] = []
    try:
        text = tester.read_text(errors="replace")
    except OSError:
        return found

    for line in text.splitlines():
        match = RUN.match(line)
        if match is None:
            continue
        raw = match.group("args").strip()
        try:
            args = shlex.split(raw) if raw else []
        except ValueError:
            continue  # aspas desequilibradas no tester original
        if args not in found:
            found.append(args)
    return found


def parse_subject(sub: Path) -> tuple[str, list[str]]:
    """O enunciado e as funções permitidas."""
    text = sub.read_text(errors="replace")
    allowed: list[str] = []
    for line in text.splitlines():
        if line.lower().startswith("allowed functions"):
            _, _, rest = line.partition(":")
            allowed = [f.strip() for f in rest.split(",") if f.strip()]
            break
    return text.strip(), allowed


def quote(value: str) -> str:
    """Escapa para uma string TOML de três aspas."""
    return value.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')


def collect(root: Path) -> list[dict]:
    resources = root / ".resources"
    found: list[dict] = []

    for sub in sorted(resources.rglob("sub.txt")):
        folder = sub.parent
        name = folder.name
        parts = folder.relative_to(resources).parts
        rank = parts[0]
        level_dir = parts[1] if len(parts) > 2 else ""
        level = LEVEL_BY_RANK.get((rank, level_dir))
        if level is None:
            continue

        reference = folder / f"{name}.c"
        if not reference.exists():
            # Without a reference there is no oracle. Five exercises stop here
            # (scanf, bigint, vect2, polyset, mini_db) and are left out.
            continue

        statement, allowed = parse_subject(sub)
        cases = extract_args(folder / "tester.sh")
        if folder.name in CORRIGIDOS_A_MAO:
            print(f"  aviso: {folder.name} foi corrigido à mão no pack; "
                  "reimportar perde os casos e a referência corrigida",
                  file=sys.stderr)
        if not cases:
            #: Era um `[[]]` silencioso: um caso sem argumentos nem entrada,
            #: que deixou onze exercícios dos ranks 03 a 05 praticamente sem
            #: teste. Continua a ser preciso um caso para o pack carregar, mas
            #: agora diz-se em voz alta.
            print(f"  aviso: {folder.name}: o tester.sh não tem `./out1 <args>`"
                  " — escreve os casos à mão", file=sys.stderr)
            cases = [[]]

        given: dict[str, str] = {}
        for extra in sorted(folder.glob("*.h")):
            given[extra.name] = extra.read_text(errors="replace")
        main = folder / "main.c"
        if main.exists():
            given["main.c"] = main.read_text(errors="replace")

        found.append({
            "id": f"exame/{rank[-2:]}{level_dir[-1] if level_dir else '0'}"
                  f"-{name}",
            "name": name,
            "rank": rank,
            "level": level,
            "statement": statement,
            "allowed": allowed,
            "solution": reference.read_text(errors="replace"),
            "given": given,
            "cases": cases,
        })
    return found


def emit(exercises: list[dict], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "#  The 70 exam exercises of ranks 02 to 06 are not original to ft42. They were",
        "#  imported from 42_examshell, including all the statements and most of the",
        "#  solutions, test programs and cases, and are included with an authorisation",
        "#  that is for ft42 only. They remain the work of their authors, and the Apache",
        "#  License does not cover them: see NOTICE.",
        "#",
        "#  Generated by tools/importar_exames.py; do not edit by hand.",
        "#  The original tester.sh was discarded, because it did not check compilation,",
        "#  detect signals, or tell a crash from empty output.",
        "",
    ]
    for exercise in exercises:
        teaches, requires = CONCEPTS_BY_LEVEL.get(exercise["level"], ((), ()))
        lines += [
            "[[exercise]]",
            f'id = "{exercise["id"]}"',
            f'title = "{exercise["name"]}"',
            f'level = {exercise["level"]}',
            f'filename = "{exercise["name"]}.c"',
            f'rank = "{exercise["rank"]}"',
            "teaches = [" + ", ".join(f'"{c}"' for c in teaches) + "]",
            "requires = [" + ", ".join(f'"{c}"' for c in requires) + "]",
            "allowed = [" + ", ".join(
                f'"{f}"' for f in exercise["allowed"]) + "]",
            'statement = """',
            quote(exercise["statement"]),
            '"""',
            'solution = """',
            quote(exercise["solution"]),
            '"""',
        ]
        if exercise["given"]:
            lines.append("[exercise.given]")
            for name, content in exercise["given"].items():
                lines += [f'"{name}" = """', quote(content), '"""']
        for args in exercise["cases"]:
            lines.append("[[exercise.case]]")
            lines.append(
                "args = [" + ", ".join(f'"{quote(a)}"' for a in args) + "]"
            )
        lines.append("")
    out.write_text("\n".join(lines))


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 1
    root = Path(argv[1]).expanduser()
    if not (root / ".resources").is_dir():
        print(f"não encontrei {root}/.resources")
        return 1

    exercises = collect(root)
    by_rank: dict[str, list[dict]] = {}
    for exercise in exercises:
        by_rank.setdefault(exercise["rank"], []).append(exercise)

    target = Path(__file__).resolve().parents[1] / "packs" / "exames"
    for rank, group in sorted(by_rank.items()):
        emit(group, target / f"{rank}.toml")
        casos = sum(len(e["cases"]) for e in group)
        print(f"  {rank}: {len(group)} exercícios, {casos} casos")
    print(f"total: {len(exercises)} exercícios")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
