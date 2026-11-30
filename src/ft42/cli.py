"""Linha de comandos do ft42."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import time
from pathlib import Path

from .core import jail
from .core.content import DEFAULT_PACKS, load_concepts
from .core.curriculum import Curriculum, Learner, Level
from .core.progress import Progress
from .core.shellex import ShellExercise, ShellRunner, guidance_for
from .core.shellpack import as_items, load_shell_pack
from .core.verdict import Report

# ---------------------------------------------------------------------------
#  Cores
# ---------------------------------------------------------------------------

_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _COLOR else text


def bold(t: str) -> str:
    return _c("1", t)


def dim(t: str) -> str:
    return _c("2", t)


def green(t: str) -> str:
    return _c("32", t)


def red(t: str) -> str:
    return _c("31", t)


def yellow(t: str) -> str:
    return _c("33", t)


def cyan(t: str) -> str:
    return _c("36", t)


def rule(char: str = "─") -> str:
    return dim(char * min(shutil.get_terminal_size((78, 24)).columns, 78))


def _keep_as_is(line: str) -> bool:
    """Linhas que não devem ser refluídas: código, tabelas e listas."""
    stripped = line.lstrip()
    return (
        line.startswith("    ")          # bloco de código indentado
        or stripped.startswith(("|", "- ", "* ", "#", ">"))
        or stripped.startswith(("1.", "2.", "3.", "4.", "5.", "6."))
    )


def wrap(text: str, indent: str = "") -> str:
    """Reflui o texto à largura do terminal.

    Junta as linhas de cada parágrafo **antes** de reflui. A primeira versão
    refluía linha a linha, e como o conteúdo vem escrito com mudanças de linha a
    cada ~80 colunas, o resultado saía picado ("Chama-se a / pasta de / trabalho
    actual."). Num texto cujo objectivo é ensinar, isso é um defeito real.
    """
    import textwrap

    width = max(
        min(shutil.get_terminal_size((78, 24)).columns, 78) - len(indent), 30
    )
    out: list[str] = []
    paragraph: list[str] = []

    def flush() -> None:
        if paragraph:
            joined = " ".join(paragraph)
            out.extend(indent + line for line in textwrap.wrap(joined, width))
            paragraph.clear()

    for line in text.strip().split("\n"):
        if not line.strip():
            flush()
            out.append("")
        elif _keep_as_is(line):
            flush()
            out.append(indent + line)
        else:
            paragraph.append(line.strip())
    flush()
    return "\n".join(out)


# ---------------------------------------------------------------------------
#  Contexto carregado uma vez
# ---------------------------------------------------------------------------


class Context:
    def __init__(self, db: Path | None = None) -> None:
        self.shell = load_shell_pack()
        self.by_id = {e.id: e for e in self.shell}
        self.curriculum = Curriculum.build(
            load_concepts(DEFAULT_PACKS / "curriculum.toml"), as_items(self.shell)
        )
        self.progress = Progress(db)
        self.learner = Learner.from_progress(
            self.curriculum, self.progress, declared={"terminal"}
        )

    def close(self) -> None:
        self.progress.close()

    def resolve(self, token: str) -> ShellExercise | None:
        """Aceita `22`, `022`, `shell/022` ou parte do título."""
        token = token.strip()
        if token.isdigit():
            return self.by_id.get(f"shell/{int(token):03d}")
        if token in self.by_id:
            return self.by_id[token]
        matches = [e for e in self.shell if token.lower() in e.title.lower()]
        return matches[0] if len(matches) == 1 else None


# ---------------------------------------------------------------------------
#  Render
# ---------------------------------------------------------------------------


def show_report(report: Report) -> None:
    if report.ok:
        print(green(bold("  ✔ CORRECTO")) + dim(f"   {report.passed_cases}/{report.total_cases} casos"))
        return

    for finding in report.sorted_findings():
        head = red(bold("  ✘ " + finding.title))
        if not finding.fault.blames_student:
            head = yellow(bold("  ⚠ " + finding.title)) + dim(f"  [{finding.fault.value}]")
        print(head)
        if finding.why:
            print(wrap(finding.why, "    "))
        if finding.fix:
            print(dim(wrap(finding.fix, "    ")))
        if finding.evidence and "---" in finding.evidence:
            expected, _, got = finding.evidence.partition("--- obtido:")
            print(dim("    esperado:"))
            for line in expected.replace("esperado:", "").strip().splitlines()[:6]:
                print(green(f"      {line}"))
            print(dim("    obtido:"))
            for line in got.strip().splitlines()[:6] or ["(nada)"]:
                print(red(f"      {line}"))


def read_answer() -> str | None:
    """Lê a resposta. Linha vazia termina; `:` inicia um comando."""
    print(dim("  Escreve a resposta. Linha vazia para submeter."))
    print(dim("  :pista  :solucao  :saltar  :sair"))
    lines: list[str] = []
    while True:
        try:
            line = input(cyan("  > ") if not lines else cyan("  . "))
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if line.startswith(":"):
            return line
        if not line.strip():
            if lines:
                return "\n".join(lines)
            continue
        lines.append(line)


def practise(ctx: Context, exercise: ShellExercise) -> str:
    """Um exercício, até acertar ou desistir. Devolve 'ok', 'skip' ou 'quit'."""
    stats = ctx.progress.stats(exercise.id)
    print()
    print(rule("═"))
    marker = green(" ✔") if stats.solved else ""
    print(bold(f" {exercise.id}  {exercise.title}") + marker)
    print(dim(f" nível {exercise.level.value} ({exercise.level.label})"
              f" · tentativas: {stats.attempts}"))
    print(rule("═"))
    print(wrap(exercise.statement, " "))
    print()

    while True:
        answer = read_answer()
        if answer is None or answer.startswith(":sair"):
            return "quit"
        if answer.startswith(":saltar"):
            return "skip"
        if answer.startswith((":pista", ":sol")):
            guia = guidance_for(exercise, ctx.progress)
            if answer.startswith(":sol") and not guia.reveals_solution:
                print(yellow(f"  A solução aparece depois de {guia.attempts_left}"
                             " tentativa(s) falhada(s)."))
                if guia.hint:
                    print(cyan("  pista: ") + guia.hint)
            elif guia.reveals_solution:
                print(yellow(bold("  Solução:")))
                for line in guia.solution.splitlines():
                    print(f"      {line}")
                print()
                print(wrap(guia.explanation, "  "))
            elif guia.hint:
                print(cyan("  pista: ") + guia.hint)
            else:
                print(dim("  Sem pistas para este exercício."))
            continue

        started = time.monotonic()
        report = ShellRunner(exercise).check(answer)
        elapsed = time.monotonic() - started
        ctx.progress.record(exercise.id, passed=report.ok, seconds=elapsed)
        print()
        show_report(report)

        if report.ok:
            ctx.learner.record_pass(exercise.id)
            return "ok"

        guia = guidance_for(exercise, ctx.progress)
        if guia.reveals_solution:
            print()
            print(yellow(bold("  Três tentativas. Aqui está a solução:")))
            for line in guia.solution.splitlines():
                print(f"      {line}")
            print()
            print(wrap(guia.explanation, "  "))
            print()
            print(dim("  Experimenta escrevê-la tu, para ficar."))
        elif guia.hint:
            print(cyan("  pista: ") + guia.hint)
            print(dim(f"  solução em {guia.attempts_left} tentativa(s)"))
        print()


# ---------------------------------------------------------------------------
#  Comandos
# ---------------------------------------------------------------------------


def cmd_list(ctx: Context, args) -> int:
    print()
    print(bold(" Exercícios de shell"))
    print(rule())
    level = None
    for exercise in ctx.shell:
        if exercise.level != level:
            level = exercise.level
            print(dim(f"\n  nível {level.value} — {level.label}"))
        stats = ctx.progress.stats(exercise.id)
        if stats.solved:
            mark = green("✔")
        elif stats.attempts:
            mark = yellow("…")
        else:
            mark = dim("·")
        locked = "" if ctx.learner.can_do(exercise.id) else red(" 🔒")
        number = exercise.id.split("/")[1]
        print(f"   {mark} {number}  {exercise.title}{locked}")
    summary = ctx.progress.summary()
    print()
    print(rule())
    print(f" resolvidos: {green(str(summary['exercises_solved']))}/{len(ctx.shell)}"
          f"   tentativas: {summary['total_attempts']}")
    print(dim(" ft42 shell <número>   para fazer um"))
    print()
    return 0


def cmd_shell(ctx: Context, args) -> int:
    if args.exercise:
        exercise = ctx.resolve(args.exercise)
        if exercise is None:
            print(red(f" não encontrei o exercício {args.exercise!r}"))
            return 1
        queue = [exercise]
    else:
        queue = [
            e for e in ctx.shell
            if not ctx.progress.stats(e.id).solved and ctx.learner.can_do(e.id)
        ]
        if not queue:
            print(green(" Já resolveste todos os exercícios disponíveis."))
            return 0

    done = 0
    for exercise in queue:
        outcome = practise(ctx, exercise)
        if outcome == "quit":
            break
        if outcome == "ok":
            done += 1
            print(green(f"\n  Feito. {done} resolvido(s) nesta sessão.\n"))
    print(dim(f" Sessão terminada. {done} resolvido(s)."))
    return 0


def cmd_next(ctx: Context, args) -> int:
    print()
    print(bold(f" Estás no nível {ctx.learner.level.value} — {ctx.learner.level.label}"))
    completed = ctx.learner.level_completed
    print(dim(f" último nível sólido: "
              f"{completed.label if completed else 'nenhum ainda'}"))
    print()
    print(bold(" O que fazer a seguir:"))
    steps = ctx.learner.next_steps(limit=5, kind="exercise")
    if not steps:
        print(dim("   nada pendente — já dominas tudo o que há aqui"))
    for item in steps:
        print(f"   {cyan(item.id.split('/')[1])}  {item.title}")

    gaps = ctx.learner.gaps()
    if gaps:
        print()
        print(yellow(" Lacunas que deixaste atrás:"))
        for concept in gaps[:5]:
            print(f"   · {concept.name}")
    print()
    return 0


def cmd_progress(ctx: Context, args) -> int:
    summary = ctx.progress.summary()
    print()
    print(bold(" Progresso"))
    print(rule())
    print(f" exercícios resolvidos : {green(str(summary['exercises_solved']))}"
          f" de {len(ctx.shell)}")
    print(f" exercícios tentados   : {summary['exercises_tried']}")
    print(f" tentativas totais     : {summary['total_attempts']}")
    print()
    print(bold(" Escada de conceitos"))
    for level, (done, total) in ctx.curriculum.progress_by_level(
        ctx.learner.mastered
    ).items():
        filled = int(round(12 * done / total)) if total else 0
        bar = green("█" * filled) + dim("░" * (12 - filled))
        print(f"  {level.value} {level.label:<18} {bar} {done:>2}/{total}")

    weakest = ctx.progress.weakest(limit=5)
    if weakest:
        print()
        print(yellow(" Onde estás a tropeçar mais:"))
        for stats in weakest:
            title = ctx.by_id[stats.exercise].title if stats.exercise in ctx.by_id \
                else stats.exercise
            print(f"   {stats.exercise.split('/')[-1]}  {title}"
                  + dim(f"  ({stats.failures} falha(s))"))
    print()
    return 0


def cmd_doctor(ctx: Context, args) -> int:
    from .core import runner

    print()
    print(bold(" Ferramentas"))
    print(rule())
    needed = {
        "bash": "correr os exercícios de shell",
        "cc": "compilar C",
        "make": "projetos com Makefile",
        "norminette": "verificar a Norma",
        "valgrind": "detectar fugas de memória",
        "git": "cópia que respeita o .gitignore",
    }
    missing = 0
    for tool, why in needed.items():
        if runner.tool_available(tool):
            print(f"  {green('✔')} {tool:<12} {dim(why)}")
        else:
            missing += 1
            print(f"  {red('✘')} {tool:<12} {dim(why)}")
    print()
    print(bold(" Segurança"))
    print(rule())
    if jail.available().is_real:
        print(f"  {green('✔')} {jail.describe()}")
    else:
        print(f"  {yellow('⚠')} {jail.describe()}")
    print()
    print(f" conteúdo: {len(ctx.shell)} exercícios de shell,"
          f" {len(ctx.curriculum.concepts)} conceitos")
    print(f" progresso em: {ctx.progress.path}")
    print()
    return 1 if missing else 0


def cmd_reset(ctx: Context, args) -> int:
    exercise = ctx.resolve(args.exercise)
    if exercise is None:
        print(red(f" não encontrei {args.exercise!r}"))
        return 1
    ctx.progress.reset(exercise.id)
    print(f" histórico de {exercise.id} apagado")
    return 0


def menu(ctx: Context) -> int:
    while True:
        print()
        print(rule("═"))
        print(bold("  ft42") + dim("   prática e testes para a 42"))
        print(rule("═"))
        summary = ctx.progress.summary()
        print(f"  nível {ctx.learner.level.value} ({ctx.learner.level.label})"
              f"   ·   {summary['exercises_solved']}/{len(ctx.shell)} exercícios")
        print()
        print("   1  continuar de onde parei")
        print("   2  lista de exercícios")
        print("   3  o que fazer a seguir")
        print("   4  progresso")
        print("   5  escolher exercício pelo número")
        print("   q  sair")
        print()
        try:
            choice = input(cyan("  > ")).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if choice in ("q", "sair", "quit"):
            return 0
        if choice == "1":
            cmd_shell(ctx, argparse.Namespace(exercise=None))
        elif choice == "2":
            cmd_list(ctx, None)
        elif choice == "3":
            cmd_next(ctx, None)
        elif choice == "4":
            cmd_progress(ctx, None)
        elif choice == "5":
            try:
                which = input(cyan("  número > ")).strip()
            except (EOFError, KeyboardInterrupt):
                continue
            cmd_shell(ctx, argparse.Namespace(exercise=which))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ft42",
        description="Prática e testes para o percurso da 42.",
    )
    parser.add_argument("--db", type=Path, default=None,
                        help="ficheiro de progresso alternativo")
    subparsers = parser.add_subparsers(dest="command")

    shell_parser = subparsers.add_parser("shell", help="fazer exercícios de shell")
    shell_parser.add_argument("exercise", nargs="?",
                              help="número, id ou parte do título")
    subparsers.add_parser("list", help="listar os exercícios")
    subparsers.add_parser("next", help="o que fazer a seguir")
    subparsers.add_parser("progress", help="ver o progresso")
    subparsers.add_parser("doctor", help="verificar ferramentas e conteúdo")
    reset_parser = subparsers.add_parser("reset", help="apagar o histórico de um exercício")
    reset_parser.add_argument("exercise")

    args = parser.parse_args(argv)

    ctx = Context(args.db)
    try:
        handlers = {
            "shell": cmd_shell,
            "list": cmd_list,
            "next": cmd_next,
            "progress": cmd_progress,
            "doctor": cmd_doctor,
            "reset": cmd_reset,
        }
        if args.command is None:
            return menu(ctx)
        return handlers[args.command](ctx, args)
    finally:
        ctx.close()


if __name__ == "__main__":
    sys.exit(main())
