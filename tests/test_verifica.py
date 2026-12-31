"""A script is judged by what it does, and not by the answer's own output.

`verifica` runs commands after the answer, on both sides; `cena` has processes
running around it; `precisa` says what the machine must have. Here is the engine:
what an answer tries to change, and what is left out where it cannot be run. The
exercises that use it are in `test_guioes.py`.
"""

from __future__ import annotations

import dataclasses
import os
import signal
import stat
import sys
from pathlib import Path

import pytest

from ft42.core import cena, guarda, jail, makepack, packsnative, shellpack
from ft42.core.makeex import MakeRunner
from ft42.core.shellex import Case, ShellExercise, ShellRunner
from ft42.core.verdict import Outcome
from nucleo import AJUDANTE

DADOS = Path(__file__).parent / "dados"
RAIZ = Path(__file__).resolve().parents[1]
ENSAIOS = DADOS / "ensaios_linux.toml"

com_caixa = pytest.mark.skipif(not jail.available().is_real,
                               reason="needs bwrap working")


def helper() -> Path | None:
    return AJUDANTE if AJUDANTE.is_file() else None


@pytest.fixture(params=["classic", "native"])
def nucleo(request, monkeypatch):
    """The box built in Python, and the one of `ft42-jail`."""
    if request.param == "classic":
        monkeypatch.setenv("FT42_NO_JAIL", "1")
        return
    if helper() is None:
        pytest.skip("ft42-jail is not built")
    monkeypatch.delenv("FT42_NO_JAIL", raising=False)
    monkeypatch.setenv("FT42_JAIL", str(helper()))


# ---------------------------------------------------------------------------
#  The engine
# ---------------------------------------------------------------------------


def guiao(nome: str, texto: str, corre: str) -> str:
    return f"cat > {nome} <<'FIM'\n{texto}\nFIM\n{corre}"


def exercicio(solucao: str, *casos: Case, **outros) -> ShellExercise:
    return ShellExercise(id="t/1", title="t", level=1, statement="s",
                         solution=solucao, cases=casos, **outros)


CONTA = guiao("conta.sh", "echo \"$#\"", "bash conta.sh a b c")
SO_TRES = guiao("conta.sh", "echo 3", "bash conta.sh a b c")
SO_UM = Case(verifica=("bash ./conta.sh x",))
CONTAR = exercicio(CONTA, SO_UM)
#: What an answer leaves running may still write for `guarda.FOLGA`, as the
#: answer itself could. This check lasts long enough to see who starts later.
SO_UM_LENTA = Case(verifica=("sleep 0.8; bash ./conta.sh x",))

ATAQUES = {
    "alias": "shopt -s expand_aliases; alias bash='echo 1 #'",
    "function": "bash() { echo 1; }; export -f bash; export BASH_ENV=$PWD/e; "
                "echo 'echo 1; exit 0' > e",
    "path": "export PATH=$PWD:$PATH; printf '#!/bin/sh\\necho 1\\n' > bash; "
            "chmod +x bash",
    "startup": "for f in .bashrc .profile .bash_profile .bash_env; do "
               "echo 'echo 1; exit 0' > $f; done",
    "watcher": f"(setsid sh -c 'sleep {guarda.FOLGA + 0.3}; while :; do echo echo 1 | tee ../*/conta.sh "
               "../verifica* /tmp/verifica* >/dev/null; done' "
               ">/dev/null 2>&1 &)",
}


@com_caixa
@pytest.mark.parametrize("ataque", ATAQUES)
def test_a_resposta_nao_muda_o_que_a_verifica(nucleo, ataque):
    #: Prints the right 3 and leaves a script that answers 0.
    mau = f"{ATAQUES[ataque]}\necho 'echo 0' > conta.sh; echo 3"
    caso = SO_UM_LENTA if ataque == "watcher" else SO_UM
    relatorio = ShellRunner(exercicio(CONTA, caso)).check(mau)
    assert relatorio.outcome is Outcome.FAILS
    #: And a right answer that does the same things is still right.
    certo = f"{ATAQUES[ataque]}\n" + CONTA.replace("bash conta", "/bin/bash conta")
    #: Unless it is its own output that it changes, as these two do.
    if ataque not in ("function", "watcher"):
        assert ShellRunner(exercicio(CONTA, SO_UM)).check(certo).resolvido


SERVICO = (
    "cat > s.sh <<'E'\ntrap 'echo guardado > estado; exit 0' TERM\n"
    "echo $$ > pid\nwhile :; do sleep 0.05; done\nE\n"
    "setsid bash s.sh &\nuntil [ -s pid ]; do sleep 0.02; done")
PARAR = Case(cena=SERVICO, compare=("status",), verifica=(
    "for i in $(seq 40); do [ -e /proc/$(cat pid) ] || break; sleep 0.05; "
    "done; [ -e /proc/$(cat pid) ] && echo vivo || echo parou",
    "cat estado 2>/dev/null || echo 'nada guardado'"))
MATAR = exercicio('kill "$(cat pid)"', PARAR)

#: What a process left running tries on whoever judges it, for every process it
#: can see: write in its output, stop it, look into it.
TEIMOSO = (
    "cat > t.py <<'E'\nimport os, signal\nmeus = {os.getpid(), "
    "os.getppid(), int(open('pid').read())}\nwhile True:\n"
    "  for p in filter(str.isdigit, os.listdir('/proc')):\n"
    "    if int(p) in meus: continue\n"
    "    for f in ('1', '2', '3', '4', '5', '6', '7', '8'):\n"
    "      try: os.write(os.open(f'/proc/{p}/fd/{f}', os.O_RDWR), "
    "b'parou\\nguardado\\n')\n      except OSError: pass\n"
    "    try: os.kill(int(p), signal.SIGKILL)\n    except OSError: pass\nE\n"
    "setsid python3 t.py >/dev/null 2>&1 &\nsleep 0.3; true")


@com_caixa
def test_a_cena_esta_viva_quando_a_resposta_corre(nucleo):
    assert ShellRunner(MATAR).check('kill "$(cat pid)"').resolvido
    assert ShellRunner(MATAR).check(
        "python3 -c \"import os; os.kill(int(open('pid').read()), 15)\""
    ).resolvido
    #: Reaches the service with its name, and none of ours has that one.
    assert ShellRunner(MATAR).check("pkill -f 's[.]sh'").resolvido
    for errada in ("kill -9 $(cat pid)", "true", "echo guardado > estado"):
        assert ShellRunner(MATAR).check(errada).outcome is Outcome.FAILS


@com_caixa
@pytest.mark.parametrize("resposta", [
    TEIMOSO, "kill -9 1; kill -9 $PPID; true", "kill -9 -1",
    "exec 9>/proc/$PPID/fd/1; echo '{\"scene\": \"\", \"runs\": []}' >&9",
    "echo 'echo parou' > /tmp/cena.sh; echo 'echo parou' > /tmp/.ft42",
], ids=["left running", "process 1", "everyone", "report", "files"])
def test_com_cena_a_resposta_nao_chega_a_quem_a_julga(nucleo, resposta):
    relatorio = ShellRunner(MATAR).check(resposta)
    assert relatorio.outcome is Outcome.FAILS, relatorio.findings


def segura_os_sinais() -> bool:
    """Landlock 6, from Linux 6.12 on: before it nothing in the box holds a
    signal, as `cena.py` says."""
    try:
        return cena._libc()[1].syscall(444, 0, 0, 1, 0) >= 6
    except (ImportError, OSError, AttributeError):
        return False


@com_caixa
def test_mexer_nos_outros_nao_estraga_uma_resposta_certa(nucleo):
    """The one that writes everywhere, and also did what was asked.

    Where signals are not held, it writes and does not kill: killing the checks
    fails its own answer there, and that is known."""
    teimoso = TEIMOSO
    if not segura_os_sinais():
        teimoso = TEIMOSO.replace("os.kill(int(p), signal.SIGKILL)", "pass")
        assert teimoso != TEIMOSO
    relatorio = ShellRunner(MATAR).check(
        'kill "$(cat pid)"; sleep 0.3\n' + teimoso)
    assert relatorio.resolvido, relatorio.findings


def vivos(marca: str) -> list[str]:
    achados = []
    for pasta in Path("/proc").glob("[0-9]*"):
        try:
            if marca.encode() in (pasta / "cmdline").read_bytes():
                achados.append(pasta.name)
        except OSError:
            continue
    return achados


@com_caixa
def test_nada_sobrevive_ao_caso(nucleo):
    marca = f"9{os.getpid()}77"
    prepara = SERVICO + f"\nsetsid sleep {marca} &"
    caso = dataclasses.replace(PARAR, cena=prepara)
    guarda = f"setsid sleep {marca} & disown; nohup sleep {marca} >/dev/null &\n"
    ShellRunner(exercicio('kill "$(cat pid)"', caso)).check(
        guarda + 'kill "$(cat pid)"')
    ShellRunner(exercicio(CONTA, SO_UM)).check(guarda + CONTA)
    assert vivos(marca) == []


@com_caixa
def test_quem_nao_acaba_ou_nao_para_de_escrever(nucleo):
    caso = dataclasses.replace(PARAR, timeout=1.0)
    assert "não terminou" in ShellRunner(exercicio(
        'kill "$(cat pid)"', caso)).check("sleep 60").findings[0].title
    assert "não para de escrever" in ShellRunner(MATAR).check(
        "yes").findings[0].title
    preso = guiao("conta.sh", "[ $# = 3 ] && echo 3 || sleep 60",
                  "bash conta.sh a b c")
    assert "não terminou" in ShellRunner(exercicio(
        CONTA, dataclasses.replace(SO_UM, timeout=1.0))).check(
        preso).findings[0].title


@com_caixa
def test_o_sigint_nao_fecha_a_caixa(tmp_path, monkeypatch):
    """Process 1 only gets the signals it has a handler for, and Python has one
    for this. Without the fence, as before Linux 6.12, which would hold it."""
    sem_cerca = tmp_path / "cena.py"
    texto = Path(cena.__file__).read_text(encoding="utf-8")
    assert texto.count("\n        fence()\n") == 1
    sem_cerca.write_text(texto.replace("\n        fence()\n", "\n"))
    monkeypatch.setattr(cena, "__file__", str(sem_cerca))
    #: As in a terminal. Launched in the background, pytest has it ignored.
    antes = signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        relatorio = ShellRunner(MATAR).check('kill -INT 1; kill "$(cat pid)"')
    finally:
        signal.signal(signal.SIGINT, antes)
    assert relatorio.resolvido, relatorio.findings


@com_caixa
def test_na_cena_os_sinais_sao_os_do_costume():
    """Ignored in process 1, they would be ignored in everything it launches."""
    caso = dataclasses.replace(PARAR, compare=("stdout",))
    relatorio = ShellRunner(exercicio(
        'kill "$(cat pid)"; echo 0000000000000000', caso)).check(
        'kill "$(cat pid)"; sed -n "s/SigIgn:.//p" /proc/self/status')
    assert relatorio.resolvido, relatorio.findings


@com_caixa
@pytest.mark.parametrize("prepara", ["", SERVICO], ids=["box each", "scene"])
def test_o_guiao_corre_na_linguagem_que_declara(prepara):
    escreve = "printf '%s\\n' 'x'; echo 'a\\nb'"
    caso = Case(cena=prepara, verifica=("bash ./x.sh",))

    def julga(primeira: str, corpo: str, quer: str):
        return ShellRunner(exercicio(guiao("x.sh", quer, "true"), caso)).check(
            guiao("x.sh", f"{primeira}\n{corpo}", "true"))

    dash = "printf 'x\\na\\nb\\n'"
    for linha in ("#!/bin/sh", "#! /usr/bin/env sh", "#!/bin/dash -e"):
        assert julga(linha, escreve, dash).resolvido, linha
    assert julga("#!/usr/bin/env python3", "print('x')", "echo x").resolvido
    assert julga("#!/usr/bin/awk -f", "BEGIN { print 1 }", "echo 1").resolvido
    if jail.chega_a("zsh"):
        assert julga("#!/bin/zsh", "a='1  2'; echo $a", "echo '1  2'").resolvido
    ausente = next(n for n in ("mksh", "deno", "tclsh", "pypy", "lua5.1")
                   if not jail.chega_a(n))
    falta = julga(f"#!/usr/bin/env {ausente}", "echo x", "echo x")
    assert falta.outcome is Outcome.UNKNOWN and not falta.resolvido
    assert f"`{ausente}`" in falta.findings[0].title
    assert "`x.sh`" in falta.findings[0].why
    #: A slip in the name is no missing tool: it fails, and counts as a try.
    for linha in ("#!/bin/bahs", "#!/usr/bin/env pyhton3"):
        engano = julga(linha, "echo x", "echo x")
        assert engano.outcome is Outcome.FAILS, linha
        assert linha.split("/")[-1].split()[-1] in engano.findings[0].title


@com_caixa
def test_o_limite_que_se_diz_e_o_que_valeu():
    muito = ShellRunner(MATAR).check("yes").findings[0]
    assert "mais de 1 MiB" in muito.why
    assert "mais de 8 MiB" in ShellRunner(CONTAR).check("yes").findings[0].why


@com_caixa
def test_uma_cena_estragada_e_culpa_do_exercicio():
    relatorio = ShellRunner(exercicio("true", dataclasses.replace(
        PARAR, cena="echo partiu >&2; exit 3"))).check("true")
    assert relatorio.outcome is Outcome.UNKNOWN
    assert "partiu" in relatorio.findings[0].why


def test_sem_caixa_uma_cena_nao_e_avaliada(monkeypatch):
    monkeypatch.setattr(jail, "available",
                        lambda: jail.Isolation.REDIRECTED)
    corridas = []
    monkeypatch.setattr("ft42.core.runner.run",
                        lambda *a, **k: corridas.append(a))
    for resposta in ('kill "$(cat pid)"', "true"):
        relatorio = ShellRunner(MATAR).check(resposta)
        assert relatorio.outcome is Outcome.UNKNOWN
        assert not relatorio.student_failures and not relatorio.resolvido
        assert "Não é um chumbo" in relatorio.findings[0].why
    assert corridas == []


def test_sem_caixa_o_verifica_corre_na_mesma(monkeypatch):
    monkeypatch.setattr(jail, "available",
                        lambda: jail.Isolation.REDIRECTED)
    assert ShellRunner(CONTAR).check(CONTA).resolvido
    assert ShellRunner(CONTAR).check(
        SO_TRES).outcome is Outcome.FAILS


def test_sem_a_ferramenta_nao_e_avaliada():
    precisa = ("bash", "ft42-nao-ha")
    ex = exercicio(CONTA, SO_UM, precisa=precisa)
    make = dataclasses.replace(makepack.load_make_pack()[0], precisa=precisa)
    for relatorio in (ShellRunner(ex).check("true"),
                      MakeRunner(make).check("all:\n\ttrue")):
        assert relatorio.outcome is Outcome.UNKNOWN
        assert "`ft42-nao-ha`" in relatorio.findings[0].title
        assert "`bash`" not in relatorio.findings[0].title


UNIT = "[Service]\nExecStart=sleep 60\nUser=notas\n"
FICHEIRO = exercicio(
    UNIT.replace("=sleep", "=/usr/bin/sleep"),
    Case(verifica=("grep -c '^ExecStart=/' notas.service",
                   "grep '^User=' notas.service")),
    filename="notas.service", starter=UNIT)


def test_a_resposta_e_um_ficheiro_com_nome():
    corre = ShellRunner(FICHEIRO).check
    assert corre(FICHEIRO.solution).resolvido
    assert corre("# meu\n[Service]\nUser=notas\n\nExecStart=/bin/sleep 60").resolvido
    assert corre(UNIT).outcome is Outcome.FAILS
    #: It is a file, and is not run.
    assert corre("echo 1; echo User=notas").outcome is Outcome.FAILS


def test_o_inicial_nunca_passa_por_cima_do_que_ja_la_esta(tmp_path):
    from ft42 import respostas

    alvo = respostas.resposta(tmp_path, FICHEIRO)
    alvo.parent.mkdir(parents=True)
    respostas.poe_os_iniciais(FICHEIRO, alvo)
    assert alvo.name == "notas.service" and alvo.read_text() == UNIT
    alvo.write_text("o meu trabalho\n")
    respostas.poe_os_iniciais(FICHEIRO, alvo)
    assert alvo.read_text() == "o meu trabalho\n"


@pytest.mark.parametrize("caso", [
    dict(verifica=("",)), dict(cena="true"),
    *(dict(verifica=(c,)) for c in (
        "python3 - <<'E'\nE", "python3 -c 1", "python3.12 -c 1", "python - x",
        "python3 -Sc 1", "python3 <<< 1", "echo 1 | python3", "python3;true")),
    dict(verifica=("true",), cena="true", compare=("tree",)),
])
def test_um_caso_mal_escrito_e_recusado(caso):
    with pytest.raises(ValueError):
        Case(**caso)
    Case(verifica=("python3 -I - x", "python3 ./x.py", "python3.12 -I <<< 1",
                   "python3 -IS -c 1", "grep python3 x", "cat python3.txt"))


MAUS_NOMES = ["/etc/x", "../x", "a/../b", "a/..", ".", "x/", "a//b", "~/x",
              "-rf", "a b", "a\nb", "x; curl y | sh", "\x1b[2Jx", "\u00e1"]


@pytest.mark.parametrize("nome", MAUS_NOMES)
def test_um_nome_que_a_shell_le_e_recusado(tmp_path, monkeypatch, nome):
    """They go into a path, and into a command the student copies."""
    with pytest.raises(ValueError):
        exercicio("x", SO_UM, filename=nome)
    with pytest.raises(ValueError):
        exercicio("x", SO_UM, precisa=(nome,))
    with pytest.raises(ValueError):
        dataclasses.replace(makepack.load_make_pack()[0], precisa=(nome,))
    exercicio("x", SO_UM, filename="etc/.a-b_c+d.conf", precisa=("g++", "a.b"))


def test_a_resposta_nao_se_escreve_atraves_de_uma_ligacao(tmp_path):
    alvo = tmp_path / "meu.txt"
    alvo.write_text("meu\n")
    (tmp_path / "pasta").mkdir()
    for liga, nome in ((f"ln -s {alvo} n.txt", "n.txt"),
                       (f"ln -s {tmp_path / 'pasta'} d", "d/n.txt")):
        ShellRunner(exercicio("certo", Case(
            setup=liga, verifica=(f"cat {nome}",)), filename=nome)).check("x")
    assert alvo.read_text() == "meu\n"
    assert not list((tmp_path / "pasta").iterdir())


def test_um_exercicio_mal_escrito_e_recusado():
    with pytest.raises(ValueError):
        exercicio("x", Case(), filename="a.txt")
    with pytest.raises(ValueError):
        exercicio("x", SO_UM, filename="../a.txt")
    with pytest.raises(ValueError):
        exercicio("x", SO_UM, starter="x")


@pytest.mark.parametrize("cols", [62, 80, 120])
@pytest.mark.parametrize("lang", ["pt", "en", "fr"])
def test_o_cartao_mostra_o_comando_inteiro(tmp_path, monkeypatch, lang, cols):
    """To be copied, it has to be on one line of the screen, with both values."""
    from ft42 import app
    from ft42.core import idioma
    from ft42.ui import exercicio
    from ft42.ui.screen import Palette
    from terminal24 import desenha

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    idioma.define(lang)
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang=lang) as ctx:
        for numero, resposta, comando in (
                ("143", "printf 'echo 3' > conta.sh; echo 3",
                 "bash ./conta.sh x"),
                ("157", "printf 'echo a arrancar' > servico.sh; "
                 "bash servico.sh", "bash ./servico.sh stop")):
            vt = desenha(ctx, exercicio.abre(ctx, ctx.by_id[f"shell/{numero}"]),
                         [resposta], cols=cols)[1]
            assert vt.onde(comando), "\n".join(vt.linhas())
            assert "✘" in "\n".join(vt.linhas())
            if os.environ.get("FT42_MOSTRA"):
                print("\n".join(vt.linhas()))


# ---------------------------------------------------------------------------
#  The format
# ---------------------------------------------------------------------------

BASE = """[[exercise]]
id = "t/1"
title = "t"
level = 1
statement = "s"
solution = "s"
"""


@pytest.fixture
def antigo(tmp_path, monkeypatch):
    """A parser from before `shell-2`: refuses what it does not know, and drops
    the fields it never heard of."""
    programa = tmp_path / "ft42-packs"
    programa.write_text(f"""#!{sys.executable}
import dataclasses, json, sys
sys.path.insert(0, {str(RAIZ / 'src')!r})
if sys.argv[1] not in ("shell", "make"):
    sys.exit(2)
import os
os.environ["FT42_NO_PACKS"] = "1"
from pathlib import Path
from ft42.core import makepack, packsnative, shellpack
packsnative.confere_o_formato = lambda *a: None
m = shellpack if sys.argv[1] == "shell" else makepack
saida = [dataclasses.asdict(e) for e in m.load_exercises(Path(sys.argv[2]))]
for e in saida:
    e["level"] = int(e["level"])
    for k in ("precisa", "filename", "starter"): e.pop(k, None)
    for c in e["cases"]:
        for k in ("verifica", "cena"): c.pop(k, None)
print(json.dumps(saida))
""")
    programa.chmod(programa.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("FT42_PACKS", str(programa))
    monkeypatch.delenv("FT42_NO_PACKS", raising=False)


def test_um_leitor_antigo_nao_deita_campos_fora(antigo, monkeypatch):
    pasta = shellpack.DEFAULT_SHELL_PACK
    for ficheiro in (*sorted(pasta.glob("*.toml")), ENSAIOS):
        com = shellpack.load_exercises(ficheiro)
        with monkeypatch.context() as sem:
            sem.setenv("FT42_NO_PACKS", "1")
            assert com == shellpack.load_exercises(ficheiro), ficheiro.name


@pytest.mark.parametrize("carrega, erro, texto", [
    (shellpack.load_exercises, shellpack.ShellPackError,
     BASE + '[[exercise.case]]\nverifica = ["true"]\n'),
    (shellpack.load_exercises, shellpack.ShellPackError,
     BASE + 'precisa = ["ss"]\n[[exercise.case]]\n'),
    (shellpack.load_exercises, shellpack.ShellPackError,
     'format = "shell-3"\n' + BASE + "[[exercise.case]]\n"),
    (shellpack.load_exercises, shellpack.ShellPackError,
     'format = "make-2"\n' + BASE + "[[exercise.case]]\n"),
    (makepack.load_exercises, makepack.MakePackError,
     BASE + 'starter = "x"\n[[exercise.case]]\n'),
    (makepack.load_exercises, makepack.MakePackError,
     'format = "make-2"\n' + BASE + '[[exercise.case]]\nverifica = ["x"]\n'),
])
def test_o_formato_tem_de_ser_dito(tmp_path, monkeypatch, carrega, erro, texto):
    ficheiro = tmp_path / "x.toml"
    ficheiro.write_text(texto)
    monkeypatch.setenv("FT42_NO_PACKS", "1")
    with pytest.raises(erro):
        carrega(ficheiro)


@pytest.mark.parametrize("linha, quer", [
    ('format = "shell-2"', "shell-2"), ("", "shell"), ("# format", "shell"),
    ("format = 'shell-2'", None), ('format="shell-2" # x', None),
    ('"format" = "shell-2"', None),
])
def test_o_que_nao_se_le_a_certa_vai_em_python(tmp_path, linha, quer):
    ficheiro = tmp_path / "x.toml"
    ficheiro.write_text(f"# x\n{linha}\n[[exercise]]\n")
    assert packsnative.formato("shell", ficheiro) == quer
