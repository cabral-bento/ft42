"""The space an answer may take: the copy, the box's memory, the folder.

The sizes are made small here: what is tested is that there is a cap and what
the person reads, not the number.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ft42.core import jail, pyex, pyprojeto, runner, sandbox  # noqa: E402
from ft42.core.cex import CCase, CExercise, CRunner  # noqa: E402
from ft42.core.makeex import MakeCase, MakeExercise, MakeRunner  # noqa: E402
from ft42.core.shellex import Case, ShellExercise, ShellRunner  # noqa: E402
from ft42.core.verdict import Report  # noqa: E402

MB = 1024 ** 2
AJUDANTE = (Path(__file__).resolve().parents[1]
            / "rust/ft42-jail/target/release/ft42-jail")

com_caixa = pytest.mark.skipif(
    not jail.available().is_real, reason="bwrap não isola aqui")
#: Ubuntu 22.04 has 0.6.1: the box works, and its `/tmp` is as it was before.
com_teto = pytest.mark.skipif(
    not jail.available().is_real
    or not jail._can_cap(shutil.which("bwrap") or "bwrap"),
    reason="needs bwrap 0.7, with --size")


@pytest.fixture(params=["python", "rust"])
def nucleo(request, monkeypatch):
    if request.param == "python":
        monkeypatch.setenv("FT42_NO_JAIL", "1")
    elif not AJUDANTE.is_file():
        pytest.skip("ft42-jail is not built")
    else:
        monkeypatch.setenv("FT42_JAIL", str(AJUDANTE))
        monkeypatch.delenv("FT42_NO_JAIL", raising=False)


@pytest.fixture(params=["bwrap", "sem bwrap"])
def caixa(request, monkeypatch):
    if request.param == "sem bwrap":
        monkeypatch.setattr(jail, "available",
                            lambda: jail.Isolation.REDIRECTED)
    elif not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")


#: 60 MB in files of 1 MB, and then it waits: it is stopped or it is not.
ENCHE = ("i=0; while [ $i -lt 60 ]; do head -c 1048576 /dev/zero > {}/f$i; "
         "i=$((i+1)); done; sleep 3; echo fim")


def test_a_pasta_de_trabalho_tem_teto(tmp_path, monkeypatch, nucleo, caixa):
    monkeypatch.setattr(runner, "LIMITE_PASTA", 20 * MB, raising=False)
    r = runner.run(["sh", "-c", ENCHE.format(".")], cwd=tmp_path,
                   jaula=tmp_path, timeout=10)
    assert "fim" not in r.stdout
    assert r.signal_name == "XFSZ"
    assert "1 GB" in r.diagnosis or "1 Go" in r.diagnosis


def test_so_morre_o_grupo_da_resposta(tmp_path, monkeypatch, nucleo, caixa):
    """Another answer, running at the same time, goes to its end."""
    import threading

    monkeypatch.setattr(runner, "LIMITE_PASTA", 20 * MB, raising=False)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    outra = []
    fio = threading.Thread(target=lambda: outra.append(runner.run(
        ["sh", "-c", "sleep 2; echo viva"], cwd=tmp_path / "b",
        jaula=tmp_path / "b", timeout=10)))
    fio.start()
    r = runner.run(["sh", "-c", ENCHE.format(".")], cwd=tmp_path / "a",
                   jaula=tmp_path / "a", timeout=10)
    fio.join()
    assert r.signal_name == "XFSZ"
    assert outra[0].ok and outra[0].stdout == "viva\n"


@com_teto
def test_a_memoria_da_caixa_tem_teto(tmp_path, monkeypatch, nucleo):
    """`/tmp` and `/dev/shm` are full at their size; `/` and `/dev` closed."""
    monkeypatch.setattr(
        jail, "_TETO_PASTAS",
        ("--size", str(4 * MB), "--tmpfs", "/tmp",
         "--size", str(4 * MB), "--tmpfs", "/dev/shm"), raising=False)
    copia = tmp_path / "w"
    copia.mkdir()
    for onde in ("/tmp", "/dev/shm", "", "/dev"):
        r = runner.run(
            ["sh", "-c", f"head -c {8 * MB} /dev/zero > {onde}/x && echo coube;"
             "echo a > aqui; echo b > /dev/null"], cwd=copia, jaula=copia)
        assert "coube" not in r.stdout, onde or "/"
        assert (copia / "aqui").read_text() == "a\n"
    script = tmp_path / "r.sh"
    script.write_text(f"head -c {8 * MB} /dev/zero > /tmp/x && echo coube\n"
                      "echo a > aqui; echo \"$1\"; pwd\n")
    argv, env = jail.build_command(script, copia, ("arg",))
    r = runner.run(argv, cwd=copia, env=env, limpo=True)
    assert r.stdout == f"arg\n{copia}\n"


@com_caixa
def test_a_caixa_deixa_usar_semaforos(tmp_path, nucleo):
    #: The system's: the one running this may be where the box does not look.
    python = shutil.which("python3", path="/usr/bin:/bin")
    if python is None:
        pytest.skip("no python3 in /usr/bin")
    r = runner.run([python, "-c",
                    "import multiprocessing as m; m.Lock(); print('ok')"],
                   cwd=tmp_path, jaula=tmp_path)
    assert r.stdout == "ok\n", r.stderr


@com_caixa
def test_um_bwrap_sem_size_continua_a_correr(tmp_path, monkeypatch, nucleo):
    """An old bwrap refuses the option; the box is then what it was before."""
    velho = tmp_path / "bin"
    velho.mkdir()
    (velho / "bwrap").write_text(
        '#!/bin/sh\nfor a in "$@"; do [ "$a" = --size ] && exit 1; done\n'
        'exec /usr/bin/bwrap "$@"\n')
    (velho / "bwrap").chmod(0o755)
    monkeypatch.setenv("PATH", f"{velho}:{os.environ['PATH']}")
    copia = tmp_path / "w"
    copia.mkdir()
    script = tmp_path / "r.sh"
    script.write_text("echo ola > /tmp/x; cat /tmp/x\n")
    assert not jail._can_cap(str(velho / "bwrap"))
    assert "0.7" in jail.describe()
    argv, env = jail.build_command(script, copia)
    assert "--size" not in argv
    argv = [a.replace("/usr/bin/bwrap", str(velho / "bwrap")) for a in argv]
    env["PATH"] = f"{velho}:{env['PATH']}"
    assert runner.run(argv, cwd=copia, env=env, limpo=True).stdout == "ola\n"
    assert runner.run(["echo", "ola"], cwd=copia,
                      jaula=copia).stdout == "ola\n"


# --- what the person reads -------------------------------------------------


def _shell(resposta: str) -> Report:
    return ShellRunner(ShellExercise(
        id="shell/999", title="t", level=1, statement="s",
        solution="echo fim", cases=(Case(setup=""),))).check(resposta)


@com_caixa
def test_o_shell_diz_que_foi_o_espaco(monkeypatch, nucleo):
    monkeypatch.setattr(runner, "LIMITE_PASTA", 20 * MB, raising=False)
    titulos = [f.title for f in _shell(ENCHE.format(".")).findings]
    assert len(titulos) == 1 and ("espaço" in titulos[0]
                                  or "space" in titulos[0]), titulos


@com_teto
def test_o_shell_diz_que_o_tmp_encheu(nucleo):
    """`/tmp` full does not stop the answer: the reason goes with the failure.

    The real size: 300 MB asked for in two files, and 256 MB fit."""
    achado, = _shell("for i in 1 2; do head -c 150000000 /dev/zero > /tmp/$i "
                     "|| exit 1; done; echo fim").findings
    assert "`/tmp`" in achado.why, achado


@com_caixa
def test_o_python_diz_que_foi_o_espaco(monkeypatch, nucleo):
    monkeypatch.setattr(runner, "LIMITE_PASTA", 20 * MB, raising=False)
    ex = pyex.PyExercise(
        id="py/999", title="t", level=pyex.Level.BASE, statement="s",
        filename="f.py", solution="print('fim')",
        cases=(pyex.PyCase(args=()),))
    fonte = ("import time\nfor i in range(60):\n"
             "    open(f'f{i}', 'wb').write(bytes(1 << 20))\n"
             "time.sleep(3)\nprint('fim')\n")
    titulos = [f.title for f in pyex.PyRunner(ex).check(fonte).findings]
    assert len(titulos) == 1 and ("espaço" in titulos[0]
                                  or "space" in titulos[0]), titulos


def _make(resposta: str, *passos: str) -> Report:
    return MakeRunner(MakeExercise(
        id="make/999", title="t", level=1, statement="s",
        solution="all:\n\t@echo fim\n",
        cases=(MakeCase(steps=passos or ("make",)),))).check(resposta)


@com_caixa
def test_o_make_diz_que_foi_o_espaco(monkeypatch, nucleo):
    monkeypatch.setattr(runner, "LIMITE_PASTA", 20 * MB, raising=False)
    receita = ENCHE.format(".").replace("$", "$$")
    achado, = _make(f"all:\n\t@{receita}\n").findings
    assert "SIGXFSZ" not in achado.why
    assert "espaço" in achado.title or "space" in achado.title, achado
    assert "`/tmp`" in achado.why, achado


#: 4 MB of `/tmp`, so that filling it costs nothing.
TMP_PEQUENO = ("--size", str(4 * MB), "--tmpfs", "/tmp",
               "--size", str(4 * MB), "--tmpfs", "/dev/shm")


@com_teto
def test_o_make_diz_que_o_tmp_encheu(monkeypatch, nucleo):
    monkeypatch.setattr(jail, "_TETO_PASTAS", TMP_PEQUENO)
    achado, = _make(f"all:\n\t@head -c {8 * MB} /dev/zero > /tmp/x\n"
                    ).findings
    assert "`/tmp`" in achado.why, achado
    #: The same message, from who got it right, is not a failure.
    assert _make("all:\n\t@echo No space left on device >&2\n").resolvido


@com_teto
def test_o_c_diz_que_o_tmp_encheu(monkeypatch, nucleo):
    monkeypatch.setattr(jail, "_TETO_PASTAS", TMP_PEQUENO)
    certa = ('#include <stdio.h>\nint main(void)\n{\n'
             '\tputs("fim");\n\treturn (0);\n}\n')
    enche = ('#include <stdio.h>\n#include <string.h>\n'
             'int main(void)\n{\n\tstatic char b[1 << 20];\n\tint i;\n'
             '\tFILE *f = fopen("/tmp/x", "w");\n\n\ti = 0;\n'
             '\twhile (f && i++ < 8)\n'
             '\t\tif (fwrite(b, 1, sizeof(b), f) != sizeof(b))\n'
             '\t\t{\n\t\t\tperror("x");\n\t\t\treturn (0);\n\t\t}\n'
             '\tputs("fim");\n\treturn (0);\n}\n')
    ex = CExercise(id="c/999", title="t", level=1, statement="s",
                   solution=certa, filename="x.c", cases=(CCase(),))
    achado, = CRunner(ex).check(enche).findings
    assert "saída diferente" in achado.title or "differs" in achado.title
    assert "`/tmp`" in achado.why, achado
    #: The same message, from who got it right, is not a failure.
    avisa = certa.replace("\tputs", '\tfputs("No space left on device", '
                          'stderr);\n\tputs', 1)
    assert CRunner(ex).check(avisa).resolvido


# --- the copy ---------------------------------------------------------------


def test_um_fifo_fica_de_fora_da_copia_e_diz_se(tmp_path):
    (tmp_path / "p" / "sub").mkdir(parents=True)
    (tmp_path / "p" / "a.c").write_text("int a;\n")
    os.mkfifo(tmp_path / "p" / "sub" / "cano")
    caixa = sandbox.Sandbox(tmp_path / "p")
    with caixa as copia:
        assert (copia / "a.c").exists() and (copia / "sub").is_dir()
        assert not (copia / "sub" / "cano").exists()
    report = Report("p")
    caixa.explica(report)
    assert [u.what for u in report.unchecked] == ["sub/cano"]


def test_a_copia_tem_teto_e_saem_os_maiores(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, "TETO_COPIA", 3 * MB, raising=False)
    p = tmp_path / "p"
    (p / "maps").mkdir(parents=True)
    (p / "a.c").write_text("int a;\n")
    (p / "maps" / "mapa").write_bytes(bytes(2 * MB))
    with open(p / "buraco", "wb") as f:
        f.truncate(40 * MB)
    caixa = sandbox.Sandbox(p)
    with caixa as copia:
        assert (copia / "a.c").exists()
        assert (copia / "maps" / "mapa").stat().st_size == 2 * MB
        assert not (copia / "buraco").exists()
    report = Report("p")
    caixa.explica(report)
    assert [u.what for u in report.unchecked] == ["buraco"]


def test_um_projeto_com_ficheiros_grandes_e_copiado_inteiro(tmp_path):
    p = tmp_path / "p"
    p.mkdir()
    (p / "textura.xpm").write_bytes(b"x" * (30 * MB))
    caixa = sandbox.Sandbox(p)
    with caixa as copia:
        assert (copia / "textura.xpm").stat().st_size == 30 * MB
    assert caixa.skipped == []


# --- what is read -----------------------------------------------------------


def test_um_python_grande_demais_nao_e_lido_nem_chumba(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "dados.py").write_text("x = [" + "1," * MB + "]\n")
    ctx = pyprojeto.Ctx(subject=None, contrato=None, work=tmp_path,
                        report=Report("p"))
    assert pyprojeto.fase_sintaxe(ctx)
    assert list(ctx.arvores) == ["a.py"]
    assert not ctx.report.student_failures
    assert [u.what for u in ctx.report.unchecked] == ["dados.py"]


def test_uma_lista_enorme_nao_e_analisada():
    assert pyex.syntax_error("x = [" + "1," * MB + "]\n")
    assert pyex.syntax_error("x = 1\n") == ""
