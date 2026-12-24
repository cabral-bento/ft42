"""The real command, with exercises no pack has yet: a file to repair, and one
whose program is not on this machine.

    python3 tests/ft42_com_inventados.py shell 901
"""

import dataclasses
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from ft42.core import makepack, shellpack  # noqa: E402
from ft42.core.curriculum import Level  # noqa: E402
from ft42.core.shellex import Case, ShellExercise  # noqa: E402

UNIDADE = "[Service]\nExecStart=sleep 60\nUser=notas\n"
CERTA = UNIDADE.replace("=sleep", "=/usr/bin/sleep")
CONSERTA = ShellExercise(
    id="shell/901", title="O serviço que não arranca", level=Level(1),
    statement="O `ExecStart` quer o caminho inteiro do programa.",
    solution=CERTA, hints=("Vê onde está o `sleep`.",),
    cases=(Case(verifica=("grep -c '^ExecStart=/' notas.service",
                          "grep '^User=' notas.service")),),
    filename="notas.service", starter=UNIDADE)
SEM_FERRAMENTA = ShellExercise(
    id="shell/902", title="Quem ouve na porta", level=Level(1),
    statement="Diz quem está à escuta.", solution="echo sim",
    cases=(Case(),), precisa=("ft42-nao-ha",))
FICHEIRO_SEM_FERRAMENTA = dataclasses.replace(
    CONSERTA, id="shell/903", title="Outro serviço", precisa=("ft42-nao-ha",))
SHELL = (CONSERTA, SEM_FERRAMENTA, FICHEIRO_SEM_FERRAMENTA)
ESTRAGADO = "all:\n    @echo ola\n"


def carregadores() -> dict:
    """The loaders to put in place of the real ones: `{module: function}`."""
    do_shell, do_make = shellpack.load_shell_pack, makepack.load_make_pack

    def shell() -> list:
        return [*do_shell(), *SHELL]

    def make() -> list:
        todos = do_make()
        return [*todos, dataclasses.replace(
            todos[0], id="make/901", title="O tab que falta",
            starter=ESTRAGADO)]

    return {shellpack: ("load_shell_pack", shell),
            makepack: ("load_make_pack", make)}


if __name__ == "__main__":
    for modulo, (nome, funcao) in carregadores().items():
        setattr(modulo, nome, funcao)
    from ft42 import cli

    sys.exit(cli.main())
