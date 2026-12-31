"""The progress is the learner's, and an update never costs them any of it.

What opens an old database is `core/migra.py`. Here it is in use, the disk is
full, a step fails halfway, two ft42 open together, and an ft42 older or newer
than this one is on the same file.
"""

from __future__ import annotations

import contextlib
import errno
import importlib.util
import json
import os
import shlex
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from aluno_de_antes import DADOS, abre as abre_o_ft42, corre, monta
from ft42 import app, correcao, prova, respostas
from ft42.core import idioma, migra
from ft42.core.progress import SOLUCAO, Progress, ProgressoIndisponivel
from ft42.ui import exercicio
from terminal24 import RAIZ

DE_ANTES = DADOS / "progress_8508d6c.py"


@pytest.fixture
def db(tmp_path) -> Path:
    """Ana's, as 8508d6c left it, alone in its folder."""
    onde = tmp_path / "casa" / "progress.db"
    onde.parent.mkdir()
    with contextlib.closing(sqlite3.connect(onde)) as base:
        base.executescript((DADOS / "progress.sql").read_text("utf-8"))
    return onde


@pytest.fixture(scope="module")
def antigo():
    """`core/progress.py` of 8508d6c, as it was."""
    spec = importlib.util.spec_from_file_location("ft42_de_antes", DE_ANTES)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    yield modulo
    del sys.modules[spec.name]


def sql(db: Path, *comandos: str) -> list[tuple]:
    """The rows of the last one, without going through ft42."""
    with contextlib.closing(sqlite3.connect(db)) as base:
        for comando in comandos:
            linhas = base.execute(comando).fetchall()
        base.commit()
    return linhas


VELHAS = {"attempts": "id, exercise, passed, seconds, at, detail",
          "revealed": "exercise, at", "declared": "concept, at"}


def dela(db: Path) -> dict:
    """Everything the old version could write, row by row."""
    return {t: sql(db, f"SELECT {c} FROM {t} ORDER BY 1")
            for t, c in VELHAS.items()}


def versao(db: Path) -> int:
    return sql(db, "PRAGMA user_version")[0][0]


def na_pasta(db: Path) -> list[str]:
    return sorted(f.name for f in db.parent.iterdir())


# ---------------------------------------------------------------------------
#  Migrating
# ---------------------------------------------------------------------------


def test_uma_base_de_antes_fica_com_tudo_e_com_uma_copia(db):
    antes = dela(db)
    assert len(antes["attempts"]) == 27 and versao(db) == 0
    for _ in range(2):  # the second time there is nothing to do
        with Progress(db):
            pass
        assert versao(db) == len(migra.PASSOS) and dela(db) == antes
        copia, = migra.copias(db)
        assert na_pasta(db) == ["progress.db", copia.name]
    assert versao(copia) == 0 and dela(copia) == antes
    #: What was not written down at the time is not known, and does not say 0.
    assert set(sql(db, "SELECT origin, help FROM attempts")) == {(None, None)}
    assert {t for t, in sql(db, "SELECT name FROM sqlite_master"
                                " WHERE type = 'table'")} \
        >= {"fases", "avaliacoes"}


def test_uma_base_nova_nao_deixa_copias(tmp_path):
    with Progress(tmp_path / "p" / "progress.db") as p:
        p.record("shell/001", passed=True)
    assert na_pasta(tmp_path / "p" / "progress.db") == ["progress.db"]


def test_uma_base_refeita_de_um_dump_abre(db):
    """`sqlite3 .dump` keeps the columns and loses the version."""
    with Progress(db) as p:
        p.record("shell/009", passed=True, origin="training", help=2)
    sql(db, "PRAGMA user_version = 0")
    with Progress(db) as p:
        assert p.export()["attempts"][-1]["help"] == 2
    assert versao(db) == len(migra.PASSOS)


def test_uma_base_ja_na_versao_1_e_sem_as_pistas(db):
    """The table came into step 1 later, and no attempt could be saved."""
    with Progress(db):
        pass
    sql(db, "DROP TABLE hints")
    antes, copias = dela(db), migra.copias(db)
    with Progress(db) as p:
        p.record("shell/009", passed=True,
                 help=p.help_since_last_pass("shell/009"))
        p.mark_hint("shell/009", 1)
    assert dela(db)["attempts"][:-1] == antes["attempts"]
    assert versao(db) == len(migra.PASSOS) and migra.copias(db) == copias


def _estraga(cur):
    cur.execute("CREATE TABLE a_meio (x)")
    cur.execute("DELETE FROM attempts")
    cur.execute("INSERT INTO nao_existe VALUES (1)")


def _interrompe(cur):
    cur.execute("DELETE FROM attempts")
    raise KeyboardInterrupt


@pytest.mark.parametrize("passo, erro", [
    (_estraga, ProgressoIndisponivel), (_interrompe, KeyboardInterrupt)])
def test_um_passo_que_falha_a_meio_nao_muda_nada(db, monkeypatch, passo, erro):
    antes = db.read_bytes()
    with monkeypatch.context() as so_aqui:
        so_aqui.setattr(migra, "PASSOS", (*migra.PASSOS, passo))
        for _ in range(3):
            with pytest.raises(erro):
                Progress(db)
            assert db.read_bytes() == antes
            #: One copy, and not one for each time it was tried.
            copia, = migra.copias(db)
            assert dela(copia) == dela(db)
            assert na_pasta(db) == ["progress.db", copia.name]
    with Progress(db) as p:
        assert p.summary()["total_attempts"] == 27


def test_ficam_as_tres_copias_mais_novas(db):
    alheia = db.with_name("progress.db.danificada-20200101-000000")
    alheia.write_bytes(b"x")
    for n in range(5):
        db.with_name(f"progress.db.v0-2020010{n + 1}-000000").write_bytes(b"x")
    with Progress(db):
        pass
    copias = [f.name for f in migra.copias(db)]
    assert len(copias) == migra.COPIAS == 3
    assert copias[:2] == ["progress.db.v0-20200104-000000",
                          "progress.db.v0-20200105-000000"]
    assert alheia.exists(), "a damaged one may be all there is: never deleted"


def test_a_copia_acabada_de_fazer_fica_com_o_relogio_atrasado(db):
    for n in range(3):
        db.with_name(f"progress.db.v0-2099010{n + 1}-000000").write_bytes(b"x")
    antes = dela(db)
    with Progress(db):
        pass
    copias = migra.copias(db)
    assert len(copias) == 3 and dela(copias[0]) == antes


def test_duas_copias_no_mesmo_segundo(db, monkeypatch):
    monkeypatch.setattr(time, "strftime", lambda _: "20260101-000000")
    primeira = db.with_name("progress.db.v0-20260101-000000")
    primeira.write_bytes(b"x")
    with Progress(db):
        pass
    assert primeira.read_bytes() == b"x"
    assert [f.name for f in migra.copias(db)] \
        == [primeira.name, primeira.name + "-2"]


def test_uma_copia_que_nao_se_le_nao_impede_abrir(db):
    fechada = db.with_name("progress.db.v0-20200101-000000")
    fechada.write_bytes(b"x")
    fechada.chmod(0)
    db.with_name("progress.db.v0-20300101-000000").mkdir()
    with Progress(db) as p:
        assert p.summary()["total_attempts"] == 27
    assert len(migra.copias(db)) == 2


def test_o_resto_de_uma_morte_a_meio_sai_na_seguinte(db):
    resto = db.with_name("progress.db.copy-ab12_xyz")
    outro = db.with_name("progress.db.copy-minha")
    resto.write_bytes(b"x")
    outro.write_bytes(b"x")
    with contextlib.closing(sqlite3.connect(db)) as a_migrar:
        a_migrar.execute("PRAGMA busy_timeout = 50")
        a_migrar.execute("BEGIN IMMEDIATE")
        with pytest.MonkeyPatch.context() as so_aqui:
            liga_se = sqlite3.connect
            so_aqui.setattr(sqlite3, "connect",
                            lambda *a: liga_se(*a, timeout=0.05))
            with pytest.raises(ProgressoIndisponivel):
                Progress(db)
        assert resto.exists(), "it may be the one being written now"
    with Progress(db):
        pass
    assert not resto.exists() and outro.exists()


# ---------------------------------------------------------------------------
#  Damaged
# ---------------------------------------------------------------------------


def test_dois_a_afastar_o_mesmo_ficheiro(tmp_path, monkeypatch, capsys):
    """The second one kept the new database over the damaged original."""
    db = tmp_path / "progress.db"
    db.write_bytes(b"repairable" * 500)
    monkeypatch.setattr(time, "strftime", lambda _: "20260101-000000")
    abre, feito = migra.abre, []

    def depois_do_outro(path):
        try:
            return abre(path)
        except sqlite3.DatabaseError:
            if not feito:
                feito.append(True)
                with Progress(db) as outro:
                    outro.record("shell/001", passed=True)
            raise

    monkeypatch.setattr(migra, "abre", depois_do_outro)
    with Progress(db) as p:
        assert p.stats("shell/001").solved
    guardada, = tmp_path.glob("*.danificada-*")
    assert guardada.read_bytes() == b"repairable" * 500


def test_o_nome_do_danificado_nunca_e_o_de_outro(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(time, "strftime", lambda _: "20260101-000000")
    db = tmp_path / "progress.db"
    for n in (1, 2):
        db.write_bytes(b"lixo %d" % n * 500)
        Progress(db).close()
    assert sorted(f.read_bytes()[:6] for f in tmp_path.glob("*.danif*")) \
        == [b"lixo 1", b"lixo 2"]


@pytest.mark.parametrize("lang, dito", [
    ("pt", "está danificado"), ("en", "is damaged"), ("fr", "est abîmé")])
@pytest.mark.parametrize("com_copia", [True, False])
def test_danificado_no_miolo_diz_se_e_nao_se_mexe(db, capsys, lang, dito,
                                                 com_copia):
    from ft42 import cli

    with Progress(db) as p:
        raiz = p._conn.execute("SELECT rootpage FROM sqlite_master WHERE"
                               " name = 'attempts'").fetchone()[0]
        pagina = p._conn.execute("PRAGMA page_size").fetchone()[0]
    copia, = migra.copias(db)
    if not com_copia:
        copia.unlink()
    with db.open("r+b") as f:
        f.seek((raiz - 1) * pagina)
        f.write(b"\xff" * pagina)
    antes, nomes = db.read_bytes(), na_pasta(db)
    assert cli.main(["--db", str(db), "--lang", lang, "progress"]) == 1
    erro = capsys.readouterr().err
    assert dito in erro and str(db) in erro
    assert (str(copia) in erro) == com_copia
    assert db.read_bytes() == antes and na_pasta(db) == nomes


def _estraga_o_miolo(db: Path) -> None:
    raiz, = sql(db, "SELECT rootpage FROM sqlite_master"
                    " WHERE name = 'attempts'")[0]
    pagina, = sql(db, "PRAGMA page_size")[0]
    with db.open("r+b") as f:
        f.seek((raiz - 1) * pagina)
        f.write(b"\xff" * pagina)


@pytest.mark.parametrize("lang, dito", [
    ("pt", "também estão danificadas"), ("en", "are damaged too"),
    ("fr", "sont abîmées aussi")])
def test_so_se_sugere_uma_copia_inteira(db, monkeypatch, lang, dito):
    from ft42.core.progress import explica_estragada

    monkeypatch.setattr(idioma, "ATUAL", lang)
    boa, miolo, vazia = (db.with_name(f"progress.db.v0-2026010{n}-000000")
                         for n in (1, 2, 3))
    shutil.copy(db, boa)
    shutil.copy(db, miolo)
    _estraga_o_miolo(miolo)
    vazia.touch()
    nomes, erro = na_pasta(db), sqlite3.DatabaseError("malformed")
    disse = explica_estragada(db, erro)
    assert str(boa) in disse and dito not in " ".join(disse.split())
    assert str(miolo) not in disse and str(vazia) not in disse
    assert na_pasta(db) == nomes
    boa.unlink()
    disse = " ".join(explica_estragada(db, erro).split())
    assert dito in disse and ".v0-" not in disse


@pytest.mark.parametrize("ocupada", [True, False])
def test_sem_a_trava_nao_se_afasta_nada(tmp_path, monkeypatch, ocupada):
    """It waited for ever, or went on without it."""
    import fcntl

    db = tmp_path / "progress.db"
    db.write_bytes(b"repairable" * 500)
    monkeypatch.setattr("ft42.core.progress.ESPERA", 0.2, raising=False)
    trava = fcntl.flock

    def flock(fd, como):
        if not ocupada:
            raise OSError(errno.ENOLCK, "No locks available")
        assert como & fcntl.LOCK_NB, "it would wait for ever"
        trava(fd, como)

    fd = os.open(tmp_path, os.O_RDONLY)
    trava(fd, fcntl.LOCK_EX)
    try:
        monkeypatch.setattr(fcntl, "flock", flock)
        with pytest.raises(ProgressoIndisponivel, match=(
                "outro ft42" if ocupada else "No locks available")):
            Progress(db)
        assert na_pasta(db) == ["progress.db"]
        assert db.read_bytes() == b"repairable" * 500
    finally:
        os.close(fd)
    monkeypatch.undo()
    with Progress(db):
        pass
    assert len(na_pasta(db)) == 2


# ---------------------------------------------------------------------------
#  In use, and nowhere to write
# ---------------------------------------------------------------------------


@pytest.fixture
def liga(monkeypatch):
    """`liga(f)`: every connection from here on goes through `f` first."""
    connect = sqlite3.connect

    def com(f):
        def ligada(*args, **como):
            base = connect(*args, **como)
            f(base)
            return base

        monkeypatch.setattr(sqlite3, "connect", ligada)

    return com


@pytest.mark.parametrize("lang, dito", [
    ("pt", "Fecha o outro ft42"), ("en", "Close the other ft42"),
    ("fr", "Ferme l'autre ft42")])
def test_com_outro_a_escrever_espera_e_depois_di_lo(db, liga, monkeypatch,
                                                    lang, dito):
    """It could be read, and not migrated: it is not opened half new."""
    monkeypatch.setattr(idioma, "ATUAL", lang)
    antes = db.read_bytes()
    with contextlib.closing(sqlite3.connect(db)) as outro:
        outro.execute("BEGIN IMMEDIATE")
        liga(lambda base: base.execute("PRAGMA busy_timeout = 50"))
        with pytest.raises(ProgressoIndisponivel, match=dito):
            Progress(db)
    assert na_pasta(db) == ["progress.db"] and db.read_bytes() == antes


@pytest.mark.skipif(os.geteuid() == 0, reason="o root escreve em todo o lado")
def test_uma_pasta_so_de_leitura(db):
    antes = db.read_bytes()
    db.parent.chmod(0o500)
    try:
        with pytest.raises(ProgressoIndisponivel, match=r"chmod u\+w") as e:
            Progress(db)
        assert na_pasta(db) == ["progress.db"] and db.read_bytes() == antes
        #: And the way out it gives works, word for word.
        copiar, abrir = [linha.strip() for linha in str(e.value).splitlines()
                         if "~/ft42-progress" in linha]
        casa = db.parents[1]
        subprocess.run(
            f"{copiar}; {abrir.removesuffix('ft42')}"
            f"{shlex.quote(sys.executable)} {shlex.quote(str(RAIZ))}/bin/ft42"
            " progress", shell=True, check=True, stdout=subprocess.DEVNULL,
            env={**os.environ, "HOME": str(casa)})
        copia = casa / "ft42-progress" / "progress.db"
        assert versao(copia) == len(migra.PASSOS)
        assert len(dela(copia)["attempts"]) == 27
    finally:
        db.parent.chmod(0o700)
    with Progress(db):
        pass
    db.parent.chmod(0o500)
    try:  # up to date, it can still be looked at
        with Progress(db) as p:
            assert p.summary()["total_attempts"] == 27
    finally:
        db.parent.chmod(0o700)


def test_um_erro_que_nao_e_de_ficheiro_estragado_nao_o_afasta(db, liga):
    """It comes as `DatabaseError`, the class of the damaged ones."""
    antes = db.read_bytes()
    liga(lambda base: base.set_authorizer(lambda *_: sqlite3.SQLITE_DENY))
    with pytest.raises(ProgressoIndisponivel):
        Progress(db)
    assert na_pasta(db) == ["progress.db"] and db.read_bytes() == antes


# ---------------------------------------------------------------------------
#  Two at the same time
# ---------------------------------------------------------------------------


def test_quem_esperou_pela_vez_encontra_tudo_feito(db, monkeypatch):
    """The version is read again with the lock taken."""
    leu, feito = migra._versao, []

    def le(base):
        visto = leu(base)
        if not feito:
            feito.append(True)
            with Progress(db) as outro:  # it gets there first
                outro.record("shell/009", passed=True)
        return visto

    passos = []
    monkeypatch.setattr(migra, "_versao", le)
    monkeypatch.setattr(migra, "PASSOS", (
        lambda cur, passo=migra.PASSOS[0]: (passos.append(1), passo(cur)),))
    with Progress(db) as p:
        assert p.summary()["total_attempts"] == 28
    assert passos == [1] and len(migra.copias(db)) == 1


def test_varios_ft42_abertos_ao_mesmo_tempo(db):
    guiao = ("import sys, time; from pathlib import Path;"
             "from ft42.core.progress import Progress;"
             "print('a postos', flush=True); sys.stdin.readline();"
             "p = Progress(Path(sys.argv[1]));"
             "p.record('shell/009', passed=True, origin='training', help=0);"
             "p.close()")
    todos = [subprocess.Popen(
        [sys.executable, "-c", guiao, str(db)], stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        env={**os.environ, "PYTHONPATH": str(RAIZ / "src")})
        for _ in range(6)]
    for um in todos:
        assert um.stdout.readline() == "a postos\n"
    for um in todos:
        um.stdin.write("\n")
        um.stdin.flush()
    for um in todos:
        assert um.communicate(timeout=60)[1] == "" and um.returncode == 0
    assert versao(db) == len(migra.PASSOS)
    assert sql(db, "SELECT count(*), count(origin) FROM attempts") == [(33, 6)]
    copia, = migra.copias(db)
    assert len(dela(copia)["attempts"]) == 27


# ---------------------------------------------------------------------------
#  An older ft42, and a newer one
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("git") is None, reason="precisa do git")
def test_o_progress_de_antes_e_o_do_git():
    feito = subprocess.run(
        ["git", "show", "8508d6c:src/ft42/core/progress.py"], cwd=RAIZ,
        capture_output=True)
    if feito.returncode:
        pytest.skip("este clone não tem o 8508d6c")
    assert feito.stdout == DE_ANTES.read_bytes()


def test_o_ft42_de_antes_abre_a_base_nova_e_escreve(db, antigo):
    with Progress(db) as p:
        p.record("shell/009", passed=False, origin="exam", help=1)
    antes = dela(db)
    with antigo.Progress(db) as velho:
        assert velho.summary()["total_attempts"] == 28
        velho.record("shell/010", passed=True, seconds=3)
        velho.mark_revealed("shell/011")
        velho.declare("malloc", "novo")
        assert len(velho.export()["attempts"]) == 29
    assert versao(db) == len(migra.PASSOS)
    assert dela(db)["attempts"][:-1] == antes["attempts"]
    with Progress(db) as p:
        assert p.stats("shell/010").solved and "novo" in p.declarations()
        assert p.seen_since_last_pass("shell/011")
        ultima, penultima = p.export()["attempts"][:-3:-1]
    assert (ultima["exercise"], ultima["origin"], ultima["help"]) \
        == ("shell/010", None, None)
    assert (penultima["origin"], penultima["help"]) == ("exam", 1)
    assert len(migra.copias(db)) == 1


def test_uma_base_mais_recente_usa_se_e_nao_se_mexe_nela(db):
    with Progress(db):
        pass
    sql(db, "ALTER TABLE attempts ADD COLUMN humor TEXT DEFAULT 'bom'",
        "CREATE TABLE dominado (concept TEXT)",
        "INSERT INTO dominado VALUES ('array')", "PRAGMA user_version = 99")
    esquema = sql(db, "SELECT * FROM sqlite_master")
    with Progress(db) as p:
        p.record("shell/009", passed=True, origin="review", help=SOLUCAO)
        p.mark_revealed("shell/009")
        p.declare("malloc")
        p.forget_all()
        p.reset("shell/001")
        assert p.import_(p.export()) == 0
    assert versao(db) == 99 and len(migra.copias(db)) == 1
    assert sql(db, "SELECT * FROM sqlite_master") == esquema
    assert sql(db, "SELECT * FROM dominado") == [("array",)]
    assert sql(db, "SELECT DISTINCT humor FROM attempts") == [("bom",)]


# ---------------------------------------------------------------------------
#  What is written now
# ---------------------------------------------------------------------------


def test_da_solucao_guarda_se_a_primeira_vez_e_a_ultima(tmp_path, monkeypatch):
    with Progress(tmp_path / "p.db") as p:
        for hora in (100.0, 300.0, 200.0):
            monkeypatch.setattr(time, "time", lambda hora=hora: hora)
            p.mark_revealed("shell/001")
        assert p.export()["revealed"] == [
            {"exercise": "shell/001", "at": 100.0, "last_at": 300.0}]
        monkeypatch.setattr(time, "time", lambda: 250.0)
        p.record("shell/001", passed=True)
        assert p.seen_since_last_pass("shell/001"), "seen again after solving"


def test_exportar_e_importar_leva_tudo(db, tmp_path):
    with Progress(db) as p:
        p.record("shell/009", passed=False, origin="exam", help=0)
        p.record("shell/009", passed=True, origin="review", help=SOLUCAO)
        p.mark_revealed("shell/001")
        levado = json.loads(json.dumps(p.export()))
    assert levado["ft42"] == 2
    with Progress(tmp_path / "outra.db") as outra:
        assert outra.import_(levado) == 29
        assert outra.import_(levado) == 0
        assert outra.export() == levado
        #: And hers from before, on top of it, takes nothing away.
        antigo = json.loads((DADOS / "export.json").read_text("utf-8"))
        assert antigo["ft42"] == 1 and outra.import_(antigo) == 0
        assert outra.export()["attempts"] == levado["attempts"]


@pytest.mark.parametrize("lang, dito", [
    ("pt", "mais recente"), ("en", "newer"), ("fr", "plus récent")])
def test_um_formato_que_ainda_nao_existe_diz_porque(tmp_path, monkeypatch,
                                                   lang, dito):
    monkeypatch.setattr(idioma, "ATUAL", lang)
    with Progress(tmp_path / "p.db") as p:
        with pytest.raises(ValueError, match=dito):
            p.import_({"ft42": Progress.FORMATO + 1, "attempts": []})
        for mau in (0, True, "2", None):
            with pytest.raises(ValueError, match="not an ft42"):
                p.import_({"ft42": mau, "attempts": []})


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    """With a grader that answers what `ctx.passa` says."""
    with app.Context(tmp_path / "p.db", lang="pt") as ctx:
        ctx.dir = tmp_path / "rendu"
        ctx.passa = False
        monkeypatch.setattr(ctx, "runner_for", lambda e: SimpleNamespace(
            check=lambda codigo: SimpleNamespace(
                resolvido=ctx.passa, ok=ctx.passa,
                sorted_findings=lambda: [],
                sorted_unchecked=lambda: [], passed_cases=1, total_cases=1)))
        yield ctx


def ultima(ctx) -> tuple:
    return tuple(ctx.progress._conn.execute(
        "SELECT origin, help FROM attempts ORDER BY id DESC LIMIT 1"
    ).fetchone())


def test_cada_tentativa_diz_a_ajuda_que_havia(ctx):
    e = next(e for e in ctx.exercises
             if len(e.hints) >= 3 and e.reveal_after == 3)
    ecra = exercicio.Exercise(e)

    def tenta(passa=False):
        ctx.passa = passa
        ecra._submit(ctx, "x")
        return ultima(ctx)

    assert tenta() == ("training", 0)
    ecra._pista(ctx)
    ecra._pista(ctx)  # the same one, seen twice
    assert tenta() == ("training", 1)
    ecra._pista(ctx)
    assert tenta() == ("training", 2)
    #: The solution was offered, and nobody asked for it yet.
    assert tenta() == ("training", 2)
    ecra._mostra_a_solucao(ctx)
    assert tenta() == ("training", SOLUCAO)
    assert tenta(passa=True) == ("training", SOLUCAO)
    assert tenta() == ("training", 0), "solved: it starts again"
    #: A failure of an ft42 that did not note the hints down: not known.
    ctx.progress.record(e.id, passed=False)
    assert tenta() == ("training", None)
    assert tenta(passa=True) == ("training", None)
    assert tenta(passa=True) == ("training", 0)


def test_a_pista_vista_noutro_ft42_conta(ctx, tmp_path, capsys):
    """Seen in the menu and answered with `--grade`, it was written down as
    solved with no help at all."""
    e = next(e for e in ctx.track("make") if len(e.hints) >= 2)
    with app.Context(tmp_path / "p.db", lang="pt") as outro:
        exercicio.Exercise(e)._pista(outro)
    correcao.avalia(ctx, e, "x", 0)
    assert ultima(ctx) == ("training", 1)
    #: And the one `drill` shows after a failure.
    ctx.progress.record(e.id, passed=False, origin="training", help=1)
    alvo = tmp_path / "Makefile"
    alvo.write_text("x")
    guia = correcao.orienta(ctx, e)
    correcao.viu_a_pista(ctx, e, guia)
    with app.Context(tmp_path / "p.db", lang="pt") as outro:
        assert outro.progress.help_since_last_pass(e.id) \
            == e.hints.index(guia.hint) + 1 == 2
        ctx.passa = True
        correcao.avalia(ctx, e, "x", 0)
        assert ultima(ctx) == ("training", 2)
        assert outro.progress.help_since_last_pass(e.id) == 0
        outro.progress.mark_hint(e.id, 1)
        assert ctx.progress.help_since_last_pass(e.id) == 1, "it starts again"


def test_as_pistas_vao_no_exportado(tmp_path):
    hora = 1000.0

    def exportado(nivel, at, passou=()):
        return {"ft42": 2, "hints": [{"exercise": "x", "level": nivel,
                                      "at": at}],
                "attempts": [{"exercise": "x", "passed": 1, "at": q}
                             for q in passou]}

    with Progress(tmp_path / "p.db") as p:
        p.import_(exportado(3, hora))
        p.import_(exportado(1, hora + 5))
        assert p.help_since_last_pass("x") == 3, "the highest of the two"
        levado = p.export()
        assert levado["hints"] == [
            {"exercise": "x", "level": 3, "at": hora + 5}]
        p.import_(exportado(2, hora + 20, [hora + 10]))
        assert p.help_since_last_pass("x") == 2, "3 was before solving it"
        p.import_(levado)
        assert p.help_since_last_pass("x") == 2
        p.reset("x")
        assert p.help_since_last_pass("x") == 0


@pytest.mark.parametrize("campo", ["at", "seconds", "help"])
@pytest.mark.parametrize("mau", [
    "1e999", "-1e999", "NaN", str(2**70), "1" + "0" * 400, "1e15"])
def test_um_numero_impossivel_nao_se_importa(tmp_path, campo, mau):
    boa = '{"exercise": "a", "passed": 1, "at": 5}'
    dados = json.loads('{"ft42": 2, "attempts": [%s, {"exercise": "b",'
                       ' "passed": 1, "at": 5, "%s": %s}]}'
                       % (boa, campo, mau))
    with Progress(tmp_path / "p.db") as p:
        with pytest.raises(ValueError, match="número impossível"):
            p.import_(dados)
        assert p.summary()["total_attempts"] == 0
        p._conn.commit()
        assert p.summary()["total_attempts"] == 0


def test_a_origem_e_a_do_ecra_ou_a_da_sessao(ctx):
    exame = prova.Prova.comeca(ctx, ctx.pasta, "02", 60)
    exercicio.ExercicioDeExame(ctx.by_id[exame.actual], exame)._submit(ctx, "x")
    assert ultima(ctx) == ("exam", 0)
    exame.termina()

    e = ctx.track("exame/02")[0]
    ctx.progress.record(e.id, passed=True)
    sessao = respostas.Sessao(ctx.pasta)
    sessao.trilho, sessao.rank, sessao.modo = "exame", "02", "revisao"
    sessao.actual = sessao.revista = e.id
    sessao.desde = time.time()
    sessao.guarda()
    exercicio.Exercise(e)._submit(ctx, "x")
    assert ultima(ctx)[0] == "review"
    #: Another answer: the exam may have drawn this one, and the same file
    #: failing again is not another attempt.
    exercicio.Exercise(ctx.track("exame/02")[1])._submit(ctx, "y")
    assert ultima(ctx)[0] == "training"


# ---------------------------------------------------------------------------
#  On the terminal
# ---------------------------------------------------------------------------


def test_a_meio_de_um_exame_abre_igual_antes_e_depois_de_migrar(tmp_path):
    casa = monta(tmp_path)
    base = casa / ".ft42" / "progress.db"
    ecras = []
    for esperada in (0, len(migra.PASSOS)):
        assert versao(base) == esperada
        with abre_o_ft42(casa) as s:
            s.le()
            ecras.append(s.vt.linhas())
    assert ecras[0] == ecras[1] and any("35 min" in linha
                                        for linha in ecras[0])
    corre(casa, "progress", "--export", casa / "depois.json")
    depois = json.loads((casa / "depois.json").read_text())
    antes = json.loads((DADOS / "export.json").read_text())
    assert [{k: t[k] for k in a} for t, a in zip(
        depois["attempts"], antes["attempts"], strict=True)] \
        == antes["attempts"]
