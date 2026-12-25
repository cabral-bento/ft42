"""Doing it again proves something, and what went wrong can be read.

Review starts without the old answer (D19); the solution is offered, and closes
again (D20); an error is not in red letters, and the logo says «ft42» (D9); and
`--grade` only says «failed» about an answer it graded.
"""

from __future__ import annotations

import errno
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from ft42 import app, rendu, respostas
from ft42.core.progress import Progress
from ft42.ui import screens, tema
from ft42.ui.screen import Palette
from terminal24 import RAIZ, ft42

CERTO = "int\tft_strlen(char *str)\n{\n\tint\ti;\n\n\ti = 0;\n" \
        "\twhile (str[i])\n\t\ti++;\n\treturn (i);\n}\n"
EXERCICIO = "exame/020-ft_strlen"
ALVO = "ft42-rendu/rendu/ft_strlen/ft_strlen.c"


@pytest.fixture()
def casa(tmp_path):
    (tmp_path / ".ft42").mkdir()
    (tmp_path / ".ft42" / "lang").write_text("pt\n")
    return tmp_path


def corre(casa: Path, *args):
    fora = ("COLUMNS", "LINES", "FT42_DIR", "FT42_WORK")
    env = {k: v for k, v in os.environ.items() if k not in fora}
    return subprocess.run(
        [sys.executable, RAIZ / "bin" / "ft42", *args], cwd=casa,
        env={**env, "HOME": str(casa), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)


def tentativas(casa: Path) -> int:
    with Progress(casa / ".ft42" / "progress.db") as progresso:
        return progresso.stats(EXERCICIO).attempts


def passou_ha_dias(casa: Path) -> Path:
    ha = time.time() - 10 * 86400
    with Progress(casa / ".ft42" / "progress.db") as progresso:
        progresso.record(EXERCICIO, passed=True)
        progresso._conn.execute("UPDATE attempts SET at = ?", (ha,))
        progresso._conn.commit()
    alvo = casa / ALVO
    alvo.parent.mkdir(parents=True)
    alvo.write_text(CERTO)
    os.utime(alvo, (ha, ha))
    return alvo


@pytest.mark.parametrize("sessao", [False, True], ids=["nova", "de antes"])
def test_rever_sem_escrever_nada_nao_passa(casa, sessao):
    alvo = passou_ha_dias(casa)
    if sessao:  # one of the version before, already at this exercise
        (casa / "ft42-rendu" / ".sessao.json").write_text(json.dumps({
            "trilho": "exame", "rank": "02", "actual": EXERCICIO,
            "modo": "revisao"}))
    antiga = alvo.with_name("ft_strlen.old.c")
    for _ in range(2):
        feito = corre(casa, "drill", "--review", "--grade")
        assert feito.returncode == 2, feito.stdout + feito.stderr
        assert not alvo.exists() and antiga.read_text() == CERTO
    alvo.write_text("a meio\n")
    assert corre(casa, "drill", "--review", "--status").returncode == 0
    assert alvo.read_text() == "a meio\n"  # coming back is not starting over
    alvo.write_text(CERTO)
    assert corre(casa, "drill", "--review", "--grade").returncode == 0
    assert tentativas(casa) == 2 and antiga.read_text() == CERTO


def passam_dias(casa: Path, dias: float = 10) -> None:
    """The same as waiting: everything that has a date gets older."""
    with Progress(casa / ".ft42" / "progress.db") as progresso:
        progresso._conn.execute("UPDATE attempts SET at = at - ?",
                                (dias * 86400,))
        progresso._conn.commit()
    for f in (casa / "ft42-rendu").rglob("*"):
        quando = f.stat().st_mtime - dias * 86400
        os.utime(f, (quando, quando))
    sessao = casa / "ft42-rendu" / ".sessao.json"
    dados = json.loads(sessao.read_text())
    if "desde" in dados:
        dados["desde"] -= dias * 86400
        sessao.write_text(json.dumps(dados))


def test_um_relogio_adiantado_nao_deixa_a_revisao_aberta(casa):
    """The clock was a year ahead when it started, and then was put right."""
    alvo = passou_ha_dias(casa)
    assert corre(casa, "drill", "--review", "--grade").returncode == 2
    alvo.write_text(CERTO)
    assert corre(casa, "drill", "--review", "--grade").returncode == 0
    passam_dias(casa)
    sessao = casa / "ft42-rendu" / ".sessao.json"
    dados = json.loads(sessao.read_text())
    dados["desde"] += 365 * 86400
    sessao.write_text(json.dumps(dados))
    assert corre(casa, "drill", "--review", "--grade").returncode == 2


@pytest.mark.parametrize("onde", ["no drill", "no menu"])
def test_rever_pela_segunda_vez_tambem_comeca_do_zero(casa, onde):
    """With the session still at that exercise, and solved wherever it was."""
    alvo = passou_ha_dias(casa)
    assert corre(casa, "drill", "--review", "--grade").returncode == 2
    alvo.write_text(CERTO)
    if onde == "no drill":
        assert corre(casa, "drill", "--review", "--grade").returncode == 0
    else:
        with Progress(casa / ".ft42" / "progress.db") as progresso:
            progresso.record(EXERCICIO, passed=True)
    passam_dias(casa)
    antes = tentativas(casa)
    for _ in range(2):
        feito = corre(casa, "drill", "--review", "--grade")
        assert feito.returncode == 2, feito.stdout + feito.stderr
    assert not alvo.exists() and tentativas(casa) == antes
    assert alvo.with_name("ft_strlen.old-2.c").read_text() == CERTO


def test_gravar_outra_vez_depois_de_passar_nao_e_rever(casa):
    alvo = passou_ha_dias(casa)
    corre(casa, "drill", "--review", "--grade")
    alvo.write_text(CERTO)
    assert corre(casa, "drill", "--review", "--grade").returncode == 0
    alvo.write_text(CERTO)  # after the pass, and nothing new in it
    passam_dias(casa)
    assert corre(casa, "drill", "--review", "--grade").returncode == 2


def test_disco_cheio_ao_rever_diz_onde_ficou_a_resposta(casa, capsys,
                                                       monkeypatch):
    alvo = passou_ha_dias(casa)

    def cheio(_):
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), "x")

    with app.Context(casa / ".ft42" / "progress.db", palette=Palette(False),
                     width=80, lang="pt") as ctx:
        ctx.pasta = casa / "ft42-rendu"
        sessao, exercicio = respostas.Sessao(ctx.pasta), ctx.by_id[EXERCICIO]
        sessao.modo = "revisao"
        monkeypatch.setattr(respostas.Sessao, "guarda", cheio)
        with pytest.raises(OSError):
            rendu._Corrida(ctx, sessao, [exercicio],
                           exercicio).muda_para(exercicio)
    antiga = alvo.with_name("ft_strlen.old.c")
    assert antiga.read_text() == CERTO
    assert str(antiga) in capsys.readouterr().out


def test_uma_revisao_a_meio_na_versao_anterior_fica_como_esta(casa):
    alvo = passou_ha_dias(casa)
    (casa / "ft42-rendu" / ".sessao.json").write_text(json.dumps({
        "trilho": "exame", "rank": "02", "actual": EXERCICIO,
        "modo": "revisao"}))
    alvo.write_text("a meio\n")
    feito = corre(casa, "drill", "--review", "--status")
    assert feito.returncode == 0 and "ft_strlen" in feito.stdout
    assert alvo.read_text() == "a meio\n"
    assert not alvo.with_name("ft_strlen.old.c").exists()


@pytest.mark.skipif(not os.geteuid(), reason="root reads everything")
@pytest.mark.parametrize("como", ["ciclo", "pasta trancada", "tudo trancado"])
def test_nao_ler_a_resposta_nao_e_chumbar(casa, como):
    assert corre(casa, "drill", "--status").returncode == 0
    marcador = casa / "ft42-rendu" / "subject" / ".ft42.json"
    alvo = casa / "ft42-rendu" / json.loads(marcador.read_text())["resposta"]
    fechado = casa / "ft42-rendu" if como == "tudo trancado" else alvo.parent
    if como == "ciclo":
        alvo.symlink_to(alvo.name)
    else:
        alvo.write_text(CERTO)
        fechado.chmod(0)
    try:
        feito = corre(casa, "drill", "--grade")
    finally:
        fechado.chmod(0o755)
    dito = " ".join((feito.stdout + feito.stderr).split())
    assert feito.returncode == 2, dito
    porque = errno.ELOOP if como == "ciclo" else errno.EACCES
    assert os.strerror(porque) in dito


@pytest.mark.parametrize("lang,ve,fecha", [
    ("pt", "ver a solução", "h fechar a solução"),
    ("en", "see the solution", "h close the solution"),
    ("fr", "voir la solution", "h fermer la solution")])
def test_a_solucao_oferece_se_e_volta_a_fechar(casa, lang, ve, fecha):
    solucao = "solu"
    with app.Context(casa / ".ft42" / "progress.db", lang=lang) as ctx:
        solucao = ctx.by_id["shell/001"].solution.splitlines()[0]
        for _ in range(3):
            ctx.progress.record("shell/001", passed=False)
        rotulo = f"    {solucao}"

    def aberta(s) -> bool:
        return any(linha == rotulo for linha in s.vt.linhas())

    def vista() -> bool:
        with Progress(casa / ".ft42" / "progress.db") as progresso:
            return progresso.was_revealed("shell/001")

    with ft42("--lang", lang, "shell", "shell/001", home=casa) as s:
        assert s.le() and not aberta(s)
        s.linha("h")
        assert s.vt.onde(f"y {ve}") and not aberta(s) and not vista()
        s.linha("y")
        assert aberta(s) and vista(), "\n".join(s.vt.linhas())
        assert s.vt.onde(fecha), "\n".join(s.vt.linhas())
        s.linha("h")
        assert not aberta(s), "\n".join(s.vt.linhas())
        s.linha("h")
        s.linha("y")
        assert aberta(s)


def test_uma_resposta_nova_fecha_a_solucao(casa, monkeypatch):
    with app.Context(casa / "p.db", palette=Palette(False), width=80,
                     lang="pt") as ctx:
        exercicio = ctx.by_id["shell/001"]
        for _ in range(3):
            ctx.progress.record(exercicio.id, passed=False)
        ecra = screens.Exercise(exercicio)
        ecra._pista(ctx).pergunta.sim(ctx)
        assert ecra.pedida
        ecra._submit(ctx, "false")
        assert not ecra.pedida


def test_um_erro_nao_se_escreve_a_vermelho():
    cor = Palette(True)
    for dito in ("✘ saída diferente", " ✘ saída diferente"):
        for posto in (cor.red(dito), cor.red(cor.bold(dito))):
            vermelho = "".join(re.findall(r"\x1b\[31m(.*?)\x1b\[0m", posto))
            assert vermelho.strip() == "✘", repr(posto)
            assert "\x1b[1m saída diferente\x1b[0m" in posto
    assert "\x1b[31m" not in cor.red("texto sem marca")


def test_o_logotipo_diz_42():
    """The «2» was the «3» of the same letters."""
    assert [linha[9:] for linha in tema.LOGO] == ["┏━┓", "┏━┛", "┗━╸"]
    assert {len(linha) for linha in tema.LOGO} == {12}


def test_cada_linha_do_menu_tem_o_seu_icone(casa):
    with app.Context(casa / "p.db", palette=Palette(False), lang="pt") as ctx:
        nomes = {linha[0] for linha in screens.Home()._rows(ctx)}
        assert nomes == set(tema.NERD.icones)
