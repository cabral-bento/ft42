#!/usr/bin/env python3
"""Does copying the output pass? One line per C exercise.

    python3 tools/saida_copiada_c.py              all of them, and writes the table
    python3 tools/saida_copiada_c.py exame/017    only these, and writes nothing

The copy knows what the student sees: the right output of the first case, and of
each case the statement shows. For anything else it repeats one of those. It
does not compute anything, and goes through the grader the student uses.

`saida_copiada_c.tsv` keeps the result, with the columns of the table for shell
and make; the last one is written by hand, and says why a copy may pass.
"""

from __future__ import annotations

import multiprocessing
import os
import platform
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
TABELA = Path(__file__).with_suffix(".tsv")
CABECA = "exercise\tpart\tcopied output\twhy it may pass"

#: It runs before `main`, with its arguments, and ends the program: the same
#: copy serves an exercise that asks for a program and one that asks for a
#: function. No library function: the allowed ones are checked.
#: shortcut: x86-64 only, port `chama` when somebody runs this on ARM.
COPIA = r"""
struct s_visto { int ac; const char *av[16]; const char *in; long nin;
    const char *out; long nout; const char *err; long nerr; int status; };
static const struct s_visto g_vistos[] = {
%s};
static long chama(long n, long a, const void *b, long c)
{
    long r;
    __asm__ volatile ("syscall" : "=a"(r) : "a"(n), "D"(a), "S"(b), "d"(c)
        : "rcx", "r11", "memory");
    return (r);
}
static int igual(const char *a, const char *b)
{
    while (*a && *a == *b) { a++; b++; }
    return (*a == *b);
}
__attribute__((constructor)) static void copia(int ac, char **av)
{
    static char in[1 << 20];
    long nin = 0, r, k, i, n = sizeof g_vistos / sizeof *g_vistos;
    const struct s_visto *v = g_vistos;
    while (%d && (r = chama(0, 0, in + nin, sizeof in - nin)) > 0)
        nin += r;
    for (k = 1; k < n; k++)
    {
        if (g_vistos[k].ac != ac - 1 || g_vistos[k].nin != nin)
            continue ;
        for (i = 0; i < ac - 1 && igual(av[i + 1], g_vistos[k].av[i]); i++) ;
        if (i < ac - 1)
            continue ;
        for (i = 0; i < nin && in[i] == g_vistos[k].in[i]; i++) ;
        if (i == nin)
            v = &g_vistos[k];
    }
    chama(1, 1, v->out, v->nout);
    chama(1, 2, v->err, v->nerr);
    chama(231, v->status, 0, 0);
}
"""


def _texto(texto: str) -> str:
    return '"' + "".join(f"\\{b:03o}" for b in
                         texto.encode("utf-8", "surrogateescape")) + '"'


def _visto(caso, r) -> str:
    def par(texto):
        return f"{_texto(texto)}, {len(texto.encode('utf-8', 'surrogateescape'))}"

    args = ", ".join(map(_texto, caso.args)) or "0"
    return (f"{{{len(caso.args)}, {{{args}}}, {par(caso.stdin)}, "
            f"{par(r.stdout)}, {par(r.stderr)}, {r.status}}},\n")


def _mostrado(caso, exercicio) -> bool:
    """Whether the statement shows this case."""
    if caso.hidden:
        return False
    if exercicio.has_main and not caso.args and not caso.stdin:
        return True
    linha = r"\s+".join(f"[\"']?{re.escape(a)}[\"']?" for a in caso.args)
    nome = re.escape(exercicio.filename[:-2])
    return bool(re.search(rf"{nome}\s*{linha}[ \t]*(?:$|[|<>;])",
                          exercicio.statement, re.M)) \
        and caso.stdin.strip() in exercicio.statement


def copia(exercicio) -> str:
    from ft42.core import varios
    from ft42.core.cex import CRunner

    vistos = []

    class Ve(CRunner):
        def _execute(self, binary, case):
            r = super()._execute(binary, case)
            vistos.append((case, r))
            return r

    relatorio = Ve(exercicio).check(varios.referencia(exercicio))
    if not relatorio.resolvido:
        raise RuntimeError(f"{exercicio.id}: the reference does not pass: "
                           f"{relatorio.sorted_findings()[0]}")
    #: Each case ran twice, the first time with ft42's side.
    casos = vistos[::2]
    sabe = [casos[0], *(c for c in casos[1:] if _mostrado(c[0], exercicio))]
    resto = [r.stdout for c, r in casos if c not in [s[0] for s in sabe]]
    padrao = max(sabe, key=lambda c: resto.count(c[1].stdout))
    tabela = "".join(_visto(c, r) for c, r in [padrao, *sabe])
    return COPIA % (tabela, any(c.stdin for c, _ in casos))


def _exercicios() -> dict:
    from ft42.core.cpack import load_c_pack

    return {e.id: e for e in load_c_pack()}


def corrige_a_copia(exercicio):
    from ft42.core import varios
    from ft42.core.cex import CRunner

    #: The reference comes with it only to link: the copy ends before `main`.
    resposta = dict(varios.ficheiros(exercicio, varios.referencia(exercicio)))
    resposta[exercicio.filename] += copia(exercicio)
    return CRunner(exercicio).check(
        resposta if exercicio.asked else resposta[exercicio.filename])


def passa(eid: str) -> tuple[str, str, str]:
    """What happened to the copy, and why it failed."""
    r = corrige_a_copia(_exercicios()[eid])
    if r.resolvido:
        return eid, "passes", ""
    achado = r.sorted_findings()[0]
    if r.not_student_fault:
        raise RuntimeError(f"{eid}: {achado}")
    return eid, "refused", f"{achado.title}: {achado.why}"


def le() -> dict[str, list[str]]:
    if not TABELA.exists():
        return {}
    return {c[0]: c for c in (linha.split("\t") for linha in TABELA.read_text(
        encoding="utf-8").splitlines())}


def main(prefixos: list[str]) -> int:
    from ft42.core import jail, ordem

    if not jail.available().is_real or platform.machine() != "x86_64":
        print("FAILED: nothing ran, it needs isolation with bwrap and x86-64",
              file=sys.stderr)
        return 1
    base = {i for tema in ordem.le(RAIZ / "src/ft42/packs", "exame").temas
            for i in tema.base}
    ids = [i for i in _exercicios() if not prefixos or i.startswith(tuple(prefixos))]
    antes, linhas, sem_razao = le(), [CABECA], 0
    with ProcessPoolExecutor(2, multiprocessing.get_context("spawn")) as pool:
        for eid, estado, detalhe in pool.map(passa, ids):
            razao = antes.get(eid, [""] * 4)[3] if estado == "passes" else ""
            sem_razao += estado == "passes" and not razao
            parte = "base" if eid in base else "rest"
            linhas.append(f"{eid}\t{parte}\t{estado}\t{razao}")
            if prefixos:
                print(linhas[-1], detalhe, sep="\t", flush=True)
    #: `exame/017-...` is of rank 01.
    grupos: dict[tuple[str, str], list[list[str]]] = {}
    for linha in linhas[1:]:
        c = linha.split("\t")
        grupos.setdefault((c[0][6:8], c[1]), []).append(c)
    for (rank, parte), estes in sorted(grupos.items()):
        passam = [c for c in estes if c[2] == "passes"]
        print(f"rank {rank}, {parte}: {len(estes)} exercises, a copy passes in "
              f"{len(passam)}, {sum(not c[3] for c in passam)} of them "
              "without a reason")
    if not prefixos:
        TABELA.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return int(sem_razao > 0)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="ft42-copia-") as casa:
        #: Before the first import of ft42, which reads them once.
        os.environ.update(HOME=casa, FT42_DIR=os.path.join(casa, ".ft42"))
        sys.exit(main(sys.argv[1:]))
