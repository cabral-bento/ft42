"""The skips CI accepts, and why. Any other one turns it red.

A test that skips itself looks the same as one that passed. On whoever's
machine that is fine; in CI it is a check gone without a word. So each skip
that is expected there is written here: the file of the test (even if a helper
of another file is what skips it), the reason it gives,
where it is expected, and why nothing is lost.

The places: "3.10", "3.11" and "3.x" are the suite's, one for each version of
Python, and "native" is the job that builds the Rust binaries. "3.10" and
"native" run on ubuntu-22.04, where the box has to work: no skip for the lack
of `bwrap` is accepted there.
"""

from __future__ import annotations

from typing import NamedTuple

SUITE = frozenset({"3.10", "3.11", "3.x"})
#: ubuntu-latest: AppArmor may stop `bwrap` there. Where it does, these are
#: covered by "3.10", on the same tests.
LATEST = frozenset({"3.11", "3.x"})
JAMMY = frozenset({"3.10", "native"})


class Salto(NamedTuple):
    ficheiro: str
    razao: str
    sitios: frozenset[str]
    porque: str


_SEM_CAIXA = "the box may not work on ubuntu-latest; 3.10 requires it"
_NATIVO = "the job `native` builds it and runs these"
_SO_CA = "real projects of the author's, which are not in the repository"

SALTOS = (
    *(Salto(f, r, LATEST, _SEM_CAIXA) for f, r in (
        ("test_jail.py", "bwrap não está instalado"),
        ("test_seguranca.py", "bwrap não está instalado"),
        ("test_espaco.py", "bwrap não isola aqui"),
        ("test_interrompe.py", "bwrap não isola aqui"),
        ("test_fim_da_resposta.py", "bwrap não isola aqui"),
        ("test_fim_da_resposta.py",
         "the kernel counts the processes of the whole user"),
        ("test_pyprojeto.py", "bwrap não isola aqui"),
        ("test_ensaios_linux.py", "needs bwrap working"),
        ("test_nao_avaliado.py", "needs bwrap working"),
        ("test_verifica.py", "needs bwrap working"))),
    *(Salto(f, r, SUITE, _NATIVO) for f, r in (
        ("test_jail_helper.py", "ft42-jail is not built"),
        ("test_jail_helper.py", "needs both ft42-jail and bwrap"),
        ("test_espaco.py", "ft42-jail is not built"),
        ("test_interrompe.py", "ft42-jail is not built"),
        ("test_verifica.py", "ft42-jail is not built"),
        ("test_fim_da_resposta.py", "ft42-jail is not built"),
        ("test_corretor_comum.py", "ft42-jail is not built here"),
        ("test_packs_native.py", "ft42-packs is not built"))),
    Salto("test_espaco.py", "needs bwrap 0.7, with --size", JAMMY | LATEST,
          "ubuntu-22.04 has 0.6.1, and there the box has no such cap"),
    Salto("test_fim_da_resposta.py", "no signal fence here", JAMMY,
          "it takes Linux 6.12: ubuntu-latest has it, and there they run in "
          "Python; in Rust, only on a real machine"),
    Salto("test_jail.py", "sem Landlock 6", SUITE,
          "it takes Linux 6.12, and the runner has the kernel it has"),
    Salto("test_project.py", "os projetos reais não estão nesta máquina",
          SUITE, _SO_CA),
    Salto("test_project.py", "sem um cabeçalho real para copiar",
          SUITE, _SO_CA),
    Salto("test_projetos_veredito.py", "sem um cabeçalho real para copiar",
          SUITE, _SO_CA),
    Salto("test_migrar.py", "este clone não tem o 8508d6c", SUITE,
          "the checkout brings one commit; it compares a copy with history"),
    Salto("test_toml.py", "Python 3.10", frozenset({"3.10"}),
          "tomllib came with 3.11"),
    Salto("test_toml.py", "Python 3.10: só há um", frozenset({"3.10"}),
          "tomllib came with 3.11"),
)


def nativos() -> list[str]:
    """The files the suite leaves to whoever builds the Rust binaries."""
    return sorted({f"tests/{s.ficheiro}" for s in SALTOS
                   if s.porque == _NATIVO})


def so_cada_um() -> list[str]:
    """The test files with something that no job of CI runs: whoever changes
    the code has to run these on a real machine. What needs a Rust binary only
    runs in `native`, and a skip there is a skip everywhere."""
    return sorted({s.ficheiro for s in SALTOS if s.porque != _NATIVO and (
        SUITE <= s.sitios
        or "native" in s.sitios and f"tests/{s.ficheiro}" in nativos())})


def permitido(sitio: str, ficheiro: str, razao: str) -> Salto | None:
    for s in SALTOS:
        if (s.ficheiro, s.razao) == (ficheiro, razao) and sitio in s.sitios:
            return s
    return None
