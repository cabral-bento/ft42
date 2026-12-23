"""A Ctrl-C ends the answer that is running, and only a certainty is stated.

The answer of these tests ends by itself in 20 s, whatever happens, and the
`SIGINT` goes only to the process that the test created.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from ft42.core import idioma, jail, pyex, runner  # noqa: E402
from ft42.core.shellex import Case, ShellExercise, ShellRunner  # noqa: E402

AJUDANTE = RAIZ / "rust/ft42-jail/target/release/ft42-jail"

#: 100 lines, one every 0.2 s.
ESCREVE = ("i=0; while [ $i -lt 100 ]; do echo x >> {}; sleep 0.2; "
           "i=$((i+1)); done")

FT42 = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from ft42.core import jail, runner
if sys.argv[3] == "sem bwrap":
    jail.available = lambda: jail.Isolation.REDIRECTED
pasta = Path(sys.argv[2])
runner.run(["sh", "-c", sys.argv[4]], cwd=pasta, jaula=pasta, timeout=25)
"""


def _espera_por(condicao, prazo: float = 10) -> bool:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.05)
    return False


def _parou(ficheiro: Path) -> bool:
    time.sleep(0.5)
    antes = ficheiro.stat().st_size
    time.sleep(1)
    return ficheiro.stat().st_size == antes


@pytest.mark.parametrize("caixa", ["bwrap", "sem bwrap"])
@pytest.mark.parametrize("nucleo", ["python", "rust"])
def test_o_ctrl_c_acaba_com_a_resposta(tmp_path, nucleo, caixa):
    if caixa == "bwrap" and not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    if nucleo == "rust" and not AJUDANTE.is_file():
        pytest.skip("ft42-jail is not built")
    env = {k: v for k, v in os.environ.items()
           if k not in ("FT42_JAIL", "FT42_NO_JAIL")}
    env |= ({"FT42_NO_JAIL": "1"} if nucleo == "python"
            else {"FT42_JAIL": str(AJUDANTE)})
    escrito = tmp_path / "escrito"
    ft42 = subprocess.Popen(
        [sys.executable, "-c", FT42, str(RAIZ / "src"), str(tmp_path), caixa,
         ESCREVE.format("escrito")], env=env, stderr=subprocess.DEVNULL,
        #: What runs in the background inherits Ctrl-C turned off.
        preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    try:
        assert _espera_por(escrito.exists)
        #: The terminal sends the Ctrl-C to the whole group of ft42: whoever
        #: runs the answer cannot be in it, or dies before it is asked.
        filhos = Path(f"/proc/{ft42.pid}/task/{ft42.pid}/children"
                      ).read_text().split()
        assert filhos
        grupos = [os.getpgid(int(f)) for f in filhos]
        ft42.send_signal(signal.SIGINT)
        ft42.wait(timeout=10)
    finally:
        if ft42.poll() is None:
            ft42.kill()
            ft42.wait()
    assert _parou(escrito), "a resposta continua a escrever"
    assert os.getpgid(0) not in grupos


CEDO = """
import os, signal, subprocess
lanca = subprocess.Popen
def cedo(argv, *args, **kwargs):
    processo = lanca(argv, *args, **kwargs)
    if "while" in str(argv):
        while not os.path.exists(os.path.join(sys.argv[2], "escrito")):
            pass
        os.kill(os.getpid(), signal.SIGINT)
    return processo
subprocess.Popen = cedo
"""


@pytest.mark.parametrize("caixa", ["bwrap", "sem bwrap"])
@pytest.mark.parametrize("nucleo", ["python", "rust"])
def test_o_ctrl_c_enquanto_a_resposta_arranca(tmp_path, nucleo, caixa):
    """It runs already, and `Popen` has not said yet which process it is."""
    if caixa == "bwrap" and not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    if nucleo == "rust" and not AJUDANTE.is_file():
        pytest.skip("ft42-jail is not built")
    env = {k: v for k, v in os.environ.items()
           if k not in ("FT42_JAIL", "FT42_NO_JAIL")}
    env |= ({"FT42_NO_JAIL": "1"} if nucleo == "python"
            else {"FT42_JAIL": str(AJUDANTE)})
    antes, corre = FT42.split("runner.run(")
    feito = subprocess.run(
        [sys.executable, "-c", f"{antes}{CEDO}runner.run({corre}",
         str(RAIZ / "src"), str(tmp_path), caixa, ESCREVE.format("escrito")],
        env=env, stderr=subprocess.PIPE, text=True, timeout=15,
        preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    assert "KeyboardInterrupt" in feito.stderr, feito.stderr[-600:]
    assert _parou(tmp_path / "escrito"), "a resposta continua a escrever"


def test_um_supervisor_preso_leva_a_resposta_com_ele(tmp_path, monkeypatch):
    """The safety deadline: the helper hangs, and what it ran does not stay."""
    escrito = tmp_path / "escrito"
    preso = tmp_path / "ft42-jail"
    preso.write_text(f"#!/bin/sh\nsetsid sh -c '{ESCREVE.format(escrito)}' "
                     "> /dev/null 2>&1 &\nwait\n")
    preso.chmod(0o755)
    monkeypatch.setenv("FT42_JAIL", str(preso))
    monkeypatch.delenv("FT42_NO_JAIL", raising=False)
    #: ft42 gives the helper 15 s more than the answer: here, 1 s in all.
    runner.run(["true"], timeout=-14)
    assert escrito.exists()
    assert _parou(escrito), "a resposta continua a escrever"


# --- what is only a guess is said as one -----------------------------------

TALVEZ = {"pt": "Pode ter passado", "en": "It may have gone over",
          "fr": "a peut-être été dépassée"}


@pytest.fixture(params=TALVEZ)
def lingua(request):
    idioma.define(request.param)
    yield request.param
    idioma.define(idioma.OMISSAO)


@pytest.mark.parametrize("resposta", [
    "echo 'No space left on device' >&2; echo outra",
    "echo a > /dev/full; echo outra"])
def test_o_shell_nao_afirma_o_que_nao_sabe(lingua, resposta):
    ex = ShellExercise(id="shell/999", title="t", level=1, statement="s",
                       solution="echo fim", cases=(Case(setup=""),))
    achado = ShellRunner(ex).check(resposta).findings[0]
    assert TALVEZ[lingua] in achado.why
    assert runner.sobre_o_espaco()[0] not in achado.why


def test_o_python_nao_afirma_o_que_nao_sabe(lingua):
    ex = pyex.PyExercise(
        id="py/999", title="t", level=pyex.Level.BASE, statement="s",
        filename="f.py", solution="print('fim')",
        cases=(pyex.PyCase(args=()),))
    achado = pyex.PyRunner(ex).check(
        "raise OSError('No space left on device')\n").findings[0]
    assert TALVEZ[lingua] in achado.why
    assert "OSError" in achado.title + achado.why + achado.evidence
    assert runner.sobre_o_espaco()[0] not in achado.why


def test_sem_queixa_nao_se_fala_de_espaco():
    assert runner.talvez_o_espaco(runner.Result(1, "", "erro")) == ""
    certo = runner.Result(153, "", "File too large", signal_name="XFSZ")
    assert runner.talvez_o_espaco(certo) == ""
