"""One owner for `subject/`: who opened it, what `--grade` grades, what is kept.

The folder is shared by the menu, `ft42 drill`, `--grade` in vim and `--watch`.
It belongs to the person too: what they write there is work, and ft42 only
deletes what it wrote itself.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import resource
import shlex
import signal
import sqlite3
import subprocess
import sys
import time

import pytest

from ft42 import app, contexto, correcao, rendu, respostas
from ft42.cli import build_parser
from ft42.core import idioma
from ft42.ui import exercicio
from ft42.ui.screen import Palette
from terminal24 import RAIZ, desenha

DA_SESSAO = "exame/020-first_word"
#: One per track, none of them the first of the session.
OUTROS = ["exame/020-ft_strcpy", "make/007", "python/010"]
#: The quickest to grade, where any other would do.
OUTRO = OUTROS[1]


@pytest.fixture(autouse=True)
def em_ingles(tmp_path, monkeypatch):
    monkeypatch.setattr(contexto, "CONFIG", tmp_path / "nunca-escolhida")
    idioma.define("en")


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    return tmp_path / "ft42-rendu"


@pytest.fixture
def ctx(tmp_path, pasta):
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="en") as contexto:
        yield contexto


def corre(ctx, *args) -> int:
    """`ft42 drill <args>`, without loading the packs again each time."""
    return rendu.cmd_rendu(ctx, build_parser().parse_args(["drill", *args]))


@pytest.fixture
def drill(capsys, ctx):
    """The same: the code and what it said."""
    def pede(*args):
        capsys.readouterr()
        codigo = corre(ctx, *args)
        return codigo, " ".join(capsys.readouterr().out.split())
    return pede


def arvore(onde) -> dict[str, str]:
    """Every file below, with its content: to compare a folder with itself."""
    return {p.relative_to(onde).as_posix(): p.read_text()
            for p in sorted(onde.rglob("*")) if p.is_file()}


def nomes(pasta) -> set[str]:
    return {p.name for p in pasta.iterdir()}


def responde(ctx, pasta, eid) -> None:
    """The right answer, in the file that `subject.txt` says."""
    texto = (pasta / "subject" / "subject.txt").read_text()
    alvo = next(linha for linha in texto.splitlines()
                if linha.startswith("Write your answer in: "))
    with open(alvo.split(": ", 1)[1], "w") as ficheiro:
        ficheiro.write(ctx.by_id[eid].solution)


def tentativas(ctx, eid) -> int:
    return ctx.progress.stats(eid).attempts


@contextlib.contextmanager
def disco_cheio():
    """No file grows by one byte: every write fails, as with no space left."""
    antes = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, antes[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, antes)


# ===========================================================================
#  What `--grade` grades
# ===========================================================================


@pytest.mark.parametrize("eid", OUTROS)
def test_grade_corrige_o_que_o_subject_mostra(ctx, pasta, drill, eid):
    """The `subject.txt` in sight promises that `ft42 drill --grade` grades it."""
    drill("--status")
    respostas.prepara(ctx, pasta, ctx.by_id[eid])
    mostrado = arvore(pasta / "subject")
    responde(ctx, pasta, eid)

    codigo, out = drill("--grade")
    assert codigo == 0, out
    assert ctx.progress.stats(eid).solved
    assert tentativas(ctx, DA_SESSAO) == 0
    _, out = drill("--status")
    assert ctx.by_id[eid].title in out and eid in out
    assert arvore(pasta / "subject") == mostrado


@pytest.mark.parametrize("nome", ["ft42-rendu", "treino", "os meus treinos"])
def test_o_comando_do_subject_corrige_essa_pasta(ctx, pasta, capfd,
                                                 monkeypatch, nome):
    """`--dir` is part of it, or it graded another folder; typed as it is
    shown, in a shell, with the spaces."""
    onde = pasta.with_name(nome)
    monkeypatch.chdir(pasta.parent)
    corre(ctx, "--dir", nome, "--track", "make", "--status")
    texto = (onde / "subject" / "subject.txt").read_text()
    comando = re.search(r"or `(ft42 .*)`\.\n\Z", texto).group(1)
    assert ("--dir" in comando) == (nome != "ft42-rendu")
    eid, alvo = respostas.em_subject(onde)
    alvo.write_text(ctx.by_id[eid].solution)

    falso = pasta.parent / "bin"
    falso.mkdir()
    (falso / "ft42").write_text(
        f'#!/bin/sh\nexec {shlex.quote(sys.executable)} '
        f'{shlex.quote(str(RAIZ / "bin" / "ft42"))} "$@"\n')
    (falso / "ft42").chmod(0o755)
    fora = pasta.parent / "outra"
    fora.mkdir()
    feito = subprocess.run(
        ["bash", "-c", comando], cwd=fora, capture_output=True, text=True,
        timeout=60, env=dict(os.environ, PATH=f"{falso}:{os.environ['PATH']}"))
    assert feito.returncode == 0, feito.stdout + feito.stderr


def test_grade_de_outro_exercicio_nao_avanca_a_sessao(ctx, pasta, drill):
    drill("--status")
    sessao = (pasta / ".sessao.json").read_text()
    respostas.prepara(ctx, pasta, ctx.by_id[OUTRO])
    assert drill("--grade")[0] == 2, "ainda não há resposta"
    responde(ctx, pasta, OUTRO)
    codigo, out = drill("--grade")
    assert codigo == 0 and DA_SESSAO in out, "diz onde a sessão está"
    #: Skipping it goes to the one after it, and the session stays too.
    assert drill("--next")[0] == 0
    assert respostas.em_subject(pasta)[0] not in (OUTRO, DA_SESSAO)
    assert (pasta / ".sessao.json").read_text() == sessao

    #: Asking for the session's track goes back to it, and there it moves on.
    drill("--rank", "02", "--status")
    responde(ctx, pasta, DA_SESSAO)
    assert drill("--grade")[0] == 0
    actual = json.loads((pasta / ".sessao.json").read_text())["actual"]
    assert actual != DA_SESSAO and respostas.em_subject(pasta)[0] == actual


def test_watch_segue_o_exercicio_aberto(ctx, pasta, drill, capsys,
                                        monkeypatch):
    """Opening another exercise is not a save: an old answer stays as it is.
    Saving that one's file is, and `--watch` was looking at the other."""
    drill("--status")
    sessao = (pasta / ".sessao.json").read_text()
    outro = ctx.by_id[OUTRO]
    alvo = respostas.resposta(pasta, outro)
    alvo.parent.mkdir(parents=True)
    alvo.write_text("# de ontem\n")
    vistas, espera = [], time.sleep

    def dorme(segundos):
        if segundos:
            return espera(segundos)  # the runner's, not `--watch`'s
        vistas.append(tentativas(ctx, outro.id))
        if len(vistas) == 1:
            respostas.prepara(ctx, pasta, outro)
        elif len(vistas) == 3:
            alvo.write_text(outro.solution)

    monkeypatch.setattr(rendu.time, "sleep", dorme)
    corrida = rendu._Corrida(ctx, respostas.Sessao(pasta),
                             rendu._conjunto(ctx, "exame", "02"),
                             ctx.by_id[DA_SESSAO])
    assert rendu.vigia(corrida, pausa=0, voltas=4) == 0
    assert vistas == [0, 0, 0, 1], "corrigiu sem ninguém gravar"
    assert ctx.progress.stats(outro.id).solved
    assert "Well done" in capsys.readouterr().out
    assert (pasta / ".sessao.json").read_text() == sessao


def test_o_drill_mostra_o_enunciado_certo(ctx, pasta, drill, monkeypatch):
    """With it open, `subject` read whatever was in the folder and `grademe`
    graded something else."""
    def abre_no_menu():
        respostas.prepara(ctx, pasta, ctx.by_id[OUTROS[0]])

    def corrige_no_vim():
        responde(ctx, pasta, DA_SESSAO)
        assert corre(ctx, "--grade") == 0

    passos = [("subject", abre_no_menu), ("subject", corrige_no_vim),
              ("quit", lambda: None)]
    mostrados = []

    def pergunta(_):
        mostrados.append((pasta / "subject" / "subject.txt").read_text()
                         .splitlines()[0])
        linha, antes = passos.pop(0)
        antes()
        return linha

    monkeypatch.setattr("builtins.input", pergunta)
    _, out = drill()
    #: After the menu: the session's again. After vim, the one it moved on to,
    #: and not the one that has just been passed.
    seguinte = json.loads((pasta / ".sessao.json").read_text())["actual"]
    titulo = ctx.by_id[seguinte].title
    assert mostrados == ["first_word", "first_word", titulo]
    assert seguinte != DA_SESSAO
    assert "Assignment name : first_word" in out
    assert f"Assignment name : {titulo}" in out
    assert f"The session is already at {titulo}" in out
    assert "Assignment name : ft_strcpy" not in out
    assert tentativas(ctx, DA_SESSAO) == 1


# ===========================================================================
#  What stays on the disk
# ===========================================================================


@pytest.mark.parametrize("marcador", [
    None, "", "{", "[]", '{"id": 3}', '{"id": "x", "resposta": "/etc/passwd"}',
    f'{{"id": "{DA_SESSAO}", "resposta": "rendu/first_word/first_word.c"}}'])
def test_subject_sem_marcador_guarda_se(ctx, pasta, drill, marcador):
    """What the previous version left there: nobody knows what is ft42's and
    what is the person's, so everything stays."""
    (pasta / "subject").mkdir(parents=True)
    (pasta / "subject" / "subject.txt").write_text("ft_strcpy\n")
    (pasta / "subject" / "main.c").write_text("/* os meus testes */\n")
    if marcador is not None:
        (pasta / "subject" / ".ft42.json").write_text(marcador)
    (pasta / "rendu" / "ft_strcpy").mkdir(parents=True)
    (pasta / "rendu" / "ft_strcpy" / "ft_strcpy.c").write_text("/* meu */\n")
    (pasta / ".sessao.json").write_text(json.dumps({
        "trilho": "exame", "rank": "02", "actual": "exame/020-fizzbuzz",
        "modo": "ordem", "nivel": 0, "fim": 0}))
    antes = arvore(pasta / "subject")

    codigo, out = drill("--rank", "02", "--status")
    assert codigo == 0
    guardada = next(p for p in pasta.iterdir()
                    if p.name.startswith("subject-"))
    assert arvore(guardada) == antes
    assert guardada.name in out, "não disse onde ficou"
    assert (pasta / "rendu" / "ft_strcpy" / "ft_strcpy.c").read_text() \
        == "/* meu */\n"
    assert respostas.em_subject(pasta)[0] == "exame/020-fizzbuzz"
    #: Only the first time. From here on, ft42 knows what it wrote.
    drill("--next")
    assert len([n for n in nomes(pasta) if n.startswith("subject")]) == 2


def test_o_que_mudaste_em_subject_fica(ctx, pasta):
    a, b, c = (ctx.by_id[f"exame/020-{n}"]
               for n in ("ft_strcpy", "ft_strlen", "ft_swap"))
    subject = pasta / "subject"
    respostas.prepara(ctx, pasta, a)
    respostas.prepara(ctx, pasta, b)
    assert nomes(pasta) == {"subject", "rendu"}, "intacta, não fica nada"

    (subject / "main.c").write_text("/* mais casos */\n")
    mudada = arvore(subject)
    onde = respostas.prepara(ctx, pasta, a)
    assert arvore(pasta / "subject-ft_strlen") == mudada
    assert onde == pasta / "subject-ft_strlen"

    #: Added, in a folder of theirs, with the given file as it was.
    (subject / "testes").mkdir()
    (subject / "testes" / "t1.c").write_text("/* t1 */\n")
    acrescentada = arvore(subject)
    assert respostas.prepara(ctx, pasta, c) == pasta / "subject-ft_strcpy"
    assert arvore(pasta / "subject-ft_strcpy") == acrescentada

    #: The same exercise again: the second does not take the first one's name.
    respostas.prepara(ctx, pasta, b)
    (subject / "main.c").write_text("/* outros casos */\n")
    assert respostas.prepara(ctx, pasta, a) == pasta / "subject-ft_strlen-2"
    assert arvore(pasta / "subject-ft_strlen") == mudada

    #: And the menu says where it went, on the screen itself.
    (subject / "notas.txt").write_text("notas\n")
    vistos = desenha(ctx, exercicio.Exercise(c), [""])
    assert vistos[1].onde("subject-ft_strcpy-2"), vistos[1].linhas()


def test_prepara_em_varios_processos(ctx, pasta):
    """Four ft42 changing exercise at the same time: no errors, no half folders,
    and the work that was in there kept once, whole."""
    ids = ["exame/020-ft_strcpy", "exame/031-broken_gnl", "make/007",
           "exame/020-ft_strlen", "python/010"]
    respostas.prepara(ctx, pasta, ctx.by_id[ids[0]])
    (pasta / "subject" / "main.c").write_text("/* os meus testes */\n")
    meu = arvore(pasta / "subject")
    minha = respostas.resposta(pasta, ctx.by_id[ids[0]])
    minha.write_text("/* a minha resposta */\n")

    filhos = []
    for k in range(4):
        pid = os.fork()
        if pid == 0:
            erros = 0
            for n in range(40):
                try:
                    respostas.prepara(ctx, pasta, ctx.by_id[ids[(n + k) % 5]])
                except BaseException:
                    erros += 1
            os._exit(erros)
        filhos.append(pid)
    codigos = [os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
               for pid in filhos]

    assert codigos == [0] * 4, "erros por processo"
    assert nomes(pasta) == {"subject", "rendu", "subject-ft_strcpy"}
    assert arvore(pasta / "subject-ft_strcpy") == meu
    assert minha.read_text() == "/* a minha resposta */\n"
    eid, alvo = respostas.em_subject(pasta)
    assert eid in ids and str(alvo) in arvore(pasta / "subject")["subject.txt"]
    gnl = ctx.by_id["exame/031-broken_gnl"]
    assert respostas.intacto(gnl, respostas.resposta(pasta, gnl))
    assert not [p for p in pasta.rglob(".*") if p.name != ".ft42.json"]


@pytest.mark.parametrize("inicial", [False, True], ids=["dado", "inicial"])
def test_um_corte_em_qualquer_ponto_nao_perde_nada(ctx, tmp_path, inicial):
    """Killed before each thing it does to the disk, one after the other."""
    a, b = ctx.by_id["exame/020-ft_strcpy"], ctx.by_id[
        "exame/031-broken_gnl" if inicial else "exame/020-ft_strlen"]
    gestos = {"open", "os.rename", "os.remove", "os.rmdir", "os.mkdir",
              "os.link"}
    cortes = 0
    for corte in range(200):
        pasta = tmp_path / f"corte-{corte}"
        respostas.prepara(ctx, pasta, a)
        (pasta / "subject" / "main.c").write_text("/* os meus testes */\n")
        meu = arvore(pasta / "subject")
        respostas.resposta(pasta, a).write_text("/* meu */\n")

        pid = os.fork()
        if pid == 0:
            faltam = [corte]

            def espia(evento, args):
                if evento in gestos and str(pasta) in str(args[0]):
                    if faltam[0] == 0:
                        os.kill(os.getpid(), signal.SIGKILL)
                    faltam[0] -= 1

            sys.addaudithook(espia)
            try:
                respostas.prepara(ctx, pasta, b)
            finally:
                os._exit(0)
        fim = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        cortes += fim == -signal.SIGKILL

        def onde_esta():
            return [p.name for p in pasta.iterdir()
                    if p.name.startswith("subject") and arvore(p) == meu]

        assert len(onde_esta()) == 1, f"perdeu-se no corte {corte}"
        #: And the next time it opens as if nothing had happened.
        respostas.prepara(ctx, pasta, b)
        assert onde_esta() == ["subject-ft_strcpy"], corte
        assert respostas.preparado(pasta, b)
        assert respostas.resposta(pasta, a).read_text() == "/* meu */\n"
        if inicial:
            assert respostas.intacto(b, respostas.resposta(pasta, b))
        if fim == 0:
            break
    assert cortes > 10 and fim == 0


def test_o_ficheiro_inicial_nunca_vai_por_cima(ctx, pasta, monkeypatch):
    """Not even when the person saves between the check and the writing."""
    gnl = ctx.by_id["exame/031-broken_gnl"]
    alvo = respostas.resposta(pasta, gnl)
    alvo.parent.mkdir(parents=True)
    liga = os.link

    def grava_antes(de, para):
        alvo.write_text("/* meu */\n")
        liga(de, para)

    monkeypatch.setattr(os, "link", grava_antes)
    respostas.prepara(ctx, pasta, gnl)
    assert alvo.read_text() == "/* meu */\n"
    assert not respostas.intacto(gnl, alvo)
    assert nomes(alvo.parent) == {"broken_gnl.c"}


# ===========================================================================
#  A full disk
# ===========================================================================


def test_disco_cheio_nao_fecha_a_aplicacao(ctx, pasta, monkeypatch, capsys):
    a, b = ctx.by_id["exame/020-ft_swap"], ctx.by_id["exame/020-ft_strlen"]
    sessao = respostas.Sessao(pasta)
    sessao.trilho, sessao.rank, sessao.actual = "exame", "02", a.id
    sessao.guarda()
    #: Whole or not at all: the good session is replaced, never emptied first.
    copia = pasta.with_name("copia.json")
    os.link(pasta / ".sessao.json", copia)
    boa = copia.read_text()
    sessao.nivel = 1
    sessao.guarda()
    assert copia.read_text() == boa
    respostas.prepara(ctx, pasta, a)
    antes = arvore(pasta)

    #: The folder. What was there stays, and the menu says what happened.
    with disco_cheio():
        with pytest.raises(OSError):
            sessao.guarda()
        with pytest.raises(OSError) as erro:
            respostas.prepara(ctx, pasta, b)
        vistos = desenha(ctx, exercicio.Exercise(b), ["", "n"])
    assert arvore(pasta) == antes and nomes(pasta) == {
        "subject", "rendu", ".sessao.json"}
    assert str(pasta) in str(erro.value.filename), "não dizia onde"
    assert len(vistos) == 3, "a aplicação fechou"
    assert vistos[1].onde("Could not use")

    #: The session too: the same command works again when there is space.
    comandos = iter(["next", "next", "quit"])
    limite = disco_cheio()

    def pergunta(_):
        comando = next(comandos)
        #: Full for the first `next` only.
        if comando == "quit":
            return comando
        if not cheio:
            cheio.append(limite.__enter__())
        else:
            limite.__exit__(None, None, None)
        return comando

    cheio: list = []
    monkeypatch.setattr("builtins.input", pergunta)
    with capsys.disabled(), contextlib.redirect_stdout(io.StringIO()) as disse:
        assert corre(ctx) == 0
    assert disse.getvalue().count("Could not use") == 1
    assert respostas.em_subject(pasta)[0] != a.id
    assert json.loads((pasta / ".sessao.json").read_text())["actual"] \
        == respostas.em_subject(pasta)[0]

    #: The database. The verdict is worth the same, and it says it is not kept.
    for e, codigo in ((a, a.solution), (b, "int errado;\n")):
        respostas.resposta(pasta, e).parent.mkdir(exist_ok=True)
        respostas.resposta(pasta, e).write_text(codigo)
    for _ in range(3):
        ctx.progress.record(b.id, passed=False)
    base = ctx.progress._conn
    #: Busy, first: another ft42 reading. The write that failed is undone, or
    #: it kept the other one waiting until this screen closed.
    base.execute("PRAGMA busy_timeout = 50")
    outro = sqlite3.connect(ctx.progress.path)
    outro.execute("BEGIN")
    outro.execute("SELECT * FROM attempts").fetchone()
    assert correcao.avalia(ctx, b, "int errado;\n", 0)[1] is False
    assert not base.in_transaction
    outro.close()

    base.execute("PRAGMA max_page_count = 1")  # goes down to what it has
    #: The short ones after: what a long one leaves on a page is room for them.
    for linha in ((b.id, "x" * 200), ("b", "")):
        with contextlib.suppress(sqlite3.OperationalError):
            for _ in range(2000):
                base.execute("INSERT INTO attempts (exercise, passed, at,"
                             " detail) VALUES (?, 0, 0, ?)", linha)
                base.commit()
        base.rollback()
    vistos = desenha(ctx, exercicio.Exercise(a), ["", "n"])
    assert not ctx.progress.stats(a.id).solved, "a base não estava cheia"
    assert vistos[1].onde("✔ Correct: ") and vistos[1].onde("not recorded")
    vistos = desenha(ctx, exercicio.Exercise(b), ["", "h", "n"])
    assert len(vistos) == 4 and vistos[1].onde("not recorded")


# ===========================================================================
#  The hints
# ===========================================================================


@pytest.mark.parametrize("pista", ["shell", "make", "exame", "python"])
def test_a_terceira_pista_ve_se(ctx, pasta, capsys, pista):
    """With three wrong answers, in the menu and in `drill`: one hint each, and
    the solution at the third, as before."""
    e = next(e for e in ctx.exercises
             if e.id.startswith(pista + "/") and len(e.hints) == 3)
    alvo = pasta / "resposta"
    pasta.mkdir()
    ditas = [f"hint: {' '.join(h.replace('**', '').split())}"
             for h in e.hints]
    for n in range(3):
        capsys.readouterr()
        alvo.write_text(f"errado errado {n}\n")
        assert rendu.corrige(ctx, alvo, e, 0) is False
        disse = " ".join(capsys.readouterr().out.replace("`", "").split())
        assert [d.replace("`", "") in disse for d in ditas] \
            == [n == i for i in range(3)]
        _, vt, mais = desenha(ctx, exercicio.Exercise(e), ["h", "y"])
        fundo = " ".join(" ".join(vt.linhas()).replace("`", "").split())
        assert ditas[n].replace("`", "").removeprefix("hint: ") in fundo
        assert vt.onde(" HINT") and vt.rolou == 0
        assert not vt.onde("SOLUTION")
        assert bool(mais.onde("SOLUTION")) == (n == 2)


@pytest.mark.parametrize("quantas", [0, 1, 2])
def test_com_menos_pistas_h_da_a_solucao(ctx, quantas):
    """With no hint left, the same key still leads to the solution."""
    e = next(e for e in ctx.exercises if len(e.hints) == quantas)
    for _ in range(3):
        ctx.progress.record(e.id, passed=False)
    _, antes, vt = desenha(ctx, exercicio.Exercise(e), ["h", "y"])
    assert not antes.onde("SOLUTION") and not antes.onde(" HINT")
    assert vt.onde("SOLUTION")


def test_a_terceira_pista_com_a_base_cheia(ctx):
    """Noting down that the solution was shown fails; the hint still shows."""
    e = next(e for e in ctx.exercises if len(e.hints) == 3)
    for _ in range(3):
        ctx.progress.record(e.id, passed=False)
    ctx.progress._conn.execute("PRAGMA query_only = 1")
    guia = correcao.orienta(ctx, e)
    assert guia.solution == e.solution and guia.hint == e.hints[2]
