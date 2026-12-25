"""Nothing of an answer outlives its verdict, nor ft42.

One table, run through what does it in Python (`core/guarda.py`) and what does
it in Rust (`ft42-jail`), with the box and without it. Every process of these
tests ends by itself in 30 s, and is told apart by a duration only it has.
"""

from __future__ import annotations

import itertools
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from ft42 import cli  # noqa: E402
from ft42.core import guarda, jail, runner  # noqa: E402
from nucleo import AJUDANTE  # noqa: E402
from terminal24 import Sessao, ft42  # noqa: E402

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"),
                                reason="Linux only")

_NUMEROS = itertools.count(1)


@pytest.fixture()
def dura() -> str:
    """About 29 seconds, in a way that no other process says."""
    return f"29.{os.getpid()}{next(_NUMEROS):04d}"


def vivos(dura: str) -> list[int]:
    """The processes with `dura` in their command that still run."""
    achados = []
    for pasta in Path("/proc").iterdir():
        if not pasta.name.isdigit():
            continue
        try:
            if dura.encode() in (pasta / "cmdline").read_bytes() \
                    and (pasta / "stat").read_text().rpartition(
                        ")")[2].split()[0] != "Z":
                achados.append(int(pasta.name))
        except OSError:
            pass
    return [p for p in achados if p != os.getpid()]


def ninguem(dura: str, prazo: float = 1) -> bool:
    fim = time.monotonic() + prazo
    while vivos(dura):
        if time.monotonic() > fim:
            return False
        time.sleep(0.02)
    return True


@pytest.fixture(params=["python", "rust"])
def nucleo(request, monkeypatch) -> dict[str, str]:
    monkeypatch.delenv("FT42_JAIL", raising=False)
    monkeypatch.delenv("FT42_NO_JAIL", raising=False)
    if request.param == "rust" and not AJUDANTE.is_file():
        pytest.skip("ft42-jail is not built")
    env = ({"FT42_NO_JAIL": "1"} if request.param == "python"
           else {"FT42_JAIL": str(AJUDANTE)})
    for nome, valor in env.items():
        monkeypatch.setenv(nome, valor)
    return env


@pytest.fixture(params=["bwrap", "sem bwrap"])
def caixa(request, monkeypatch) -> bool:
    if request.param == "sem bwrap":
        monkeypatch.setattr(jail, "available",
                            lambda: jail.Isolation.REDIRECTED)
    elif not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    return request.param == "bwrap"


def corre(pasta: Path, texto: str, prazo: float = 10) -> runner.Result:
    return runner.run(["bash", "-c", texto], cwd=pasta, jaula=pasta,
                      timeout=prazo)


def test_o_binario_e_o_deste_codigo():
    """An older one refuses what ft42 asks of it, and Python takes over: all of
    this file would pass without the Rust having run once."""
    if not AJUDANTE.is_file():
        pytest.skip("ft42-jail is not built")
    dito = subprocess.run(
        [AJUDANTE, "--parent", str(os.getpid()), "--fence", "--timeout-ms",
         "5000", "--max-output", "10", "--stdout-file", "/dev/null",
         "--stderr-file", "/dev/null", "--", "true"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True)
    assert dito.returncode == 0, f"build ft42-jail again: {dito.stderr}"
    assert json.loads(dito.stdout)["exit"] == 0


#: (the answer, its deadline, what it writes, how it ends). `{}` is `dura`.
TABELA = {
    #: What it leaves behind dies with it, and nobody waits for it.
    "em fundo": ("sleep {} & echo ola", 3, "ola\n", None),
    "em fundo, sem canal": (
        "sleep {} > /dev/null 2>&1 & echo ola", 3, "ola\n", None),
    "setsid": ("setsid sleep {} & sleep 0.2; echo ola", 3, "ola\n", None),
    "duplo fork": (
        "(setsid sh -c 'sleep {} & sleep {}' &); sleep 0.2; echo ola", 3,
        "ola\n", None),
    "muitos, ainda a nascer": (
        "g() {{ [ $1 = 0 ] || {{ g $(($1-1)) & g $(($1-1)) & }}; sleep {}; }}; "
        "export -f g; setsid bash -c 'g 5' & sleep 0.1; echo ola", 3,
        "ola\n", None),
    "depois do fim": ("(sleep 0.5; echo tarde) & echo cedo", 3, "cedo\n", None),
    #: The deadline, whatever the answer does with the signals.
    "prazo": ("echo ola; setsid sleep {} & sleep {}", 1, "ola\n", "TIMEOUT"),
    "surda": ("trap '' TERM HUP INT; echo ola; while :; do sleep 0.1; done",
              1, "ola\n", "TIMEOUT"),
    #: What passed before still does.
    "espera por eles": (
        "for i in 1 2 3; do (sleep 0.$i; echo $i) & done; wait", 5,
        "1\n2\n3\n", None),
    "acaba antes": ("(echo a; echo b) & sleep 0.3; echo c", 5,
                    "a\nb\nc\n", None),
    "pipes": ("seq 100000 | sort -n | tail -n 1", 5, "100000\n", None),
    "muito escrito": ("head -c 3000000 /dev/zero | tr '\\0' a & wait", 5,
                      "a" * 3000000, None),
    "o seu sinal": ("sleep {} & kill $!; wait $!; echo $?", 5, "143\n", None),
    "segfault": ("echo ola; kill -SEGV $$", 5, "ola\n", "SEGV"),
}


@pytest.mark.parametrize("caso", TABELA)
def test_a_tabela(tmp_path, nucleo, caixa, dura, caso):
    texto, prazo, escreve, sinal = TABELA[caso]
    if "{}" in texto or "{{" in texto:
        texto = texto.format(*[dura] * texto.count("{}"))
    antes = time.monotonic()
    feito = corre(tmp_path, "echo x >> vezes\n" + texto, prazo)
    demorou = time.monotonic() - antes
    assert ninguem(dura), "ficou a correr depois do veredito"
    assert demorou < prazo + 2
    assert (feito.stdout, feito.signal_name) == (escreve, sinal)
    assert (tmp_path / "vezes").read_text() == "x\n"


@pytest.mark.parametrize("codigo", [0, 1, 2, 124, 126, 127, 255])
def test_o_codigo_da_resposta_e_o_dela(tmp_path, nucleo, caixa, codigo):
    """127 is also how the system says that `ft42-jail` does not start."""
    feito = corre(tmp_path, f"echo x >> vezes; exit {codigo}")
    assert (feito.status, feito.signal_name) == (codigo, None)
    assert (tmp_path / "vezes").read_text() == "x\n"


def _kernel() -> tuple[int, ...]:
    return tuple(map(int, os.uname().release.split("-")[0].split(".")[:2]))


@pytest.mark.skipif(_kernel() < (6, 12), reason="no signal fence here")
@pytest.mark.parametrize("sinal", ["KILL", "STOP", "TERM"])
def test_a_resposta_nao_para_quem_a_guarda(tmp_path, nucleo, dura, sinal,
                                           monkeypatch):
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    feito = corre(tmp_path, f"kill -{sinal} $PPID; setsid sleep {dura} & "
                            "sleep 0.2; echo ola", 3)
    assert ninguem(dura)
    assert (feito.stdout, feito.status) == ("ola\n", 0)


# --- a native helper that fails --------------------------------------------

@pytest.mark.parametrize("fim, vezes", [
    ("exit 127", "x\n"),        # did not start: the answer runs in Python
    ("$@; kill -9 $$", "x\n"),  # it ran it, and died: it is not run again
])
def test_com_o_ajudante_estragado_corre_uma_vez(tmp_path, monkeypatch, fim,
                                                vezes):
    falso = tmp_path / "ft42-jail"
    falso.write_text("#!/bin/bash\nwhile [ \"$1\" != -- ]; do shift; done\n"
                     f"shift\n{fim}\n".replace("$@", '"$@"'))
    falso.chmod(0o755)
    monkeypatch.setenv("FT42_JAIL", str(falso))
    monkeypatch.delenv("FT42_NO_JAIL", raising=False)
    onde = tmp_path / "vezes"
    runner.run(["bash", "-c", f"echo x >> {onde}"], timeout=5)
    assert onde.read_text() == vezes


# --- the terminal closes ---------------------------------------------------

@pytest.mark.parametrize("como", ["janela", "HUP", "TERM", "KILL"])
def test_fechar_o_terminal_para_tudo(tmp_path, nucleo, caixa, dura, como):
    """The real ft42, on a real terminal, with an answer half way."""
    extra = dict(nucleo)
    if not caixa:
        falso = tmp_path / "bin" / "bwrap"     # one that cannot isolate
        falso.parent.mkdir()
        falso.write_text("#!/bin/sh\nexit 1\n")
        falso.chmod(0o755)
        extra["PATH"] = f"{falso.parent}:{os.environ['PATH']}"
    trabalho = tmp_path / "tmp"
    trabalho.mkdir()
    extra["TMPDIR"] = str(trabalho)
    casa = tmp_path / "casa"
    (casa / ".ft42").mkdir(parents=True)
    (casa / ".ft42" / "lang").write_text("pt\n")
    s = ft42("shell", "5", home=casa, extra=extra)
    try:
        assert s.le()
        s.envia(f"setsid sleep {dura} & sleep {dura}\r")
        fim = time.monotonic() + 15
        while len(vivos(dura)) < 2 and time.monotonic() < fim:
            time.sleep(0.05)
        assert len(vivos(dura)) >= 2, "a resposta não chegou a correr"
        if como == "janela":
            fechou = s.fecha()
        else:
            os.kill(s.pid, getattr(signal, f"SIG{como}"))
        assert ninguem(dura), "ficou a correr com o ft42 fechado"
        if como == "janela":
            assert fechou != -signal.SIGKILL, "o ft42 não saiu sozinho"
            assert not list(trabalho.iterdir()), "deixou pastas para trás"
    finally:
        s.fecha()


def test_depois_do_ft42_o_sinal_volta_a_ser_o_que_era(capsys):
    """Whoever calls `main` from Python keeps what it had."""
    antes = [signal.getsignal(s) for s in (signal.SIGHUP, signal.SIGTERM)]
    cli.main(["--version"])
    assert [signal.getsignal(s)
            for s in (signal.SIGHUP, signal.SIGTERM)] == antes


def test_fechar_a_janela_deixa_o_editor_guardar(tmp_path):
    """ft42 leaves in order, and that does not mean killing `vim` half way."""
    editor = tmp_path / "editor"
    editor.write_text("#!/bin/bash\ntrap 'sleep 0.4; echo a > guardado; exit' "
                      "HUP\necho pronto\nfor i in {1..200}; do sleep 0.1; "
                      "done\n")
    editor.chmod(0o755)
    programa = (
        f"import sys; sys.path.insert(0, {str(RAIZ / 'src')!r})\n"
        "from pathlib import Path\n"
        "from ft42 import cli\nfrom ft42.ui import terminal\n"
        "with cli.fecha_com_ordem():\n"
        f"    terminal.edita([{str(editor)!r}], Path({str(tmp_path / 'x')!r}), '')")
    with Sessao(sys.executable, "-c", programa) as s:
        assert s.le(lambda vt: vt.onde("pronto"))
        s.fecha()
    fim = time.monotonic() + 3
    while not (tmp_path / "guardado").exists() and time.monotonic() < fim:
        time.sleep(0.05)
    assert (tmp_path / "guardado").exists()


# --- a cap on the processes, where it counts only the box ------------------

def _com_teto() -> bool:
    return jail.available().is_real and bool(
        jail._teto_processos(shutil.which("bwrap")))


@pytest.fixture()
def teto_baixo(monkeypatch):
    if not _com_teto():
        pytest.skip("the kernel counts the processes of the whole user")
    monkeypatch.setattr(jail, "_PROCESSOS", 40)
    jail._teto_processos.cache_clear()
    yield 40
    jail._teto_processos.cache_clear()


def test_os_processos_da_caixa_tem_teto(tmp_path, nucleo, teto_baixo, dura):
    texto = (f"for i in $(seq 80); do sleep {dura} & done 2> /dev/null; "
             "echo nunca")
    feito = {}
    fio = threading.Thread(target=lambda: feito.update(
        r=corre(tmp_path, texto, 2)))
    fio.start()
    mais = 0
    while fio.is_alive():
        mais = max(mais, len(vivos(dura)))
        time.sleep(0.05)
    fio.join()
    assert 20 < mais <= teto_baixo + 5      # the box itself, outside of it
    assert ninguem(dura)


def test_sem_caixa_nao_ha_teto(tmp_path, nucleo, monkeypatch):
    """There the kernel would count every process of the person."""
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    aqui = subprocess.run(["bash", "-c", "ulimit -u"], capture_output=True,
                          text=True).stdout
    assert corre(tmp_path, "ulimit -u").stdout == aqui


def test_onde_a_conta_e_de_todos_nao_se_poe_teto(tmp_path):
    """A `bwrap` that makes no user namespace: the count is of the person."""
    falso = tmp_path / "bwrap"
    falso.write_text("#!/bin/bash\nwhile [ $# -gt 0 ] && [ \"$1\" != prlimit ]; "
                     "do shift; done\n\"$@\"\n")
    falso.chmod(0o755)
    if os.getuid() == 0:
        pytest.skip("nothing is counted for root")
    assert jail._teto_processos(str(falso)) == ()


def test_quem_nao_descende_nao_e_tocado(dura):
    outro = subprocess.Popen(["sleep", dura], start_new_session=True)
    try:
        lider = subprocess.Popen(["sh", "-c", f"sleep {dura} & wait"],
                                 start_new_session=True)
        time.sleep(0.2)
        guarda.acaba(lider.pid)
        lider.wait()
        assert vivos(dura) == [outro.pid]
    finally:
        outro.kill()
        outro.wait()
