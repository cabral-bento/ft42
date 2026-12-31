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


def vivos(marca: str) -> list[int]:
    """The processes with `marca` in their command, or as their name, that
    still run. The command of one that lost its main thread reads as empty."""
    achados = []
    for pasta in Path("/proc").iterdir():
        if not pasta.name.isdigit():
            continue
        try:
            if (marca.encode() in (pasta / "cmdline").read_bytes()
                or marca.encode() == (pasta / "comm").read_bytes().strip()) \
                    and ((pasta / "stat").read_text().rpartition(
                        ")")[2].split()[0] != "Z"
                        or len(list((pasta / "task").iterdir())) > 1):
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
    #: What it leaves behind has `guarda.FOLGA` to end, and then dies.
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
    "depois do fim, na folga": (
        "(sleep 0.1; echo tarde) & echo cedo", 3, "cedo\ntarde\n", None),
    "depois do fim, e da folga": (
        "(sleep 1; echo tarde) & echo cedo", 3, "cedo\n", None),
    "um so, devagar": (
        "mkfifo f; (read -t 0.1 x <> f; echo tarde) & echo cedo", 3,
        "cedo\ntarde\n", None),
    #: bash does not wait for these, and they are right answers.
    "> >( )": ("echo ola > >(tr a-z A-Z)", 3, "OLA\n", None),
    "exec > >( )": ("exec > >(tr a-z A-Z); echo ola", 3, "OLA\n", None),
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


@pytest.mark.parametrize("texto", ["echo OLA", "echo ola > >(tr a-z A-Z)"])
def test_a_folga_acaba_quando_ja_nao_ha_ninguem(tmp_path, nucleo, caixa,
                                                texto):
    corre(tmp_path, "true")
    tempos = []
    for _ in range(5):
        antes = time.monotonic()
        assert corre(tmp_path, texto).stdout == "OLA\n"
        tempos.append(time.monotonic() - antes)
    assert min(tempos) < 0.2


def test_o_prazo_durante_a_folga_nao_e_da_resposta(tmp_path, nucleo, caixa,
                                                   dura):
    """It ended in time; what it left was still going when the time ran out."""
    feito = corre(tmp_path, f"sleep 0.8; sleep {dura} & echo ola", 1)
    assert (feito.stdout, feito.status, feito.signal_name) == ("ola\n", 0, None)
    assert ninguem(dura)


def test_nada_nosso_aparece_no_que_a_resposta_escreve(tmp_path, nucleo, caixa):
    """A shell says how what it started crashed; the box's is not the answer."""
    assert corre(tmp_path, "kill -SEGV $$").stderr == ""


@pytest.mark.parametrize("sinal", ["HUP", "INT", "QUIT", "PIPE", "ALRM",
                                   "TERM", "USR1", "USR2"])
def test_um_sinal_a_todo_o_grupo_nao_leva_a_caixa(tmp_path, nucleo, dura,
                                                  sinal):
    """An answer that ignores a signal goes on, and so does what is around it."""
    if not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    feito = []
    fio = threading.Thread(target=lambda: feito.append(corre(
        tmp_path, f"echo > pronto; sleep 0.3; echo ola; : {dura}")))
    fio.start()
    while not (tmp_path / "pronto").exists():
        time.sleep(0.01)
    volta = [p for p in vivos(dura) if Path(f"/proc/{p}/cmdline")
             .read_bytes().startswith(b"sh\0/tmp/.ft42\0")]
    assert len(volta) == 1
    os.kill(volta[0], getattr(signal, f"SIG{sinal}"))
    fio.join()
    assert (feito[0].stdout, feito[0].status) == ("ola\n", 0)


def test_procurar_um_processo_pelo_nome_nao_da_com_os_nossos(tmp_path, nucleo):
    """`pgrep -f sleep` is how one is looked for, and what it finds is killed."""
    if not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    guiao = tmp_path / "r.sh"
    guiao.write_text("sleep 5 > /dev/null 2>&1 &\nsleep 0.05\n"
                     "[ \"$(pgrep -f sleep)\" = $! ] && echo so ele\nkill $!\n")
    argv, env = jail.build_command(guiao, tmp_path)
    assert runner.run(argv, env=env, limpo=True).stdout == "so ele\n"


@pytest.mark.parametrize("resposta, verifica", [
    ("echo ola > >(tr a-z A-Z)", "true"),
    ("true", "exec > >(tr a-z A-Z); echo ola"),
    ("echo ola > >(sleep 0.1; tr a-z A-Z)", "true"),
    ("(sleep 1; echo tarde) & echo OLA", "true"),
    ("sleep 9 & echo OLA", "true")])
def test_com_cena_ha_a_mesma_folga(tmp_path, nucleo, resposta, verifica):
    from ft42.core.verifica import corre_com_cena
    if not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    for _ in range(5):
        feito, vistos = corre_com_cena(resposta, "true", (), "", (verifica,),
                                       tmp_path, 3)
        assert feito.stdout + vistos[0].result.stdout == "OLA\n"


def test_o_que_a_cena_pos_a_correr_nao_gasta_a_folga(tmp_path, nucleo):
    from ft42.core.verifica import corre_com_cena
    if not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    tempos = []
    for _ in range(3):
        antes = time.monotonic()
        feito, vistos = corre_com_cena(
            "echo ola", "sleep 9 &", (), "", ("pgrep -c sleep",) * 3,
            tmp_path, 3)
        tempos.append(time.monotonic() - antes)
        assert (feito.stdout, vistos[2].result.stdout) == ("ola\n", "1\n")
    assert min(tempos) < guarda.FOLGA


@pytest.mark.parametrize("codigo", [0, 1, 2, 124, 126, 127, 255])
def test_o_codigo_da_resposta_e_o_dela(tmp_path, nucleo, caixa, codigo):
    """127 is also how the system says that `ft42-jail` does not start."""
    feito = corre(tmp_path, f"echo x >> vezes; exit {codigo}")
    assert (feito.status, feito.signal_name) == (codigo, None)
    assert (tmp_path / "vezes").read_text() == "x\n"


def test_o_codigo_e_o_dela_mesmo_que_deixe_alguem(tmp_path, nucleo, caixa,
                                                  dura):
    feito = corre(tmp_path, f"sleep {dura} & echo ola; exit 3")
    assert (feito.stdout, feito.status) == ("ola\n", 3)
    assert ninguem(dura)


def _compila(pasta: Path, codigo: str) -> str:
    """The name of a program that only this test has."""
    if shutil.which("cc") is None:
        pytest.skip("sem cc")
    nome = f"f{os.getpid()}x{next(_NUMEROS)}"
    (pasta / "p.c").write_text(codigo)
    subprocess.run(["cc", "-pthread", "-o", pasta / nome, pasta / "p.c"],
                   check=True)
    return nome


#: `main` ends and its thread goes on: to the system, a zombie that works.
SEM_MAIN = """
#include <pthread.h>
#include <unistd.h>
static void *t(void *a) { sleep(20); _exit(0); return a; }
int main(void) { pthread_t p; pthread_create(&p, 0, t, 0); pthread_exit(0); }
"""

#: One process at a time, and each one is another, for 8 s.
CADEIA = """
#include <time.h>
#include <unistd.h>
int main(void)
{
    time_t fim = time(0) + 8;
    setsid();
    while (time(0) < fim)
        if (fork()) _exit(0);
    return 0;
}
"""


@pytest.mark.parametrize("como, prazo", [
    ("all:\n\t@./{}\n", 1), ("all:\n\t@setsid ./{} & sleep 0.3\n", 5)])
def test_um_programa_que_perdeu_o_main_tambem_morre(tmp_path, nucleo, caixa,
                                                    como, prazo):
    nome = _compila(tmp_path, SEM_MAIN)
    (tmp_path / "Makefile").write_text(como.format(nome))
    antes = time.monotonic()
    feito = runner.run(["make"], cwd=tmp_path, jaula=tmp_path, timeout=prazo)
    assert time.monotonic() - antes < prazo + 2
    assert ninguem(nome)
    assert feito.timed_out == (prazo == 1)


@pytest.mark.parametrize("canal", ["", "> /dev/null 2>&1"])
def test_uma_cadeia_de_processos_nao_escapa(tmp_path, nucleo, caixa, canal):
    nome = _compila(tmp_path, CADEIA)
    for _ in range(3):
        antes = time.monotonic()
        feito = corre(tmp_path, f"./{nome} {canal} & sleep 0.2; echo ola", 5)
        assert time.monotonic() - antes < 2
        assert feito.stdout == "ola\n"
        time.sleep(0.1)
        assert not any(vivos(nome) for _ in range(20))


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


# --- the guard ends before it says how it went -----------------------------

def _corre_ate_matar_o_guarda(pasta: Path, dura: str) -> object:
    """What `run` gives when the guard gets a SIGKILL half way."""
    saiu = []

    def vai() -> None:
        try:
            saiu.append(corre(pasta, f"echo x >> vezes; exec sleep {dura}"))
        except runner.SemResultado as exc:
            saiu.append(exc)

    fio = threading.Thread(target=vai)
    fio.start()
    while not vivos(dura):
        time.sleep(0.02)
    while not (pasta / "vezes").exists():
        time.sleep(0.02)
    filhos = [f for tarefa in Path("/proc/self/task").iterdir()
              for f in (tarefa / "children").read_text().split()]
    assert len(filhos) == 1
    os.kill(int(filhos[0]), signal.SIGKILL)
    fio.join(8)
    return saiu[0]


def test_morto_o_guarda_morre_a_resposta_e_nao_ha_veredito(
        tmp_path, nucleo, caixa, dura):
    feito = _corre_ate_matar_o_guarda(tmp_path, dura)
    assert isinstance(feito, runner.SemResultado)
    assert ninguem(dura)
    assert (tmp_path / "vezes").read_text() == "x\n"


def test_uma_guarda_que_rebenta_nao_culpa_a_resposta(tmp_path, monkeypatch,
                                                     dura):
    """No `/proc`: what the guard gives is not how the answer ended."""
    monkeypatch.setenv("FT42_NO_JAIL", "1")
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    lista = os.listdir

    def sem_proc(onde="."):
        if str(onde).startswith("/proc"):
            raise FileNotFoundError(onde)
        return lista(onde)

    with monkeypatch.context() as m:
        m.setattr(os, "listdir", sem_proc)
        with pytest.raises(runner.SemResultado):
            corre(tmp_path, f"echo ola; exec sleep {dura}", 3)
    assert ninguem(dura)


LENTA = """
import os, subprocess, sys, threading, time
sys.path.insert(0, sys.argv[1])
from ft42.core import guarda
setsid = os.setsid
os.setsid = lambda: (time.sleep(0.4), setsid())
threading.Timer(0.15, os._exit, (0,)).start()
subprocess.Popen(["sleep", sys.argv[2]], start_new_session=True,
                 preexec_fn=guarda.com_guarda(None))
"""


def test_o_ft42_morto_antes_de_a_resposta_ter_grupo(dura):
    subprocess.run([sys.executable, "-c", LENTA, str(RAIZ / "src"), dura])
    time.sleep(0.6)     # by now it would be running
    assert ninguem(dura)


def test_sem_se_saber_como_acabou_nao_conta_como_tentativa(
        tmp_path, monkeypatch, nucleo):
    from ft42 import app, correcao

    def morre(*_a, **_k):
        raise runner.SemResultado

    monkeypatch.setattr(runner, "run", morre)
    with app.Context(tmp_path / "p.db", lang="pt") as ctx:
        for eid in ("shell/001", next(e for e in ctx.by_id
                                      if e.startswith("make/"))):
            relatorio, _ = correcao.avalia(ctx, ctx.by_id[eid], "pwd", 1)
            assert correcao.por_avaliar(relatorio)
            assert "corrigir" in relatorio.findings[0].title
            assert "ciclo" not in relatorio.findings[0].why
            assert ctx.progress.stats(eid).attempts == 0


def _sem_caixa_sh(monkeypatch, pasta):
    """`git checkout v2.1.0` with ft42 open."""
    monkeypatch.setattr(jail, "__file__", str(pasta / "jail.py"))


def _outra_caixa_sh(monkeypatch, pasta):
    (pasta / "caixa.sh").write_text("")
    _sem_caixa_sh(monkeypatch, pasta)


def _teto_recusado(monkeypatch, _pasta):
    """What the kernel says to more than the hard limit of the machine."""
    monkeypatch.setattr(jail, "_teto_processos",
                        lambda _b: ("prlimit", "--nproc=5:4", "--"))


@pytest.mark.parametrize("estraga", [_sem_caixa_sh, _outra_caixa_sh,
                                     _teto_recusado])
@pytest.mark.parametrize("eid, errada", [
    ("shell/022", "true"),
    ("make/001", "all:\n\ttrue\n"),
    ("python/001", "pass\n"),
    ("exame/018-copia_ficheiro", "int main(void) { return (0); }\n"),
    ("shell/199", "true"),
])
def test_a_caixa_que_nao_abre_nao_da_certo(tmp_path, monkeypatch, nucleo,
                                           eid, errada, estraga):
    """The box did not get to the reference nor to the answer, and two equal
    complaints were taken for a right answer."""
    from ft42 import app, correcao

    if not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    estraga(monkeypatch, tmp_path)
    with app.Context(tmp_path / "p.db", lang="pt") as ctx:
        relatorio, _ = correcao.avalia(ctx, ctx.by_id[eid], errada, 1)
        assert correcao.por_avaliar(relatorio)
        assert "caixa isolada não abriu" in relatorio.findings[0].why
        assert "volta a abrir" in relatorio.findings[0].fix
        assert ctx.progress.stats(eid).attempts == 0


def test_a_marca_da_caixa_nao_chega_a_ninguem(tmp_path, nucleo, caixa):
    """Nor does what the answer writes pass for a box that did not open."""
    for guiao, fim, erros in (("echo ola", 0, ""),
                              ("echo 'bwrap: x' >&2; exit 1", 1, "bwrap: x\n"),
                              ("echo erro >&2; exit 3", 3, "erro\n")):
        feito = corre(tmp_path, guiao)
        assert (feito.status, feito.stderr) == (fim, erros)


def test_o_teto_nao_passa_do_limite_da_maquina(monkeypatch):
    monkeypatch.setattr(jail, "_porque_sem_teto", lambda _b: "")
    for maximo, quer in ((500, 500), (60000, jail._PROCESSOS),
                         (runner.resource.RLIM_INFINITY, jail._PROCESSOS)):
        monkeypatch.setattr(runner.resource, "getrlimit",
                            lambda _q, m=maximo: (m, m))
        assert jail._teto_processos("bwrap") == jail._com_teto(quer)


def test_a_prova_das_referencias_tambem_diz_que_nao_se_avaliou(
        tmp_path, monkeypatch):
    import importlib.util

    from ft42 import app
    onde = importlib.util.spec_from_file_location(
        "prova_referencias", RAIZ / "tools" / "prova_referencias.py")
    prova = importlib.util.module_from_spec(onde)
    onde.loader.exec_module(prova)

    def morre(*_a, **_k):
        raise runner.SemResultado

    monkeypatch.setattr(runner, "run", morre)
    with app.Context(tmp_path / "p.db", lang="en") as ctx:
        monkeypatch.setattr(prova, "_ctx", ctx, raising=False)
        correu, motivo = prova._corrige("shell/001")
    assert not correu and "I could not grade" in motivo


def test_num_projeto_a_fase_fica_por_ver():
    from ft42.core.project import run_phases
    from ft42.core.verdict import Report

    def fase(_ctx):
        raise runner.SemResultado

    report = Report("x")
    run_phases((("build", fase, False),), {}, None, report,
               proof=frozenset({"build"}))
    assert not report.findings and report.inconclusive
    assert "memória" in report.unchecked[0].why


def test_a_resposta_que_se_mata_nao_e_um_ciclo_infinito(tmp_path, nucleo,
                                                        caixa):
    feito = corre(tmp_path, "echo ola; kill -KILL $$")
    assert (feito.stdout, feito.signal_name) == ("ola\n", "KILL")


def test_o_grupo_de_quem_ja_acabou_tambem_conta(monkeypatch, dura):
    """It is what catches a chain: its last number read is already a zombie."""
    lider = subprocess.Popen(["sh", "-c", f"sleep {dura} & :"],
                             start_new_session=True)
    os.waitid(os.P_PID, lider.pid, os.WEXITED | os.WNOWAIT)
    assert vivos(dura)
    monkeypatch.setattr(guarda, "_descendentes", lambda _: [lider.pid])
    guarda._mata_descendentes(os.getpid(), iter([True, False]).__next__)
    lider.wait()
    assert ninguem(dura)


def test_nunca_se_manda_matar_tudo(monkeypatch):
    """`killpg(1)` is `kill(-1)`: every program of this person. Nor ourselves
    (50, in the group 51), nor who started us (40, in the group 41)."""
    pedidos = []
    monkeypatch.setattr(guarda, "os", type("os", (), {
        "kill": lambda *a: pedidos.append(a),
        "killpg": lambda *a: pedidos.append(a),
        "getpid": lambda: 50, "getpgrp": lambda: 51,
        "getppid": lambda: 40, "getpgid": {40: 41}.get}))
    monkeypatch.setattr(guarda, "_descendentes",
                        lambda _: [0, 1, 40, 50, 70])
    for grupo in (0, 1, 41, 51, 60):
        monkeypatch.setattr(guarda, "_estado", lambda _, g=grupo: (g, True))
        guarda._mata_descendentes(60, iter([True, False]).__next__)
    assert pedidos == [(70, signal.SIGKILL)] * 5


def test_um_guarda_parado_nao_segura_ninguem(tmp_path):
    """The one way of reaching it is an old kernel, with no signal fence."""
    nome = _compila(tmp_path, SEM_MAIN)
    guardado = subprocess.Popen(
        ["bash", "-c", f"setsid {tmp_path / nome} & sleep 20"],
        start_new_session=True, preexec_fn=guarda.com_guarda(None))
    while not vivos(nome) or "sleep" in Path(
            f"/proc/{vivos(nome)[0]}/comm").read_text():
        time.sleep(0.02)
    guardado.send_signal(signal.SIGSTOP)
    antes = time.monotonic()
    guarda.acaba(guardado)
    assert time.monotonic() - antes < 2.5
    assert ninguem(nome)


@pytest.mark.parametrize("depois, fim", [("", 0), ("; wait", 128 + 9)])
def test_quem_manda_parar_nao_espera_pela_folga(monkeypatch, dura, depois,
                                                fim):
    """With the answer ended already, and with it still going."""
    monkeypatch.setattr(guarda, "FOLGA", 5)
    with subprocess.Popen(["sh", "-c", f"setsid sleep {dura} & echo{depois}"],
                          stdout=subprocess.PIPE, start_new_session=True,
                          preexec_fn=guarda.com_guarda(None)) as guardado:
        assert guardado.stdout.readline() == b"\n"
        time.sleep(0.2)
        assert guardado.poll() is None and vivos(dura)
        antes = time.monotonic()
        guardado.terminate()
        assert guardado.wait(8) == fim
        assert time.monotonic() - antes < 1
    assert ninguem(dura)


def test_o_ajudante_tambem_nao_espera_pela_folga(tmp_path, dura):
    """The same in Rust, where the time cannot be made longer to see it."""
    if not AJUDANTE.is_file():
        pytest.skip("ft42-jail is not built")
    tempos = []
    for _ in range(5):
        with subprocess.Popen(runner._para_o_helper(
                AJUDANTE, ["sh", "-c", f"sleep {dura} & echo > pronto"],
                tmp_path, 9, None, False, str(tmp_path / "out"),
                str(tmp_path / "err")),
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                start_new_session=True) as p:
            while not (tmp_path / "pronto").exists():
                time.sleep(0.001)
            time.sleep(0.04)    # the answer ended, and what it left did not
            assert p.poll() is None
            antes = time.monotonic()
            p.terminate()
            p.wait(8)
            tempos.append(time.monotonic() - antes)
        (tmp_path / "pronto").unlink()
    assert min(tempos) < 0.1
    assert ninguem(dura)


def test_parar_o_ajudante_antes_de_ele_comecar(tmp_path, dura):
    """There is no answer to kill yet: it has to be told."""
    guarda._prctl()     # loaded before, or it would have started by then
    if not AJUDANTE.is_file():
        pytest.skip("ft42-jail is not built")
    p = subprocess.Popen(runner._para_o_helper(
        AJUDANTE, ["sleep", dura], None, 9, None, False,
        str(tmp_path / "out"), str(tmp_path / "err")),
        stdin=subprocess.PIPE, start_new_session=True)
    antes = time.monotonic()
    guarda.acaba(p)
    p.stdin.close()
    assert time.monotonic() - antes < 0.8
    assert ninguem(dura)


def test_um_canal_preso_nao_atrasa_o_veredito(tmp_path, monkeypatch):
    """What the guard could not kill (`sudo`) still has the channel open."""
    monkeypatch.setenv("FT42_NO_JAIL", "1")
    monkeypatch.setattr(jail, "available", lambda: jail.Isolation.REDIRECTED)
    monkeypatch.setattr(guarda, "_mata_descendentes", lambda *_: None)
    antes = time.monotonic()
    feito = corre(tmp_path, "setsid sleep 4 & sleep 0.1; echo ola")
    assert time.monotonic() - antes < 2
    assert feito.stdout == "ola\n"


# --- a native helper that fails --------------------------------------------

@pytest.mark.parametrize("fim, sabe_se", [
    ("exit 127", True),         # did not start: the answer runs in Python
    ("$@; kill -9 $$", False),  # it ran it, and died: it is not run again
    ("$@; echo '{\"exit\": '", False),
    ("$@; echo '{\"exit\": null, \"signal\": null}'", False),
    ("$@; echo '[]'", False),
])
def test_com_o_ajudante_estragado_corre_uma_vez(tmp_path, monkeypatch, fim,
                                                sabe_se):
    falso = tmp_path / "ft42-jail"
    falso.write_text("#!/bin/bash\nwhile [ \"$1\" != -- ]; do shift; done\n"
                     f"shift\n{fim}\n".replace("$@", '"$@"'))
    falso.chmod(0o755)
    monkeypatch.setenv("FT42_JAIL", str(falso))
    monkeypatch.delenv("FT42_NO_JAIL", raising=False)
    onde = tmp_path / "vezes"
    pedido = ["bash", "-c", f"echo x >> {onde}"]
    if sabe_se:
        assert runner.run(pedido, timeout=5).ok
    else:
        with pytest.raises(runner.SemResultado):
            runner.run(pedido, timeout=5)
    assert onde.read_text() == "x\n"


def test_um_ajudante_de_outra_versao_nao_se_diz_que_vigia(tmp_path,
                                                          monkeypatch):
    if not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    velho = tmp_path / "ft42-jail"
    velho.write_text("#!/bin/sh\nexit 2\n")
    velho.chmod(0o755)
    monkeypatch.setenv("FT42_JAIL", str(velho))
    monkeypatch.delenv("FT42_NO_JAIL", raising=False)
    dito = jail.describe()
    assert "outra versão" in dito and "supervisionada" not in dito
    if AJUDANTE.is_file():
        monkeypatch.setenv("FT42_JAIL", str(AJUDANTE))
        dito = jail.describe()
        assert "outra versão" not in dito and "supervisionada" in dito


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


SAIDA = """
import sys, time
sys.path.insert(0, sys.argv[1])
from ft42 import cli
with cli.fecha_com_ordem():
    try:
        print("pronto", flush=True)
        time.sleep(float(sys.argv[2]))
        print("inteiro", flush=True)
    finally:
        if len(sys.argv) > 3:
            time.sleep(20)
"""


def _avisado(*args: str, antes=signal.SIG_DFL) -> tuple[int, str]:
    """A `SIGHUP` in the middle of `SAIDA`: its code, and what it still said."""
    p = subprocess.Popen(
        [sys.executable, "-c", SAIDA, str(RAIZ / "src"), *args],
        stdout=subprocess.PIPE, text=True,
        preexec_fn=lambda: signal.signal(signal.SIGHUP, antes))
    assert p.stdout.readline() == "pronto\n"
    p.send_signal(signal.SIGHUP)
    try:
        return p.wait(8), p.stdout.read()
    finally:
        p.kill()
        p.wait()
        p.stdout.close()


def test_o_nohup_e_respeitado():
    assert _avisado("0.5", antes=signal.SIG_IGN) == (0, "inteiro\n")
    assert _avisado("20") == (128 + signal.SIGHUP, "")


def test_arrumar_nao_prende_quem_fecha():
    assert _avisado("20", "preso") == (-signal.SIGALRM, "")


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
    return 40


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


def _bwrap(pasta: Path, corpo: str) -> str:
    falso = pasta / "bwrap"
    falso.write_text("#!/bin/bash\nwhile [ $# -gt 0 ] && [ \"$1\" != prlimit ] "
                     f"&& [ \"$1\" != sh ]; do shift; done\n{corpo}\n")
    falso.chmod(0o755)
    return str(falso)


def test_onde_a_conta_e_de_todos_nao_se_poe_teto(tmp_path):
    """A `bwrap` that makes no user namespace: the count is of the person."""
    if os.getuid() == 0:
        pytest.skip("nothing is counted for root")
    falso = _bwrap(tmp_path, '"$@"')
    assert jail._porque_sem_teto(falso) == "todos"
    assert jail._teto_processos(falso) == ()


def test_uma_sonda_que_falhou_de_passagem_nao_fica(tmp_path):
    """A full machine: nothing starts, and a moment later it does."""
    falso = _bwrap(tmp_path, "exit 1")
    assert jail._porque_sem_teto(falso) == "agora"
    _bwrap(tmp_path, "exit 0")
    assert jail._teto_processos(falso)


def test_diz_se_porque_nao_ha_teto(monkeypatch):
    if not jail.available().is_real:
        pytest.skip("bwrap não isola aqui")
    onde = shutil.which
    monkeypatch.setattr(jail, "_SEM_TETO", {})
    monkeypatch.setattr(shutil, "which", lambda nome, **k: None
                        if nome == "prlimit" else onde(nome, **k))
    assert "falta o programa `prlimit`" in jail.describe()


def test_quem_nao_descende_nao_e_tocado(dura):
    outro = subprocess.Popen(["sleep", dura], start_new_session=True)
    try:
        lider = subprocess.Popen(["sh", "-c", f"sleep {dura} & wait"],
                                 start_new_session=True,
                                 preexec_fn=guarda.com_guarda(None))
        while len(vivos(dura)) < 3:
            time.sleep(0.02)
        guarda.acaba(lider)
        assert vivos(dura) == [outro.pid]
    finally:
        outro.kill()
        outro.wait()
