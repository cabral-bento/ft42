"""The screens for what the shell has of its own: a file to repair, a command
wider than the screen, an answer nobody could grade. And, in Python, what can
be imported.

The exercises are made up (`ft42_com_inventados.py`): the packs have none yet.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time

import pytest

import ft42_com_inventados as inventados
from ft42 import app, correcao, rendu, respostas
from ft42.cli import build_parser
from ft42.core import idioma
from ft42.core.shellpack import load_shell_pack
from ft42.core.verdict import (
    CHAMADA, Fault, Finding, Report, Severity, comparacao)
from ft42.ui import exercicio, screens
from ft42.ui.screen import Palette, display_width
from terminal24 import PROMPT, RAIZ, Sessao, desenha

LINGUAS = ("pt", "en", "fr")


@pytest.fixture
def abre_ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    for modulo, (nome, funcao) in inventados.carregadores().items():
        monkeypatch.setattr(modulo, nome, funcao)
    abertos = []

    def abre(lang="pt", **como):
        idioma.define(lang)
        abertos.append(app.Context(
            tmp_path / "p.db", palette=Palette(enabled=False), lang=lang,
            **como))
        return abertos[-1]

    yield abre
    for ctx in abertos:
        ctx.close()


def ecra(vt) -> str:
    return "\n".join(vt.linhas())


def corre(ctx, *argv) -> int:
    return rendu.cmd_rendu(ctx, build_parser().parse_args(["drill", *argv]))


# ---------------------------------------------------------------------------
#  Repair this file
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("cols", [40, 80])
@pytest.mark.parametrize("lang, diz", [
    ("pt", "Conserta este ficheiro"), ("en", "Repair this file"),
    ("fr", "Répare ce fichier")])
@pytest.mark.parametrize("eid, nome, inicial", [
    ("shell/901", "notas.service", inventados.UNIDADE),
    ("make/901", "Makefile", inventados.ESTRAGADO)])
def test_consertar_diz_o_que_e_onde_esta_e_como_se_abre(
        abre_ctx, lang, diz, cols, eid, nome, inicial):
    ctx = abre_ctx(lang)
    e = ctx.by_id[eid]
    vt = desenha(ctx, exercicio.abre(ctx, e), cols=cols)[0]
    junto = " ".join(ecra(vt).split())
    assert f"1. {diz}" in junto, ecra(vt)
    assert "vim" in junto or "terminal" in junto
    #: Folded after a `/` where it does not fit.
    assert f"~/ft42-rendu/rendu/{eid.replace('/', '-')}/{nome}" \
        in "".join(ecra(vt).split()), ecra(vt)
    assert max(map(display_width, vt.linhas())) <= cols
    alvo = respostas.resposta(ctx.pasta, e)
    assert alvo.read_text() == inicial
    assert diz in (ctx.pasta / "subject" / "subject.txt").read_text()
    #: Opened again, what the person wrote is still there.
    alvo.write_text("o meu trabalho\n")
    shutil.rmtree(ctx.pasta / "subject")
    desenha(ctx, exercicio.abre(ctx, e))
    assert alvo.read_text() == "o meu trabalho\n"


def test_o_codigo_de_partida_de_um_exame_em_c_nao_esta_estragado(abre_ctx):
    ctx = abre_ctx()
    e = next(e for e in ctx.track("exame") if e.starter)
    assert "Escreve a resposta" in ecra(desenha(ctx, exercicio.abre(ctx, e))[0])


def test_consertar_no_drill_corrigir_saltar_rever_e_recomecar(
        abre_ctx, capsys, monkeypatch):
    ctx = abre_ctx()
    pasta, e = ctx.pasta, ctx.by_id["shell/901"]
    alvo = respostas.resposta(pasta, e)
    assert corre(ctx, "--track", "shell", "--status") == 0
    #: Only what is answered in a file, and the first of them.
    assert respostas.Sessao(pasta).actual == "shell/901"
    assert alvo.read_text() == inventados.UNIDADE

    capsys.readouterr()
    assert corre(ctx, "--grade") == 2
    assert "ainda está como veio" in " ".join(capsys.readouterr().out.split())
    assert ctx.progress.stats(e.id).attempts == 0

    alvo.write_text("[Service]\n")
    assert corre(ctx, "--grade") == 1
    alvo.write_text(inventados.CERTA)
    assert corre(ctx, "--grade") == 0
    assert ctx.progress.stats(e.id).solved
    assert respostas.Sessao(pasta).actual == "shell/903"

    #: Four days later, the review puts the answer aside and the broken one
    #: back.
    agora = time.time()
    monkeypatch.setattr(time, "time", lambda: agora + 4 * 86400)
    assert corre(ctx, "--track", "shell", "--review", "--status") == 0
    assert respostas.Sessao(pasta).actual == "shell/901"
    assert alvo.read_text() == inventados.UNIDADE
    assert any(p.is_file() and p.read_text() == inventados.CERTA
               for p in alvo.parent.parent.rglob("*") if p != alvo)


def test_ir_para_o_seguinte_a_partir_do_menu_passa_os_comandos(abre_ctx):
    ctx = abre_ctx()
    e = ctx.by_id["shell/901"]
    desenha(ctx, exercicio.abre(ctx, e))
    #: It is in `subject/`, and in no session. After it comes a command.
    assert ctx.next_after(e).id == "shell/902"
    assert corre(ctx, "--next") == 0
    assert respostas.em_subject(ctx.pasta)[0] == "shell/903"


def test_continuar_volta_ao_ficheiro_que_se_abriu(abre_ctx):
    ctx = abre_ctx()
    correcao.avalia(ctx, ctx.by_id["shell/901"], "x", 1)
    time.sleep(0.01)
    desenha(ctx, exercicio.abre(ctx, ctx.by_id["make/901"]))
    #: A command counts from its last attempt; a file, from when it was opened.
    ctx.progress.record("shell/901", passed=False, seconds=1)
    assert ctx.para_continuar().id == "make/901"


def test_o_drill_de_shell_sem_ficheiros_diz_onde_se_faz(tmp_path, capsys):
    with app.Context(tmp_path / "p.db", lang="pt",
                     palette=Palette(enabled=False)) as ctx:
        ctx._trilhos["shell"] = [e for e in ctx.track("shell")
                                 if not e.filename]
        assert corre(ctx, "--track", "shell") == 1
        dito = " ".join(capsys.readouterr().out.split())
        assert dito.endswith("Os outros fazem-se em ft42 shell.")
        assert not respostas.Sessao(ctx.pasta).trilho


# ---------------------------------------------------------------------------
#  A command wider than the screen
# ---------------------------------------------------------------------------

class Falha:
    """Fails with this command, as `verifica` does."""

    def __init__(self, eid: str, comando: str) -> None:
        self.eid, self.comando = eid, comando

    def check(self, _: str) -> Report:
        return Report(self.eid, total_cases=1, findings=[Finding(
            Severity.FAIL, f"`{self.comando}`: não fez o que se pedia",
            why="O resultado foi outro.",
            evidence=comparacao("errexit  on\nnounset  on\npipefail on\n",
                                "errexit  off\nnounset  off\npipefail off\n",
                                f"{CHAMADA}{self.comando}\n"))])


def comandos() -> list[tuple[str, str]]:
    return [(e.id, c) for e in load_shell_pack() for caso in e.cases
            for c in caso.verifica if e.id[6:] in ("174", "179", "184", "197")]


def o_que_o_bash_le(comando: str) -> str:
    """The command as bash understood it, without running it."""
    r = subprocess.run(
        ["bash", "-c", f"f() {{\n{comando}\n}}; declare -f f"],
        capture_output=True, text=True, check=True, timeout=10)
    return r.stdout


@pytest.mark.parametrize("lang, rotulo", [
    ("pt", "comando"), ("en", "command"), ("fr", "commande")])
@pytest.mark.parametrize("cols", [40, 60, 80])
def test_um_comando_comprido_copia_se_e_corre(
        abre_ctx, monkeypatch, cols, lang, rotulo):
    ctx = abre_ctx(lang)
    for eid, comando in comandos():
        monkeypatch.setattr(app.Context, "runner_for",
                            lambda _, e, c=comando: Falha(e.id, c))
        #: Tall, to have it all in sight: the height is another test's.
        vt = desenha(ctx, exercicio.abre(ctx, ctx.by_id[eid]), ["false"],
                     cols=cols, rows=70)[1]
        linhas, visto = vt.linhas(), ecra(vt)
        assert not re.search(r"^ *(chamada|call|appel)\b", visto, re.M), visto
        onde = next(n for n, li in enumerate(linhas)
                    if re.match(rf" *{rotulo}\b", li))
        if linhas[onde].strip() == f"{rotulo} :" \
                or linhas[onde].strip() == f"{rotulo}:" \
                or re.search("inteiro|whole|entier", linhas[onde]):
            #: Whole, from column 0: the terminal folds it, and copies a line.
            n = next(n for n, li in enumerate(linhas)
                     if li and comando.startswith(li) and n > onde)
            copiado = ""
            while len(copiado) < len(comando):
                copiado += linhas[n].ljust(cols)
                n += 1
            assert copiado.rstrip() == comando, visto
            continue
        partes = [linhas[onde].strip().removeprefix(rotulo).strip()]
        while partes[-1].endswith("\\"):
            onde += 1
            partes.append(linhas[onde])
        assert o_que_o_bash_le("\n".join(partes)) == o_que_o_bash_le(comando), \
            visto


def test_o_comando_inteiro_e_uma_so_linha_para_o_terminal(
        abre_ctx, monkeypatch):
    """A newline written at the fold would be copied with it."""
    ctx = abre_ctx()
    eid, comando = max(comandos(), key=lambda c: "defesa" in c[1] and len(c[1]))
    monkeypatch.setattr(app.Context, "runner_for",
                        lambda _, e: Falha(e.id, comando))
    escrito, escreve = [], type(desenha(ctx, screens.Home())[0]).escreve
    monkeypatch.setattr("terminal24.Vt.escreve",
                        lambda vt, t: (escrito.append(t), escreve(vt, t))[1])
    desenha(ctx, exercicio.abre(ctx, ctx.by_id[eid]), ["false"], cols=40,
            rows=70)
    assert f"\n{comando}\r" in "".join(escrito)


@pytest.mark.parametrize("comando", [
    "printf '<%s>' a 'b c' \"d e\" f\\ g $'h\\' i' j",
    "echo \"$(printf '%s' \"a b  c\" | tr a-z A-Z)\" | cat -e | tr -d '\\n '",
    "for f in 'a b.txt' c.txt; do echo \"${f%.txt}  x\"; done | sort -r | cat",
    "printf '<%s>' ${x:-um dois   tres} `echo a  'b  c'` $(( 1 + 2 )) "
    "$(echo 'a  b' c)",
    "cat <(echo 'b  a') <(echo c) 2>&1 && x=(1 2 3) && echo ${#x[@]} # o  fim",
    "echo !(a|b  c) \"it's\"  'say \"x  y\"' && [[ b* == b* ]] || exit 1",
])
def test_partir_nunca_muda_o_comando(comando, tmp_path):
    """Run, and not only read: harmless, in an empty folder."""
    from ft42.ui.comando import parte

    def corrido(texto: str) -> tuple[int, str]:
        r = subprocess.run(["bash", "-O", "extglob", "-c", texto], text=True,
                           cwd=tmp_path, capture_output=True, timeout=10)
        return r.returncode, r.stdout

    quer, partidos = corrido(comando), 0
    assert quer[1]
    for largura in range(4, len(comando) + 1):
        linhas = parte(comando, largura)
        if linhas is None:
            continue
        partidos += len(linhas) > 1
        assert max(map(len, linhas)) <= largura
        assert corrido("\n         ".join(linhas)) == quer, linhas
    assert partidos


@pytest.mark.parametrize("comando", [
    "echo 'por fechar e muito comprido", "echo $(ls um dois tres quatro",
    "x=\"$(case a in a) echo 'b c';; esac)\"", "um\ndois tres quatro",
    "echo " + "x" * 60])
def test_o_que_nao_se_sabe_partir_fica_inteiro(comando):
    from ft42.ui.comando import parte

    assert parte(comando, 20) is None


# ---------------------------------------------------------------------------
#  An answer that was not graded
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("eid", [
    "shell/902", "shell/903", "make/001", "python/001", "exame/020-ft_strcpy"])
def test_nao_avaliado_nao_e_uma_falha(abre_ctx, monkeypatch, eid):
    ctx = abre_ctx()
    e = ctx.by_id[eid]
    if not eid.startswith("shell"):
        monkeypatch.setattr(app.Context, "runner_for", lambda _, e: type(
            "Corretor", (), {"check": lambda self, _: Report(
                eid, total_cases=2, passed_cases=1, findings=[Finding(
                    Severity.BLOCKER, "Resposta não avaliada: falta `x`",
                    fault=Fault.ENVIRONMENT, why="Não é um chumbo.")])})())
    ctx.progress.record(eid, passed=True, seconds=1)
    antes, passou = ctx.progress.stats(eid), ctx.progress.last_pass(eid)
    if getattr(e, "filename", ""):
        alvo = respostas.resposta(ctx.pasta, e)
        alvo.parent.mkdir(parents=True)
        alvo.write_text("isto\n")
    vt = desenha(ctx, exercicio.abre(ctx, e),
                 [""] * 3 if getattr(e, "filename", "") else ["echo sim"] * 3)[-1]
    visto = ecra(vt)
    assert ctx.progress.stats(eid) == antes
    assert ctx.progress.last_pass(eid) == passou
    assert "Resposta não avaliada: falta" in visto
    assert "Não conta como tentativa. Podes saltar" in visto, visto
    assert "Escreve outra resposta" not in visto and "solução" not in visto
    assert ctx.progress.stats(eid).solved
    assert vt.linhas()[vt.y] == PROMPT and vt.rolou == 0


@pytest.mark.parametrize("lang", LINGUAS)
@pytest.mark.parametrize("cols", [40, 80])
def test_o_cartao_do_nao_avaliado_diz_o_que_falta_e_como_se_sai(
        abre_ctx, lang, cols):
    ctx = abre_ctx(lang)
    vt = desenha(ctx, exercicio.abre(ctx, ctx.by_id["shell/902"]),
                 ["echo sim"], cols=cols)[1]
    junto = " ".join(ecra(vt).split())
    assert "ft42-nao-ha" in junto
    assert re.search(r"(tecla|touche) s\b|\bs key", junto), ecra(vt)
    assert max(map(display_width, vt.linhas())) <= cols


def test_ninguem_fica_preso_no_que_nao_se_avalia(abre_ctx):
    ctx = abre_ctx()
    for e in ctx.track("shell"):
        if not e.id.startswith("shell/9"):
            ctx.progress.record(e.id, passed=True, seconds=1)
    preso = ctx.by_id["shell/902"]
    assert ctx.para_continuar("shell").id == "shell/901"
    desenha(ctx, exercicio.abre(ctx, preso), ["echo sim"])
    #: Skipped, solved the others, and back at the start: another track.
    assert ctx.next_after(preso).id == "shell/903"
    correcao.avalia(ctx, ctx.by_id["shell/903"], inventados.CERTA, 1)
    assert ctx.next_after(ctx.by_id["shell/903"]).id == "shell/901"
    ctx.progress.record("shell/901", passed=True, seconds=1)
    for proposto in (ctx.next_after(ctx.by_id["shell/901"]),
                     ctx.para_continuar(), ctx.next_exercise()):
        assert proposto.id not in ("shell/902", "shell/903", "shell/901")
    #: With nothing else in the list, it is there all the same.
    assert ctx.next_exercise("shell").id == "shell/902"
    #: And once graded it is like the others.
    correcao.avalia(ctx, ctx.by_id["make/901"], "all:\n\ttrue\n", 1)
    assert "make/901" not in ctx.por_avaliar


@pytest.mark.parametrize("modo", ["ordem", "revisao", "aleatorio"])
def test_a_sessao_do_drill_tambem_o_deixa_para_o_fim(abre_ctx, modo):
    ctx = abre_ctx()
    conjunto = ctx.track("make")[:3]
    if modo == "revisao":
        for e in conjunto:
            ctx.progress.record(e.id, passed=True, seconds=1)
        ctx.progress._conn.execute(
            "UPDATE attempts SET at = at - 864000")
    sessao = respostas.Sessao(ctx.pasta)
    sessao.modo = modo
    ctx.por_avaliar = {conjunto[0].id}
    for _ in range(12):
        assert rendu.proximo(ctx, sessao, conjunto, conjunto[1]) \
            is conjunto[2]
    ctx.por_avaliar = {e.id for e in conjunto}
    assert rendu.proximo(ctx, sessao, conjunto, conjunto[1])


def test_no_modo_texto_nao_avaliado_sai_com_2_e_diz_como_saltar(
        abre_ctx, capsys):
    ctx = abre_ctx()
    e = ctx.by_id["shell/903"]
    respostas.prepara(ctx, ctx.pasta, e)
    respostas.resposta(ctx.pasta, e).write_text(inventados.CERTA)
    assert corre(ctx, "--grade") == 2
    dito = " ".join(capsys.readouterr().out.split())
    assert "Não conta como tentativa." in dito and "ft42 drill --next" in dito
    assert "Corrige `" not in dito
    assert ctx.progress.stats(e.id).attempts == 0


# ---------------------------------------------------------------------------
#  What can be imported
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, nada, podes", [
    ("pt", "sem imports", "podes importar: "),
    ("en", "no imports", "you can import: "),
    ("fr", "aucun import", "tu peux importer : ")])
def test_cada_exercicio_de_python_diz_o_que_se_importa(
        abre_ctx, monkeypatch, lang, nada, podes):
    """At 80x24, in all of them, and on the line that was already there: the
    statement starts and ends where it did."""
    ctx = abre_ctx(lang)
    vistos = 0
    for e in ctx.track("python"):
        vt = desenha(ctx, exercicio.abre(ctx, e))[0]
        quer = podes + ", ".join(e.allowed_imports) if e.allowed_imports \
            else nada
        assert vt.onde(f" · {quer}"), f"{e.id}\n{ecra(vt)}"
        with monkeypatch.context() as sem:
            sem.setattr(respostas, "o_que_importa", lambda _: "")
            antes = desenha(ctx, exercicio.abre(ctx, e))[0]
        #: Row by row the same, but for the end of that one.
        for com, sem_isto in zip(vt.linhas(), antes.linhas()):
            assert com.replace(f" · {quer}", "") == sem_isto, e.id
        assert quer[1:] + "." in respostas._enunciado(
            e, respostas.resposta(ctx.pasta, e), ctx.pasta)
        vistos += 1
    assert vistos == 216


def test_no_exame_o_enunciado_ja_o_diz(abre_ctx):
    ctx = abre_ctx()
    e = next(e for e in ctx.by_id.values() if e.id.startswith("exame-py/"))
    assert e.allowed_imports == () and respostas.o_que_importa(e) == ""
    assert "· sem imports" not in ecra(desenha(ctx, exercicio.abre(ctx, e))[0])


# ---------------------------------------------------------------------------
#  On a real terminal
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("cols", [40, 80])
def test_num_terminal_abrir_falhar_e_passar(tmp_path, cols):
    casa = tmp_path / ".ft42"
    casa.mkdir()
    (casa / "lang").write_text("pt\n")
    fora = ("COLUMNS", "LINES", "FT42_DIR", "FT42_WORK", "NO_COLOR")
    env = {k: v for k, v in os.environ.items() if k not in fora}
    env.update(HOME=str(tmp_path), TERM="xterm-256color",
               PYTHONDONTWRITEBYTECODE="1")
    alvo = tmp_path / "ft42-rendu/rendu/shell-901/notas.service"
    with Sessao(sys.executable, RAIZ / "tests" / "ft42_com_inventados.py",
                "shell", "901", env=env, cols=cols) as s:
        s.le()
        assert "Conserta este ficheiro" in " ".join(ecra(s.vt).split())
        assert alvo.read_text() == inventados.UNIDADE
        s.linha()
        assert "ainda está como veio" in " ".join(ecra(s.vt).split())
        alvo.write_text("[Service]\nExecStart=sleep 1\n")
        s.linha()
        assert s.vt.onde("✘") and s.vt.onde("comando"), ecra(s.vt)
        alvo.write_text(inventados.CERTA)
        s.linha()
        assert s.vt.onde("✔ correcto"), ecra(s.vt)
        #: The next one is the one without its program.
        s.linha("echo sim")
        assert "Não conta como tentativa." in " ".join(ecra(s.vt).split())
        assert s.vt.rolou == 0
        s.tecla("s\r")
        assert s.vt.onde("Outro serviço"), ecra(s.vt)
