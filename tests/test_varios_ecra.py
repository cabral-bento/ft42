"""An answer with several files, as the person sees it and in their folder.

One exercise of rank 02 is made to ask for three files, and the grader here is
a made-up one: what the real one says is in `test_varios_ficheiros`. On a 24x80
terminal, a whole round with a real process; the rest with the loop of the
application in this process. No file of the person's is lost or covered.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from ft42 import app, correcao, rendu, respostas, trabalho
from ft42.cli import build_parser
from ft42.core import cex, cpack, idioma, runner
from ft42.core.progress import Progress
from ft42.core.varios import SaiDaPasta, referencia
from ft42.core.verdict import Finding, Report, Severity
from ft42.prova import Prova
from ft42.ui.screen import Palette, display_width
from ft42.ui.exercicio import ResultadoExame, abre
from terminal24 import PROMPT, RAIZ, Sessao, desenha

LINGUAS = ("pt", "en", "fr")
EID, UM = "exame/020-first_word", "exame/020-fizzbuzz"
NOMES = ("lista.c", "lista.h", "soma.c")
CERTOS = {nome: f"certo {nome}\n" for nome in NOMES}
FALTA = {"pt": "falta", "en": "missing", "fr": "manque"}


class Corretor:
    """Fails and names what is missing; passes with «certo» in all of them."""

    def __init__(self, exercise) -> None:
        self.e = exercise

    def check(self, resposta) -> Report:
        if isinstance(resposta, str):
            resposta = {self.e.filename: resposta}
        faltam = [n for n in rendu.pedidos(self.e) if n not in resposta]
        maus = [n for n, t in resposta.items() if "certo" not in t]
        if not faltam and not maus:
            return Report(self.e.id, passed_cases=3, total_cases=3)
        titulo = f"falta o ficheiro {faltam[0]}" if faltam else \
            f"{maus[0]} não compila"
        return Report(self.e.id, total_cases=3, findings=[Finding(
            Severity.FAIL, titulo, why="o main precisa dele",
            fix="escreve-o", evidence="erro: x")])


def pede_tres(e, starter="") -> cex.CExercise:
    return dataclasses.replace(
        e, filename=NOMES[0], solution="int\tlista;\n", asked=(
            cex.CAsked("lista.h", "#ifndef LISTA_H\n#endif\n", starter),
            cex.CAsked("soma.c", "int\tsoma;\n")))


def instala(muda=setattr, starter="") -> None:
    """Also run by the process of the pseudo-terminal, before ft42."""
    muda(app.Context, "runner_for", lambda _, e: Corretor(e))
    aplica = app.Context._aplica_lingua

    def com_varios(ctx) -> None:
        ctx._originais = {**ctx._originais, "exame": [
            pede_tres(e, starter) if e.id == EID else e
            for e in ctx._originais["exame"]]}
        aplica(ctx)
    muda(app.Context, "_aplica_lingua", com_varios)


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    onde = tmp_path / "ft42-rendu"
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(onde))
    monkeypatch.setenv("VISUAL", _editor(tmp_path))
    return onde


@pytest.fixture
def abre_ctx(pasta, monkeypatch, tmp_path):
    with contextlib.ExitStack() as pilha:
        def cria(lang="pt", starter=""):
            idioma.define(lang)
            instala(monkeypatch.setattr, starter)
            return pilha.enter_context(app.Context(
                tmp_path / "p.db", palette=Palette(enabled=False), lang=lang))
        yield cria


def _editor(casa: Path) -> str:
    """An editor that writes a right answer, and notes which file it opened."""
    guiao = casa / "edita"
    guiao.write_text('#!/bin/sh\necho "$1" >> "$HOME/abertos"\n'
                     'echo "certo ${1##*/}" > "$1"\n')
    guiao.chmod(0o755)
    return str(guiao)


def escreve(onde: Path, **textos) -> None:
    """`lista_c="..."` in `lista.c`."""
    onde.mkdir(parents=True, exist_ok=True)
    for nome, texto in textos.items():
        (onde / re.sub("_([ch])$", r".\1", nome)).write_text(texto)


def certos(onde: Path) -> None:
    onde.mkdir(parents=True, exist_ok=True)
    for nome, texto in CERTOS.items():
        (onde / nome).write_text(texto)


def conteudo(onde: Path) -> dict:
    return {p.relative_to(onde).as_posix(): p.read_text()
            for p in sorted(onde.rglob("*")) if p.is_file()}


def tentativas(ctx, eid=EID) -> list:
    return [p for (p,) in ctx.progress._conn.execute(
        "SELECT passed FROM attempts WHERE exercise = ? ORDER BY id", (eid,))]


def estados(vt) -> list[str]:
    """What the list on the card says of each file, in order."""
    ditos = [re.search(rf"\d   {re.escape(nome)} +(\S+)$", linha)
             for nome in NOMES for linha in vt.linhas()]
    return [d[1] for d in ditos if d]


def drill(ctx, capsys, *args) -> tuple[int, str]:
    capsys.readouterr()
    codigo = rendu.cmd_rendu(ctx, build_parser().parse_args(["drill", *args]))
    return codigo, " ".join(capsys.readouterr().out.split())


# ===========================================================================
#  A whole round, on a terminal
# ===========================================================================


def _processo(casa: Path, *args, **como) -> Sessao:
    programa = ("import sys; sys.path[:0] = sys.argv.pop(1).split(':'); "
                "import test_varios_ecra as t; t.instala(); "
                "from ft42.cli import main; sys.exit(main())")
    fora = ("COLUMNS", "LINES", "FT42_DIR", "NO_COLOR")
    env = {k: v for k, v in os.environ.items() if k not in fora}
    env.update(HOME=str(casa), TERM="xterm-256color", VISUAL=_editor(casa),
               FT42_WORK=str(casa / "ft42-rendu"), PYTHONDONTWRITEBYTECODE="1")
    #: `pytest` may live in the user's packages, and the home is another one.
    onde = ":".join(map(str, (RAIZ / "src", RAIZ / "tests",
                              Path(pytest.__file__).parents[1])))
    return Sessao(sys.executable, "-c", programa, onde, *args, env=env, **como)


def no_fim(vt) -> bool:
    return vt.linha_do_cursor() == PROMPT


def com(*ditos):
    """The screen is drawn, and the list says this of each file."""
    return lambda vt: no_fim(vt) and estados(vt) == list(ditos)


def test_a_volta_inteira_num_terminal(tmp_path):
    """Open, fail because one is missing, fix it, pass, review from scratch."""
    onde = tmp_path / "ft42-rendu" / "rendu" / "first_word"
    with _processo(tmp_path, "--lang", "pt", "drill") as s:
        assert s.le()
        assert s.vt.rolou == 0 and estados(s.vt) == ["falta"] * 3
        assert s.vt.onde("~/ft42-rendu/rendu/first_word")
        assert not s.vt.onde("first_word/lista.c")
        assert s.linha("e", pronto=com("está", "falta", "falta"))
        assert s.linha("3", pronto=com("está", "falta", "está"))
        assert s.linha(pronto=lambda vt: no_fim(vt) and vt.onde(" ✘ "))
        assert s.vt.onde("✘ falta o ficheiro lista.h") and s.vt.rolou == 0
        assert s.vt.onde("~/ft42-rendu/rendu/first_word")
        assert estados(s.vt) == ["está", "falta", "está"]
        assert s.linha(pronto=lambda vt: no_fim(vt) and vt.onde(
            "Os ficheiros são os mesmos da última correção"))
        #: With the arrows: down to the first, once more to the second.
        assert s.tecla("\x1b[B") and s.tecla("\x1b[B")
        assert s.linha(pronto=com("está", "está", "está"))
        #: The mark is gone: this enter grades, and does not open it again.
        assert s.linha(pronto=lambda vt: no_fim(vt) and vt.onde("✔ Certo: "))
        assert not s.linha("q") and s.fecha() == 0
    assert [Path(p).name for p in (tmp_path / "abertos").read_text().split()] \
        == ["lista.c", "soma.c", "lista.h"]
    assert conteudo(onde) == CERTOS

    with Progress(tmp_path / ".ft42" / "progress.db") as base:
        base._conn.execute("UPDATE attempts SET at = at - 864000")
        base._conn.commit()
    with _processo(tmp_path, "--lang", "pt", "drill", "--review") as s:
        assert s.le(com("falta", "falta", "falta")) and s.vt.rolou == 0
        #: The path is cut where the line ends, and depends on the folder.
        assert "first_word.old" in "".join(map(str.strip, s.vt.linhas()))
        assert s.linha("1", pronto=com("está", "falta", "falta"))
        assert s.linha(pronto=lambda vt: no_fim(vt) and vt.onde(" ✘ "))
    assert conteudo(onde) == {"lista.c": CERTOS["lista.c"]}
    assert conteudo(onde.with_name("first_word.old")) == CERTOS


def test_rever_comeca_do_zero_e_guarda_a_antiga(abre_ctx, pasta, capsys):
    ctx = abre_ctx()
    onde = pasta / "rendu" / "first_word"
    certos(onde)
    escreve(onde, notas_txt="minhas", teste_c="int main;")
    antes = conteudo(onde)
    ctx.progress.record(EID, passed=True, seconds=1.0)
    ctx.progress._conn.execute("UPDATE attempts SET at = at - 864000")
    no = onde.stat().st_ino
    codigo, saiu = drill(ctx, capsys, "--review", "--status")
    assert codigo == 0 and str(onde) + ".old" in saiu
    #: Not even the folder changes: there may be a terminal in it.
    assert onde.stat().st_ino == no and conteudo(onde) == {}
    assert conteudo(onde.with_name("first_word.old")) == antes
    assert saiu.count(" falta") == 3

    escreve(onde, lista_c="a meio\n")
    drill(ctx, capsys, "--review", "--status")
    assert conteudo(onde) == {"lista.c": "a meio\n"}, "o que se revê fica"


# ===========================================================================
#  The folder
# ===========================================================================


def _de_lado(ctx, pasta) -> Path | None:
    e = ctx.by_id[EID]
    return respostas._comeca_do_zero(e, respostas.resposta(pasta, e))


def test_uma_mudanca_cortada_a_meio_acaba_na_mesma_pasta(
        abre_ctx, pasta, monkeypatch):
    ctx = abre_ctx(starter="#pragma once\n")
    e, onde = ctx.by_id[EID], pasta / "rendu" / "first_word"
    certos(onde)
    escreve(onde, extra_c="extra")
    antes, muda, feitas = conteudo(onde), os.rename, []

    def corta(de, para):
        if len(feitas) == 3:
            raise KeyboardInterrupt
        feitas.append(muda(de, para))
    monkeypatch.setattr(trabalho.os, "rename", corta)
    with pytest.raises(KeyboardInterrupt):
        _de_lado(ctx, pasta)
    monkeypatch.setattr(trabalho.os, "rename", muda)
    #: Meanwhile the exercise was opened, and a new file written.
    respostas.poe_os_iniciais(e, respostas.resposta(pasta, e))
    escreve(onde, lista_c="novo")

    lado = onde.with_name("first_word.old")
    assert _de_lado(ctx, pasta) == lado
    assert conteudo(lado) == {**antes, "lista-2.c": "novo"}
    assert conteudo(onde) == {"lista.h": "#pragma once\n"}
    assert _de_lado(ctx, pasta) is None, "só há o que o ft42 lá pôs"
    certos(onde)
    assert _de_lado(ctx, pasta) == onde.with_name("first_word.old-2")
    assert conteudo(lado) == {**antes, "lista-2.c": "novo"}
    #: Cut, and then the folder deleted: it ends, and the folder is back.
    (lado / trabalho.A_MEIO).touch()
    shutil.rmtree(onde)
    assert _de_lado(ctx, pasta) == lado and conteudo(onde) == {}
    assert not (lado / trabalho.A_MEIO).exists()


def test_se_o_lado_desaparece_nao_diz_que_guardou(tmp_path, monkeypatch):
    """What is still in the folder was not put anywhere."""
    onde, muda = tmp_path / "lista", os.rename
    certos(onde)

    def sem_lado(de, para):
        shutil.rmtree(Path(para).parent)
        muda(de, para)
    monkeypatch.setattr(trabalho.os, "rename", sem_lado)
    with pytest.raises(FileNotFoundError):
        trabalho.poe_a_pasta_de_lado(onde)
    assert conteudo(onde) == CERTOS


def test_basta_um_dos_ficheiros_mexido(abre_ctx, pasta):
    """After it passed, one saved file is a new answer."""
    ctx = abre_ctx()
    e, onde = ctx.by_id[EID], pasta / "rendu" / "first_word"
    certos(onde)
    ctx.progress.record(EID, passed=True, seconds=1.0)
    passou = ctx.progress.last_pass(EID)
    for nome in NOMES:
        os.utime(onde / nome, (passou - 60, passou - 60))
    sessao = SimpleNamespace(pasta=pasta)
    assert not respostas._mexida(ctx, sessao, e)
    os.utime(onde / "soma.c", (passou + 60, passou + 60))
    assert respostas._mexida(ctx, sessao, e)


def test_os_iniciais_que_faltam_e_nunca_por_cima(abre_ctx, pasta):
    ctx = abre_ctx(starter="#pragma once\n")
    e, onde = ctx.by_id[EID], pasta / "rendu" / "first_word"
    #: From when the exercise asked for one file only.
    escreve(onde, lista_c="de antes\n")
    vistos = desenha(ctx, abre(ctx, e), ("b",))
    assert estados(vistos[0]) == ["está", "está", "falta"]
    assert conteudo(onde) == {"lista.c": "de antes\n",
                              "lista.h": "#pragma once\n"}
    (onde / "lista.h").write_text("meu\n")
    (onde / "lista.c").unlink()
    desenha(ctx, abre(ctx, e), ("",))
    assert conteudo(onde) == {"lista.h": "meu\n"}
    #: Deleted with the screen open, enter does not bring it back.
    escreve(onde, lista_c="certo", soma_c="certo")
    ecra = desenha(ctx, abre(ctx, e), ((onde / "lista.h").unlink, ""))[-1]
    assert ecra.onde("✘ falta o ficheiro lista.h")
    #: And opening it does.
    desenha(ctx, abre(ctx, e))
    assert (onde / "lista.h").read_text() == "#pragma once\n"


def test_o_subject_txt_lista_os_ficheiros_e_atualiza_se(abre_ctx, pasta):
    ctx = abre_ctx()
    e, um = ctx.by_id[EID], ctx.by_id[UM]
    respostas.prepara(ctx, pasta, dataclasses.replace(e, asked=()))
    assert not respostas.preparado(pasta, e), "agora pede mais"
    assert respostas.prepara(ctx, pasta, e) is None
    texto = (pasta / "subject" / "subject.txt").read_text()
    assert f"{pasta / 'rendu' / 'first_word'}\n    lista.c\n    lista.h\n" \
           "    soma.c\n" in texto
    assert respostas.preparado(pasta, e) and not respostas.preparado(pasta, um)


def test_o_que_veio_nao_conta_como_tentativa(abre_ctx, pasta, capsys):
    ctx = abre_ctx(starter="#pragma once\n")
    e, onde = ctx.by_id[EID], pasta / "rendu" / "first_word"
    dentro = " ".join(desenha(ctx, abre(ctx, e), (
        "", (onde / "lista.h").unlink, "",
        lambda: escreve(onde, soma2_c="x"), ""))[1].linhas())
    assert "ainda estão como vieram" in dentro
    vazio = desenha(ctx, abre(ctx, e), ((onde / "lista.h").unlink, ""))[-1]
    dito = " ".join(vazio.linhas())
    assert "não há nenhum destes ficheiros" in dito
    assert "Não é pedido, não foi usado: soma2.c." in dito
    codigo, saiu = drill(ctx, capsys, "--grade")
    assert codigo == 2 and "cria os ficheiros em" in saiu
    assert "soma2.c" in saiu and not tentativas(ctx)
    #: Without the main one there is an answer all the same.
    escreve(onde, soma_c="certo")
    codigo, saiu = drill(ctx, capsys, "--grade")
    assert codigo == 1 and "falta o ficheiro lista.c" in saiu
    assert tentativas(ctx) == [0]


def test_uma_ligacao_para_fora_diz_se_e_nao_conta(abre_ctx, pasta, capsys,
                                                  tmp_path):
    ctx = abre_ctx(starter="#pragma once\n")
    e, onde = ctx.by_id[EID], pasta / "rendu" / "first_word"
    (tmp_path / "segredo").write_text("SEGREDO")
    certos(onde)
    (onde / "lista.h").unlink()
    (onde / "lista.h").symlink_to(tmp_path / "segredo")
    ecra = desenha(ctx, abre(ctx, e), ("",))[-1]
    dito = " ".join(ecra.linhas())
    assert "`" not in dito and "lista.h é uma ligação para fora" in dito
    codigo, saiu = drill(ctx, capsys, "--grade")
    assert codigo == 2 and "é uma ligação para fora" in saiu
    assert "SEGREDO" not in dito + saiu and not tentativas(ctx)
    #: Nothing is written through one either.
    (onde / "lista.h").unlink()
    (onde / "lista.h").symlink_to(tmp_path / "novo")
    desenha(ctx, abre(ctx, e))
    assert not (tmp_path / "novo").exists()


def test_um_ficheiro_a_mais_diz_se_ao_falhar_e_ao_passar(abre_ctx, pasta,
                                                         capsys):
    ctx = abre_ctx()
    e, onde = ctx.by_id[EID], pasta / "rendu" / "first_word"
    certos(onde)
    escreve(onde, soma_c="mau")
    (onde / "mau\x1b[2J.c").write_text("x")
    vistos = desenha(ctx, abre(ctx, e), (
        "", lambda: certos(onde), lambda: escreve(onde, a_c="", b_c="", c_c=""),
        ""))
    dito = " ".join(vistos[1].linhas())
    assert vistos[1].onde("✘ soma.c não compila")
    assert r"não foi usado: mau\x1b[2J.c." in dito
    dito = " ".join(vistos[2].linhas())
    assert "✔ Certo: " in dito and "não foram usados: a.c, b.c, c.c" in dito
    assert "e mais 1." in dito
    codigo, saiu = drill(ctx, capsys, "--grade")
    assert codigo == 2, "o ecrã já foi para o seguinte"


# ===========================================================================
#  `--watch`, the exam, the solution
# ===========================================================================


def test_vigia_espera_por_todos(abre_ctx, pasta, capsys, monkeypatch):
    ctx = abre_ctx()
    onde = pasta / "rendu" / "first_word"
    passos = iter((
        lambda: escreve(onde, lista_c="certo"), lambda: None,
        lambda: escreve(onde, lista_h="certo"),
        lambda: escreve(onde, soma_c="mau"), lambda: None,
        lambda: (escreve(onde, soma_c="certo"), tentativas(ctx) == [0]
                 or pytest.fail("só o terceiro conta")),
    ))
    monkeypatch.setattr(rendu.time, "sleep", lambda _: next(passos)())
    drill(ctx, capsys, "--status")
    corrida = rendu._Corrida(ctx, respostas.Sessao(ctx.pasta),
                             rendu._conjunto(ctx, "exame", "02"),
                             ctx.by_id[EID])
    capsys.readouterr()
    assert rendu.vigia(corrida, voltas=6) == 0
    saiu = capsys.readouterr().out
    assert tentativas(ctx) == [0, 1]
    assert saiu.count("Corrijo quando houver todos") == 3
    assert "falta: lista.h, soma.c." in saiu


def _exame(ctx, capsys) -> Path:
    prova = Prova.comeca(ctx, ctx.pasta, "02", 180)
    ficheiro = ctx.pasta / ".exame.json"
    dados = json.loads(ficheiro.read_text())
    dados["exercicios"][0] = EID
    ficheiro.write_text(json.dumps(dados))
    assert drill(ctx, capsys, "--exam", "--status")[0] == 0
    return ctx.pasta / prova.respostas / "first_word"


def test_a_resposta_do_exame_vai_para_o_treino_inteira(abre_ctx, pasta,
                                                       capsys):
    ctx = abre_ctx()
    e, do_exame = ctx.by_id[EID], _exame(ctx, capsys)
    treino = pasta / "rendu" / "first_word"
    prova = Prova.le(pasta)
    assert not respostas.leva_para_treino(ctx, prova, EID), "não há nada"
    #: Without the main one: it is an answer.
    escreve(do_exame, lista_h="h\r\n", soma_c="s")
    assert drill(ctx, capsys, "--grade")[0] == 1
    prova.termina()
    ecra = desenha(ctx, ResultadoExame(prova), ("",))[-1]
    assert estados(ecra) == ["falta", "está", "está"]
    assert "está nestes ficheiros" in " ".join(ecra.linhas())
    assert conteudo(treino) == conteudo(do_exame)
    assert (treino / "lista.h").read_bytes() == b"h\r\n"

    #: Anything there is the person's: nothing of the exam's goes in.
    shutil.rmtree(treino)
    escreve(treino, notas_txt="minhas")
    ecra = desenha(ctx, ResultadoExame(prova), ("",))[-1]
    assert "Já tinhas aqui uma resposta" in " ".join(ecra.linhas())
    assert conteudo(treino) == {"notas_txt": "minhas"}
    assert not respostas.leva_para_treino(ctx, prova, EID)
    assert sorted(os.listdir(pasta / "rendu")) == ["first_word"]
    assert e.asked


def test_a_copia_do_exame_cortada_nao_deixa_metade(abre_ctx, pasta, capsys,
                                                   monkeypatch, tmp_path):
    ctx = abre_ctx()
    do_exame = _exame(ctx, capsys)
    certos(do_exame)
    prova, poe, postos = Prova.le(pasta), respostas._poe_se_nao_houver, []

    def cheio(alvo, dados):
        if postos:
            raise OSError(28, "No space left on device", str(alvo))
        postos.append(alvo)
        return poe(alvo, dados)
    monkeypatch.setattr(respostas, "_poe_se_nao_houver", cheio)
    with pytest.raises(OSError):
        respostas.leva_para_treino(ctx, prova, EID)
    assert postos and not os.listdir(pasta / "rendu")
    monkeypatch.setattr(respostas, "_poe_se_nao_houver", poe)
    (do_exame / "soma.c").unlink()
    (do_exame / "soma.c").symlink_to(tmp_path / "abertos")
    with pytest.raises(SaiDaPasta):
        respostas.leva_para_treino(ctx, prova, EID)
    assert not os.listdir(pasta / "rendu")


def test_a_solucao_tem_o_nome_por_cima_de_cada_ficheiro(abre_ctx, pasta):
    ctx = abre_ctx()
    ecra = abre(ctx, ctx.by_id[EID])
    ecra.pedida = True
    canvas = ctx.canvas()
    ecra.draw(ctx, canvas)
    assert "\n  lista.c\n    int\tlista;\n\n  lista.h\n    #ifndef LISTA_H\n" \
           "    #endif\n\n  soma.c\n    int\tsoma;\n" \
        in "\n".join(linha.rstrip() for linha in canvas.lines) + "\n"


def test_o_resumo_de_varios_nao_depende_da_ordem(abre_ctx):
    ctx = abre_ctx()
    e = ctx.by_id[EID]
    um = correcao._resumo(e, {"a.c": "1", "b.c": "2"})
    assert um == correcao._resumo(e, {"b.c": "2", "a.c": "1"})
    assert len({um, correcao._resumo(e, {"a.c": "2", "b.c": "1"}),
                correcao._resumo(e, {"a.c": "1"}),
                correcao._resumo(e, {"a.c": "1", "c.c": "2"})}) == 4


@pytest.mark.parametrize("lingua", LINGUAS)
def test_a_40_colunas_cabe_tudo(abre_ctx, pasta, lingua):
    ctx = abre_ctx(lingua)
    e, onde = ctx.by_id[EID], pasta / "rendu" / "first_word"
    vistos = desenha(ctx, abre(ctx, e), (
        "", "2", "7", "", lambda: certos(onde),
        lambda: escreve(onde, a_c=""), ""), cols=40)
    assert estados(vistos[0]) == [FALTA[lingua]] * 3
    print("\n".join(vistos[2].linhas()))
    assert estados(vistos[2])[1] != FALTA[lingua]
    assert vistos[4].onde("✘ falta o ficheiro lista.c")
    assert re.search(r"✔ (Certo|Correct|Juste) ?: ", vistos[-1].linhas()[2])
    for vt in vistos:
        print("\n".join(vt.linhas()))
        assert vt.rolou == 0
        assert all(display_width(linha) <= 40 for linha in vt.linhas())


# ===========================================================================
#  With one file, nothing changed
# ===========================================================================


def test_um_ficheiro_fica_igual_na_pasta_na_base_e_no_ecra(abre_ctx, pasta,
                                                           monkeypatch):
    """The folder and the database byte by byte, written here by hand, and no
    text of the several files on the screens."""
    ctx = abre_ctx()
    e = ctx.by_id[UM]
    onde = pasta / "rendu" / "fizzbuzz"
    vistos = desenha(ctx, abre(ctx, e), (
        "", "2", lambda: escreve(onde, fizzbuzz_c="mau\r\n", outro_c="x"),
        "", "", lambda: escreve(onde, fizzbuzz_c="certo\n"), ""))
    assert conteudo(onde) == {"fizzbuzz.c": "certo\n", "outro.c": "x"}
    ditos = [" ".join(" ".join(vt.linhas()).split()) for vt in vistos]
    assert " Ficheiro ~/ft42-rendu/rendu/fizzbuzz/fizzbuzz.c " in ditos[0]
    assert "Ainda não há resposta: esse ficheiro não existe." in ditos[1]
    assert "A resposta não se escreve aqui: escreve-a no ficheiro" in ditos[2]
    assert "O ficheiro é o mesmo da última correção" in ditos[4]
    for dito in ditos:
        assert "ficheiros:" not in dito and "outro.c" not in dito
        assert not re.search(r"\b(está|falta)\b  ", dito)
    linhas = ctx.progress._conn.execute(
        "SELECT passed, detail FROM attempts WHERE exercise = ? ORDER BY id",
        (UM,)).fetchall()
    assert [tuple(linha) for linha in linhas] == [
        (0, "sha256:" + hashlib.sha256(b"mau\n").hexdigest()),
        (1, "sha256:" + hashlib.sha256(b"certo\n").hexdigest())]

    respostas.prepara(ctx, pasta, e)
    texto = (pasta / "subject" / "subject.txt").read_bytes()
    assert texto.decode() == (
        f"{e.title}\n\n{e.statement.strip()}\n\n" + "-" * 80
        + f"\nEscreve a resposta em: {onde / 'fizzbuzz.c'}\n"
        + "Funções permitidas: " + ", ".join(e.allowed) + "\n"
        + "Para corrigir: enter no ft42, ou `ft42 drill --grade`.\n")
    assert (pasta / "subject" / ".ft42.json").read_text() == json.dumps({
        "id": UM, "resposta": "rendu/fizzbuzz/fizzbuzz.c",
        "escritos": {"subject.txt": hashlib.sha256(texto).hexdigest()}},
        indent=1) + "\n"

    ctx.progress._conn.execute("UPDATE attempts SET at = at - 864000")
    lado = respostas._comeca_do_zero(e, respostas.resposta(pasta, e))
    assert conteudo(onde) == {"fizzbuzz.old.c": "certo\n", "outro.c": "x"}
    assert lado == onde / "fizzbuzz.old.c"


# ===========================================================================
#  With the grader of ft42
# ===========================================================================


@pytest.mark.skipif(not runner.tool_available("cc"), reason="needs cc")
def test_com_o_corretor_a_serio(pasta, tmp_path, monkeypatch, capsys):
    """The files on the disk reach the real grader, and its words come back."""
    a_serio = {e.id: e for e in cpack.load_exercises(
        Path(__file__).parent / "dados" / "varios_ficheiros.toml")}
    lista = dataclasses.replace(a_serio["prova/lista"], id=EID)
    aplica = app.Context._aplica_lingua

    def com_a_lista(ctx) -> None:
        ctx._originais = {**ctx._originais, "exame": [
            lista if e.id == EID else e for e in ctx._originais["exame"]]}
        aplica(ctx)
    monkeypatch.setattr(app.Context, "_aplica_lingua", com_a_lista)
    idioma.define("pt")
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang="pt") as ctx:
        ctx.progress.record(UM, passed=True, seconds=1.0)
        textos = referencia(ctx.by_id[EID])
        onde = respostas.resposta(pasta, ctx.by_id[EID]).parent
        assert drill(ctx, capsys, "--status")[0] == 0
        onde.mkdir(parents=True, exist_ok=True)
        assert respostas.em_subject(pasta)[0] == EID

        for nome in ("lista.c", "soma.c"):
            (onde / nome).write_text(textos[nome])
        codigo, saiu = drill(ctx, capsys, "--grade")
        assert codigo == 1 and "Falta um ficheiro pedido: `lista.h`" in saiu

        (onde / "lista.h").write_text(textos["lista.h"])
        (onde / "soma.c").write_text('#include "lista.h"\n')
        codigo, saiu = drill(ctx, capsys, "--grade")
        assert codigo == 1 and "Nenhum dos teus ficheiros tem `soma`" in saiu

        (onde / "soma.c").write_text(textos["soma.c"])
        assert drill(ctx, capsys, "--grade")[0] == 0
        assert tentativas(ctx) == [0, 0, 1]
