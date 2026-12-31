"""Where the answers are, and moving them: nothing a student wrote is lost.

The clone is a fake one, in a home made for the test: the files of this
repository by link, and `trabalho.py` by copy, because it is by where that file
is that ft42 knows which clone it is.
"""

from __future__ import annotations

import errno
import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from ft42 import app, respostas, trabalho
from ft42.prova import Prova
from ft42.ui import definicoes
from ft42.ui.screen import Palette
from terminal24 import RAIZ, Sessao

VELHA, NOVA = "ft42-rendu", "ft42/work"
CERTO = "int\tft_strlen(char *str)\n{\n\tint\ti;\n\n\ti = 0;\n" \
        "\twhile (str[i])\n\t\ti++;\n\treturn (i);\n}\n"
EXERCICIO = "exame/020-ft_strlen"


def clona(destino: Path) -> Path:
    (destino / ".git").mkdir(parents=True)
    (destino / "bin").mkdir()
    shutil.copy(RAIZ / "bin" / "ft42", destino / "bin" / "ft42")
    pacote = destino / "src" / "ft42"
    pacote.mkdir(parents=True)
    for origem in (RAIZ / "src" / "ft42").iterdir():
        if origem.name == "trabalho.py":
            shutil.copy(origem, pacote / origem.name)
        elif origem.name != "__pycache__":
            (pacote / origem.name).symlink_to(origem)
    return destino


@pytest.fixture()
def casa(tmp_path, monkeypatch):
    """A home with a clone in `~/ft42`, seen from this process too."""
    casa = tmp_path / "casa"
    clona(casa / "ft42")
    (casa / ".ft42").mkdir()
    (casa / ".ft42" / "lang").write_text("pt\n")
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.delenv("FT42_WORK")
    monkeypatch.setattr(trabalho, "CONFIG", casa / ".ft42" / "work")
    monkeypatch.setattr(trabalho, "_raiz", lambda: casa / "ft42")
    return casa


@pytest.fixture()
def ctx(casa):
    with app.Context(casa / ".ft42" / "progress.db", palette=Palette(False),
                     width=80, lang="pt") as ctx:
        yield ctx


def ambiente(casa: Path, **mais) -> dict:
    fora = ("COLUMNS", "LINES", "FT42_DIR", "FT42_WORK", "NO_COLOR")
    env = {k: v for k, v in os.environ.items() if k not in fora}
    return {**env, "HOME": str(casa), "TERM": "xterm-256color",
            "PYTHONDONTWRITEBYTECODE": "1", **mais}


def ft42(casa: Path, *args, clone: str = "ft42", **mais) -> Sessao:
    return Sessao(sys.executable, casa / clone / "bin" / "ft42", *args,
                  env=ambiente(casa, **mais), cwd=casa)


def corre(casa: Path, *args, clone: str = "ft42"):
    return subprocess.run(
        [sys.executable, casa / clone / "bin" / "ft42", *map(str, args)],
        env=ambiente(casa), cwd=casa, capture_output=True, text=True,
        timeout=60, stdin=subprocess.DEVNULL)


def antiga(casa: Path) -> Path:
    """What a student of the version before has: training, and an old exam."""
    pasta = casa / VELHA
    for nome, texto in {
        "rendu/ft_strlen/ft_strlen.c": CERTO,
        "rendu/make-001/Makefile": "all:\n\techo ola\n",
        "rendu/notas.txt": "rever ponteiros\n",
        "exam-1/first_word/first_word.c": "int main(void) { return 0; }\n",
        "rendu/ft_strlen/nome com espaços é.txt": "x",
        ".sessao.json": json.dumps({"trilho": "exame", "rank": "02",
                                    "actual": EXERCICIO, "modo": "ordem"}),
    }.items():
        alvo = pasta / nome
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(texto)
    return pasta


def foto(pasta: Path) -> dict:
    """Everything in a folder: names, contents, links, and hours."""
    return {str(p.relative_to(pasta)):
            os.readlink(p) if p.is_symlink() else
            "/" if p.is_dir() else (p.read_bytes(), p.stat().st_mtime_ns)
            for p in sorted(pasta.rglob("*"))}


def guardada(casa: Path) -> str:
    return json.loads((casa / ".ft42" / "work").read_text())["dir"]


# ---------------------------------------------------------------------------
#  Which folder
# ---------------------------------------------------------------------------


def test_a_regra(casa, monkeypatch):
    assert trabalho.usual() == casa / NOVA
    (casa / VELHA).mkdir()
    assert trabalho.usual() == casa / VELHA
    (casa / NOVA / "rendu").mkdir(parents=True)
    assert trabalho.usual() == casa / NOVA
    monkeypatch.setenv("FT42_WORK", "~/outra")
    assert trabalho.usual() == casa / "outra"
    assert trabalho.onde(Path("/a/b")).pasta == Path("/a/b")
    monkeypatch.delenv("FT42_WORK")
    monkeypatch.setattr(trabalho, "_raiz", lambda: casa / "instalado")
    assert trabalho.usual() == casa / VELHA


def test_um_clone_fora_da_home_ou_sem_escrita_nao_conta(casa, monkeypatch,
                                                        tmp_path):
    monkeypatch.setattr(trabalho, "_raiz",
                        lambda: clona(tmp_path / "opt"))
    assert trabalho.usual() == casa / VELHA
    monkeypatch.setattr(trabalho, "_raiz", lambda: casa / "ft42")
    if os.geteuid():
        (casa / "ft42").chmod(0o555)
        try:
            assert trabalho.usual() == casa / VELHA
        finally:
            (casa / "ft42").chmod(0o755)


def test_a_home_por_uma_ligacao(casa, monkeypatch, tmp_path):
    """As at school: the path keeps the name the person knows."""
    (tmp_path / "eu").symlink_to(casa)
    monkeypatch.setenv("HOME", str(tmp_path / "eu"))
    assert trabalho.usual() == tmp_path / "eu" / NOVA


def test_um_exame_a_decorrer_na_antiga_nao_se_esconde(casa, ctx):
    (casa / NOVA / "rendu").mkdir(parents=True)
    (casa / VELHA).mkdir()
    ctx.dir = casa / VELHA
    Prova.comeca(ctx, casa / VELHA, "02", 60)
    ctx.dir = None
    assert trabalho.usual() == casa / VELHA


def test_num_clone_novo_a_resposta_vai_para_work(casa):
    feito = corre(casa, "drill", "--status")
    assert feito.returncode == 0, feito.stderr
    assert "ft42/work/rendu/" in feito.stdout
    assert (casa / NOVA / "subject" / "subject.txt").is_file()
    assert not (casa / VELHA).exists()
    assert guardada(casa) == str(casa / NOVA)


def test_dir_continua_a_mandar(casa):
    feito = corre(casa, "drill", "--status", "--dir", casa / "minha")
    assert feito.returncode == 0, feito.stderr
    assert (casa / "minha" / "subject").is_dir()
    assert not (casa / NOVA).exists() and not (casa / VELHA).exists()


def test_o_git_nao_ve_nem_apaga_as_respostas(casa):
    clone = casa / "ft42"
    shutil.rmtree(clone / ".git")
    git = ["git", "-c", "user.name=a", "-c", "user.email=a@b", "-C", clone]
    subprocess.run([*git, "init", "-q"], check=True)
    shutil.copy(RAIZ / ".gitignore", clone / ".gitignore")
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "x"], check=True)
    trabalho.cria(casa / NOVA)
    escrita = casa / NOVA / "rendu" / "a" / "a.c"
    escrita.parent.mkdir(parents=True)
    escrita.write_text(CERTO)
    estado = subprocess.run([*git, "status", "--porcelain", "--ignored=no"],
                            check=True, capture_output=True, text=True)
    assert estado.stdout == ""
    for comando in (["clean", "-fdxq"], ["stash", "-aq"]):
        subprocess.run([*git, *comando], capture_output=True)
        assert escrita.read_text() == CERTO, comando


def test_dois_clones_veem_o_mesmo(casa, ctx):
    clona(casa / "outro")
    feito = corre(casa, "drill", "--status")
    assert feito.returncode == 0, feito.stderr
    alvo = casa / NOVA / "rendu" / "ft_putchar" / "ft_putchar.c"
    prova = Prova.comeca(ctx, ctx.pasta, "02", 60)
    feito = corre(casa, "drill", "--exam", "--status", clone="outro")
    assert f"ft42/work/{prova.respostas}/" in feito.stdout, feito.stdout
    assert not (casa / "outro" / "work").exists()
    assert alvo.parent.parent.is_dir()


# ---------------------------------------------------------------------------
#  Moving them
# ---------------------------------------------------------------------------


def test_passar_copia_tudo_e_nao_mexe_na_antiga(casa, ctx):
    velha = antiga(casa)
    respostas.prepara(ctx, velha, ctx.by_id[EXERCICIO])
    os.utime(velha / "subject" / ".ft42.json", (1e9, 1e9))
    antes = foto(velha)
    feito = respostas.muda(ctx, casa / NOVA)
    assert foto(velha) == antes
    depois = foto(casa / NOVA)
    for nome, que in antes.items():
        if not nome.startswith("subject/"):
            assert depois[nome] == que
    assert not feito.ao_lado and not feito.saltados
    assert ctx.pasta == casa / NOVA == Path(guardada(casa))
    #: Whoever moved them does not need to be asked again.
    assert json.loads((casa / ".ft42" / "work").read_text())["asked"] is True
    #: It said to write in the old folder.
    enunciado = (casa / NOVA / "subject" / "subject.txt").read_text()
    assert f"{casa}/ft42/work/rendu/ft_strlen" in enunciado
    assert VELHA not in enunciado and "--dir" not in enunciado
    assert respostas.aberto_em(casa / NOVA) == 1e9
    assert not list(casa.rglob(".ft42-*"))


def test_sem_nada_para_copiar_fica_a_que_se_escolheu(casa, ctx):
    """With no answers yet, and the folder in use by another name."""
    nova, outro_nome = casa / "treino", casa / "atalho"
    assert not ctx.pasta.exists()
    assert respostas.muda(ctx, nova).ficheiros == 0
    assert nova.is_dir() and ctx.pasta == nova == Path(guardada(casa))
    outro_nome.symlink_to(nova)
    assert respostas.muda(ctx, outro_nome).ficheiros == 0
    assert ctx.pasta == outro_nome == Path(guardada(casa))


@pytest.mark.parametrize("dela", [False, True])
def test_o_subject_que_la_estava_da_o_lugar(casa, ctx, dela):
    """ft42's goes away; with a note of hers in it, only the name changes."""
    velha, nova = antiga(casa), casa / NOVA
    respostas.prepara(ctx, velha, ctx.by_id[EXERCICIO])
    respostas.prepara(ctx, nova, ctx.by_id["make/001"])
    if dela:
        (nova / "subject" / "nota.txt").write_text("minha\n")
    trabalho.guarda(velha)
    respostas.muda(ctx, nova)
    assert respostas.em_subject(nova)[0] == EXERCICIO
    assert {p.name for p in nova.glob("subject*")} == {
        "subject", *(["subject-make-001"] if dela else [])}
    assert [p.read_text() for p in nova.rglob("nota.txt")] == ["minha\n"] * dela


def test_o_que_foi_aberto_num_exame_continua_a_ser_dele(casa, ctx):
    velha = antiga(casa)
    respostas.prepara(ctx, velha, ctx.by_id[EXERCICIO], "exam-1")
    respostas.muda(ctx, casa / NOVA)
    assert respostas.em_subject(casa / NOVA) == (
        EXERCICIO, casa / NOVA / "exam-1/ft_strlen/ft_strlen.c")


def test_sem_espaco_para_o_enunciado_ele_escreve_se_ao_abrir(casa, ctx,
                                                            monkeypatch):
    """The copied one still says to write in the old folder."""
    velha, nova = antiga(casa), casa / NOVA
    respostas.prepara(ctx, velha, ctx.by_id[EXERCICIO])

    def cheio(*_):
        raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr(respostas, "prepara", cheio)
    respostas.muda(ctx, nova)
    assert ctx.pasta == nova
    assert not respostas.preparado(nova, ctx.by_id[EXERCICIO])


def test_um_exame_que_comeca_durante_a_copia_trava(casa, ctx, monkeypatch):
    velha, copia = antiga(casa), trabalho.copia

    def comeca(origem: Path, destino: Path) -> trabalho.Copia:
        feito = copia(origem, destino)
        Prova.comeca(ctx, origem, "02", 60)
        return feito
    monkeypatch.setattr(trabalho, "copia", comeca)
    with pytest.raises(trabalho.ExameADecorrer):
        respostas.muda(ctx, casa / NOVA)
    assert ctx.pasta == velha


def test_iguais_e_diferentes_dos_dois_lados(casa, ctx):
    velha, nova = antiga(casa), casa / NOVA
    for nome, texto in {"rendu/make-001/Makefile": "all:\n\techo ola\n",
                        "rendu/ft_strlen/ft_strlen.c": "outra versão\n",
                        "rendu/ft_strlen/ft_strlen.old.c": "mais antiga\n",
                        "rendu/so_nova/so_nova.c": "só cá\n",
                        "exam-1/first_word": "um ficheiro, não uma pasta\n"
                        }.items():
        (nova / nome).parent.mkdir(parents=True, exist_ok=True)
        (nova / nome).write_text(texto)
    trabalho.guarda(velha)
    feito = respostas.muda(ctx, nova)
    escrito = {n: (nova / n).read_text() for n in (
        "rendu/ft_strlen/ft_strlen.c", "rendu/ft_strlen/ft_strlen.old.c",
        "rendu/ft_strlen/ft_strlen.old-2.c", "rendu/so_nova/so_nova.c",
        "exam-1/first_word.old")}
    assert list(escrito.values()) == [
        CERTO, "mais antiga\n", "outra versão\n", "só cá\n",
        "um ficheiro, não uma pasta\n"]
    assert {p.name for p in feito.ao_lado} == {"ft_strlen.old-2.c",
                                               "first_word.old"}
    assert not (nova / "rendu/make-001/Makefile.old").exists()


def test_ir_e_voltar_fica_com_o_mais_novo(casa, ctx):
    velha, nova = antiga(casa), casa / NOVA
    respostas.muda(ctx, nova)
    (nova / "rendu/ft_strlen/ft_strlen.c").write_text("escrito depois\n")
    respostas.muda(ctx, velha)
    assert ctx.pasta == velha
    alvo = velha / "rendu/ft_strlen/ft_strlen.c"
    assert alvo.read_text() == "escrito depois\n"
    assert alvo.with_name("ft_strlen.old.c").read_text() == CERTO


def test_ligacoes(casa, ctx):
    velha, nova = antiga(casa), casa / NOVA
    fora = casa / "fora.c"
    fora.write_text("fora\n")
    for nome, aponta in {"dentro": "ft_strlen/ft_strlen.c",
                         "inteira": f"{velha}/rendu/notas.txt",
                         "para_fora": "../../fora.c", "ciclo": "ciclo",
                         "partida": "/nao/ha", "pasta": "ft_strlen"}.items():
        (velha / "rendu" / nome).symlink_to(aponta)
    os.mkfifo(velha / "rendu" / "fila")
    feito = respostas.muda(ctx, nova)
    r = nova / "rendu"
    assert (r / "dentro").resolve() == r / "ft_strlen/ft_strlen.c"
    assert (r / "inteira").resolve() == r / "notas.txt"
    assert (r / "para_fora").resolve() == fora
    assert os.readlink(r / "ciclo") == "ciclo"
    assert os.readlink(r / "partida") == "/nao/ha"
    assert (r / "pasta").is_symlink()
    assert [p.name for p in feito.saltados] == ["fila"]


def test_disco_cheio_nao_muda_nada(casa, ctx, monkeypatch):
    velha = antiga(casa)
    antes, copia = foto(velha), shutil.copyfileobj
    quantos = iter(range(100))

    def cheio(de, para, *_):
        if next(quantos) == 3:
            para.write(de.read(3))
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
        copia(de, para)

    monkeypatch.setattr(shutil, "copyfileobj", cheio)
    with pytest.raises(OSError) as erro:
        respostas.muda(ctx, casa / NOVA)
    assert erro.value.errno == errno.ENOSPC and erro.value.filename
    assert foto(velha) == antes and ctx.pasta == velha
    #: What was put there would keep the disk full.
    assert not [p for p in (casa / NOVA).rglob("*")
                if p.is_file() and ".git" not in p.parts]
    monkeypatch.setattr(shutil, "copyfileobj", copia)
    respostas.muda(ctx, casa / NOVA)
    assert (casa / NOVA / "rendu/ft_strlen/ft_strlen.c").read_text() == CERTO


@pytest.mark.skipif(not os.geteuid(), reason="root reads everything")
@pytest.mark.parametrize("onde", ["ficheiro", "pasta", "destino", "escolha"])
def test_permissao_recusada_nao_muda_nada(casa, ctx, onde):
    velha = antiga(casa)
    antes = foto(velha)
    trabalho.guarda(velha)
    fechado, modo = {
        "ficheiro": (velha / "rendu/ft_strlen/ft_strlen.c", 0),
        "pasta": (velha / "rendu/ft_strlen", 0),
        "destino": (casa / "ft42", 0o555),
        "escolha": (casa / ".ft42", 0o555)}[onde]
    fechado.chmod(modo)
    try:
        with pytest.raises(OSError):
            respostas.muda(ctx, casa / NOVA)
    finally:
        fechado.chmod(0o755)
    assert foto(velha) == antes and ctx.pasta == velha


def test_morto_a_meio_continua_na_antiga(casa, ctx):
    """A real SIGKILL in the middle; then she edits, and tries again."""
    velha, nova = antiga(casa), casa / NOVA
    antes = foto(velha)
    programa = f"""
import os, sys, shutil
sys.path[:0] = [{str(casa / 'ft42/src')!r}]
from ft42 import app, respostas, trabalho
copia, n = shutil.copyfileobj, []
def morre(a, b, *c):
    n.append(1)
    if len(n) == 5:
        b.write(b"meio"); b.flush(); os.kill(os.getpid(), 9)
    copia(a, b)
shutil.copyfileobj = morre
with app.Context() as ctx:
    respostas.muda(ctx, trabalho.do_clone())
"""
    feito = subprocess.run([sys.executable, "-c", programa],
                           env=ambiente(casa), capture_output=True, text=True)
    assert feito.returncode == -signal.SIGKILL, feito.stderr
    #: What was copied so far is already safe from `git clean`.
    assert (nova / ".git").is_dir()
    assert (nova / "rendu").is_dir()  # half of it is there
    assert foto(velha) == antes and trabalho.usual() == velha
    alvo = "rendu/ft_strlen/ft_strlen.c"
    (velha / alvo).write_text("mais nova\n")
    respostas.muda(ctx, nova)
    assert (nova / alvo).read_text() == "mais nova\n"
    assert (nova / "rendu/notas.txt").read_text() == "rever ponteiros\n"


def test_o_que_se_grava_durante_a_copia_vai_tambem(casa, ctx, monkeypatch):
    velha, copia, vezes = antiga(casa), shutil.copyfileobj, []

    def grava_a_meio(de, para, *_):
        copia(de, para)
        vezes.append(1)
        if len(vezes) == 6:
            (velha / "exam-1/first_word/first_word.c").write_text("agora\n")
            (velha / "rendu/novo.c").write_text("novo\n")

    monkeypatch.setattr(shutil, "copyfileobj", grava_a_meio)
    feito = respostas.muda(ctx, casa / NOVA)
    assert (casa / NOVA / "exam-1/first_word/first_word.c").read_text() \
        == "agora\n"
    assert (casa / NOVA / "rendu/novo.c").read_text() == "novo\n"
    assert not feito.ao_lado


def test_com_um_exame_a_decorrer_a_pasta_nao_muda(casa, ctx):
    velha = antiga(casa)
    prova = Prova.comeca(ctx, velha, "02", 60)
    antes = foto(velha)
    with pytest.raises(trabalho.ExameADecorrer):
        respostas.muda(ctx, casa / NOVA)
    assert trabalho.por_perguntar() is None
    assert foto(velha) == antes and ctx.pasta == velha
    prova.termina()
    assert trabalho.por_perguntar() == casa / NOVA  # it asks afterwards
    respostas.muda(ctx, casa / NOVA)
    assert Prova.le(casa / NOVA).exercicios == prova.exercicios


def test_uma_dentro_da_outra(casa, ctx, monkeypatch):
    velha = antiga(casa)
    antes = foto(velha)
    with pytest.raises(OSError):
        respostas.muda(ctx, velha / "ft42" / "work")
    assert foto(velha) == antes and ctx.pasta == velha


def test_um_exame_a_decorrer_no_destino_tambem_trava(casa, ctx):
    velha, nova = antiga(casa), casa / NOVA
    trabalho.guarda(velha)
    prova = Prova.comeca(ctx, nova, "02", 60)
    antes = foto(velha), foto(nova)
    with pytest.raises(trabalho.ExameADecorrer):
        respostas.muda(ctx, nova)
    assert (foto(velha), foto(nova)) == antes and ctx.pasta == velha
    assert Prova.le(nova).a_decorrer
    dito = " ".join(definicoes._muda(ctx, velha, nova).message.split())
    assert "exame a decorrer em `~/ft42/work`" in dito
    prova.termina()
    #: What is put aside is said, ft42's own notes too.
    (nova / ".sessao.json").write_text("{}")
    dito = definicoes._muda(ctx, velha, nova).message
    assert ".sessao.old.json" in dito


def test_work_por_outro_caminho_tambem_se_protege(casa):
    clone = casa / "ft42"
    shutil.rmtree(clone / ".git")
    subprocess.run(["git", "init", "-q", clone], check=True)
    shutil.copy(RAIZ / ".gitignore", clone / ".gitignore")
    feito = subprocess.run(
        [sys.executable, clone / "bin" / "ft42", "drill", "--status",
         "--dir", "../work"], env=ambiente(casa), cwd=clone / "src",
        capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert feito.returncode == 0, feito.stderr
    escrita = casa / NOVA / "rendu" / "a.c"
    escrita.write_text(CERTO)
    subprocess.run(["git", "-C", clone, "clean", "-fdxq", "work"],
                   capture_output=True)
    subprocess.run(["git", "-C", clone, "clean", "-fdxq"],
                   capture_output=True)
    assert escrita.read_text() == CERTO


def test_o_git_do_aluno_vai_mesmo_sem_commits(casa, ctx):
    velha, nova = antiga(casa), casa / NOVA
    subprocess.run(["git", "init", "-q", "-b", "treino", velha], check=True)
    (velha / ".git" / "description").write_text("os meus treinos\n")
    trabalho.cria(nova)  # with ours there already
    trabalho.guarda(velha)
    feito = respostas.muda(ctx, nova)
    assert foto(nova / ".git") == foto(velha / ".git")
    assert not feito.ao_lado


def test_dois_ao_mesmo_tempo_e_um_leva_ctrl_c(casa, ctx, monkeypatch):
    """The other one runs whole in the middle of this one's copy."""
    velha, copia, vezes = antiga(casa), shutil.copyfileobj, []
    antes = foto(velha)
    outro = f"""
import sys
sys.path[:0] = [{str(casa / 'ft42/src')!r}]
from ft42 import app, respostas, trabalho
from ft42.ui import definicoes
with app.Context(lang="pt") as ctx:
    print(definicoes._muda(ctx, trabalho.usual(), trabalho.do_clone()).message)
"""

    def a_meio(de, para, *_):
        copia(de, para)
        vezes.append(1)
        if len(vezes) == 4:
            vezes.append(subprocess.run(
                [sys.executable, "-c", outro], env=ambiente(casa),
                capture_output=True, text=True))
            raise KeyboardInterrupt

    monkeypatch.setattr(shutil, "copyfileobj", a_meio)
    with pytest.raises(KeyboardInterrupt):
        respostas.muda(ctx, casa / NOVA)
    agora = foto(trabalho.usual())
    assert {n for n in antes if n not in agora} == set()
    assert foto(velha) == antes
    assert "Outro ft42 está a mudar a pasta" in vezes[-1].stdout, vezes[-1]
    monkeypatch.setattr(shutil, "copyfileobj", copia)
    respostas.muda(ctx, casa / NOVA)  # the lock went with the interruption


def test_ao_desistir_so_tira_o_que_e_seu(casa, tmp_path, monkeypatch):
    """A file exactly like the one it put, but put by somebody else."""
    velha, nova = antiga(casa), casa / NOVA
    nova.mkdir()
    copia, vezes, deles = shutil.copyfileobj, [], []

    def a_meio(de, para, *_):
        copia(de, para)
        vezes.append(1)
        if len(vezes) == 4:
            posto = next(p for p in nova.rglob("*.c"))
            igual = posto.with_name("igual")
            igual.write_bytes(posto.read_bytes())
            os.replace(igual, posto)
            deles.append(posto)
            raise KeyboardInterrupt

    monkeypatch.setattr(shutil, "copyfileobj", a_meio)
    with pytest.raises(KeyboardInterrupt):
        trabalho.copia(velha, nova)
    assert [p for p in nova.rglob("*") if p.is_file()] == deles


# ---------------------------------------------------------------------------
#  On the screen
# ---------------------------------------------------------------------------

PERGUNTA = {"pt": "Passá-las para", "en": "Move them to",
            "fr": "Les passer dans"}
FEITO = {"pt": "Copiei e conferi", "en": "Copied and checked",
         "fr": "fichiers copiés et vérifiés"}


@pytest.mark.parametrize("lang", PERGUNTA)
def test_pergunta_uma_vez_e_o_sim_passa(casa, lang):
    velha = antiga(casa)
    antes = foto(velha)
    with ft42(casa, "--lang", lang) as s:
        assert s.le() and s.vt.onde(PERGUNTA[lang])
        assert s.vt.onde("~/ft42/work"), "\n".join(s.vt.linhas())
        s.linha("y")
        assert s.vt.onde(FEITO[lang]), "\n".join(s.vt.linhas())
    assert foto(velha) == antes and guardada(casa) == str(casa / NOVA)
    with ft42(casa, "--lang", lang) as s:
        assert s.le() and not s.vt.onde(PERGUNTA[lang])


@pytest.mark.parametrize("tecla", ["", "n", "9"])
def test_sem_o_sim_fica_tudo_como_esta(casa, tecla):
    velha = antiga(casa)
    antes = foto(velha)
    with ft42(casa) as s:
        assert s.le() and s.vt.onde(PERGUNTA["pt"])
        s.linha(tecla)
    assert foto(velha) == antes and not (casa / NOVA).exists()
    with ft42(casa) as s:
        assert s.le() and not s.vt.onde(PERGUNTA["pt"])
    assert corre(casa, "drill", "--status").stdout.count(f"{VELHA}/rendu")


@pytest.mark.parametrize("lang,titulo,ja", [
    ("pt", "Definições", "é a que usas"),
    ("en", "Settings", "the one you use"),
    ("fr", "Réglages", "celui que tu utilises")])
def test_definicoes(casa, lang, titulo, ja):
    velha = antiga(casa)
    trabalho.guarda(velha, perguntado=True)
    with ft42(casa, "--lang", lang) as s:
        assert s.le() and s.vt.onde(f"10  {titulo}") or s.vt.onde(titulo), \
            "\n".join(s.vt.linhas())
        s.linha("10")
        assert s.vt.onde("~/ft42-rendu"), "\n".join(s.vt.linhas())
        s.linha("5")
        assert s.vt.onde(ja), "\n".join(s.vt.linhas())
        s.linha("1")
        assert s.vt.onde(PERGUNTA[lang])
        s.linha("y")
        assert s.vt.onde(FEITO[lang]), "\n".join(s.vt.linhas())
        s.linha("b")
        assert s.vt.onde("~/ft42/work"), "\n".join(s.vt.linhas())


def test_a_pasta_guardada_desapareceu(casa):
    velha = antiga(casa)
    (casa / "disco").mkdir()
    trabalho.guarda(casa / "disco" / "treino", perguntado=True)
    with ft42(casa) as s:
        assert s.le() and s.vt.onde("Não encontro a pasta"), \
            "\n".join(s.vt.linhas())
        s.linha("")
    with ft42(casa, "shell", "make/001") as s:
        assert s.le() and s.vt.onde("não está lá. Menu, Definições, Pasta."), \
            "\n".join(s.vt.linhas())
    #: Without a yes, no other one is started.
    feito = corre(casa, "drill", "--grade")
    assert feito.returncode == 2 and "Definições" in " ".join(
        (feito.stdout + feito.stderr).split())
    assert not (casa / "disco" / "treino").exists()
    with ft42(casa) as s:
        s.le()
        s.linha("y")
        assert s.vt.onde("ficam agora em")
    assert guardada(casa) == str(velha)


def test_o_drill_aberto_segue_a_pasta(casa, ctx):
    velha = antiga(casa)
    with ft42(casa, "drill") as s:
        s.le()
        respostas.muda(ctx, casa / NOVA)
        s.linha("status")
        assert s.vt.onde("ft42/work/rendu/ft_strlen"), \
            "\n".join(s.vt.linhas())
    assert velha.is_dir()


DOIS = {"pt": "Tens respostas em dois sítios", "en": "answers in two places",
        "fr": "des réponses à deux endroits"}


@pytest.mark.parametrize("lang", DOIS)
def test_respostas_nos_dois_sitios_dizem_se_uma_vez(casa, lang):
    velha = antiga(casa)
    (casa / NOVA / "rendu").mkdir(parents=True)
    antes = foto(velha)
    with ft42(casa, "--lang", lang) as s:
        assert s.le() and s.vt.onde(DOIS[lang]), "\n".join(s.vt.linhas())
        assert s.vt.onde("~/ft42-rendu") and s.vt.onde("~/ft42/work")
        s.linha("q")
    with ft42(casa, "--lang", lang) as s:
        assert s.le() and not s.vt.onde(DOIS[lang])
    assert foto(velha) == antes


def test_quem_so_usa_o_drill_tambem_fica_a_saber(casa):
    antiga(casa)
    (casa / NOVA / "rendu").mkdir(parents=True)
    corre(casa, "drill", "--status")  # it notes the folder down, and is quiet
    ditos = [DOIS["pt"] in corre(casa, "drill").stdout for _ in range(2)]
    assert ditos == [True, False]


def test_uma_home_sem_trincos_muda_na_mesma(casa, ctx, monkeypatch):
    """Some network homes, as at a school, answer that there are none."""
    def sem_trincos(*_):
        raise OSError(errno.ENOLCK, "No locks available")

    antiga(casa)
    monkeypatch.setattr(trabalho.fcntl, "flock", sem_trincos)
    respostas.muda(ctx, casa / NOVA)
    assert Path(guardada(casa)) == casa / NOVA


def test_sem_trincos_quem_desiste_nao_tira_o_que_esta_em_uso(casa, ctx,
                                                             monkeypatch):
    """The other one found the same files there, and moved before the Ctrl-C."""
    def sem_trincos(*_):
        raise OSError(errno.ENOLCK, "No locks available")

    velha, copia, vezes = antiga(casa), shutil.copyfileobj, []
    antes = foto(velha)
    monkeypatch.setattr(trabalho.fcntl, "flock", sem_trincos)

    def a_meio(de, para, *_):
        copia(de, para)
        vezes.append(1)
        if len(vezes) == 4:
            respostas.muda(ctx, casa / NOVA)
            raise KeyboardInterrupt

    monkeypatch.setattr(shutil, "copyfileobj", a_meio)
    with pytest.raises(KeyboardInterrupt):
        respostas.muda(ctx, casa / NOVA)
    assert Path(guardada(casa)) == casa / NOVA
    assert {n for n in antes if n not in foto(casa / NOVA)} == set()
