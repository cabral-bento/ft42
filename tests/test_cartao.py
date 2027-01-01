"""The card on top of an exercise, on a 24x80 terminal, without scrolling.

«I cannot find where to send the code, nor how»: on opening, the answer's path
whole on one line and what to press; after a failure, the first error and the
path; after passing, the ✔ and the path of the next one. In all the exercises
and in the three languages, because it is the long title or the language with
the long words that pushes the path out of sight.

The verdicts here are made up, and at their worst: a title of two lines, an
evidence of a hundred. What the real graders say is in
`test_cartao_corretores`.
"""

from __future__ import annotations

import contextlib
import os
import re
import shlex
import site
import subprocess
import sys

import pytest

from ft42 import app, correcao, rendu, respostas
from ft42.cli import build_parser
from ft42.core import idioma
from ft42.core.progress import Progress
from ft42.core.verdict import Fault, Finding, Report, Severity
from ft42.ui import exercicio, relatorio, terminal
from ft42.ui.screen import Palette
from terminal24 import PROMPT, RAIZ, Sessao, desenha, ft42

TRILHOS = ("shell", "make", "exame", "python")
LINGUAS = ("pt", "en", "fr")
C = "exame/020-ft_strcpy"
CERTO, ERRADO = "certo certo\n", "errado errado\n"
#: The line that differs, far from the start and wider than the terminal.
QUIS = "L" * 90 + "QUIS" + "x" * 90
VEIO = "L" * 90 + "VEIO" + "x" * 90


class Corretor:
    """Says «right» to `CERTO`, and to the rest the longest failure there is."""

    def __init__(self, exercise) -> None:
        self.id = exercise.id

    def check(self, answer: str) -> Report:
        if answer.strip() == CERTO.strip():
            return Report(self.id, passed_cases=17, total_cases=17)
        comum = "\n".join(f"linha {n}" for n in range(60))
        return Report(self.id, total_cases=17, findings=[Finding(
            Severity.FAIL, "caso 1 " + "com um título muito comprido " * 8,
            why="porque " * 24, fix="arranja " * 24,
            evidence=f"argumentos: \"a\"\nesperado:\n{comum}\n{QUIS}\n"
                     f"--- obtido:\n{comum}\n{VEIO}\n")])


@pytest.fixture
def casa(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    return tmp_path


@pytest.fixture
def abre_ctx(casa, monkeypatch):
    """`ctx` in a language, with the made-up grader."""
    monkeypatch.setattr(app.Context, "runner_for", lambda _, e: Corretor(e))
    with contextlib.ExitStack() as pilha:
        def abre(lang="pt"):
            idioma.define(lang)
            return pilha.enter_context(app.Context(
                casa / "p.db", palette=Palette(enabled=False), lang=lang))
        yield abre


#: From the last one in C, the next is the track that teaches Python: the exams
#: in Python are a chain of their own.
SEGUIDOS = (*TRILHOS, "exame-py/03")


def seguidos(ctx, trilho: str) -> list:
    return [e for e in ctx.track(trilho)
            if trilho != "exame" or e.id.startswith("exame/")]


def ficheiro(e) -> str:
    """The answer's file; empty in the exercises that ask for a command."""
    return getattr(e, "filename", "")


def caminho(e) -> str:
    """Where the answer goes, written by hand and not asked of the screen."""
    pasta = e.title if e.id.startswith("exame") else e.id.replace("/", "-")
    return f"~/ft42-rendu/rendu/{pasta}/{e.filename}"


def escreve(ctx, e, texto: str) -> None:
    alvo = respostas.resposta(ctx.pasta, e)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(texto)


def linha_do_caminho(vt, e) -> int:
    """The line that has the path, whole: a double click takes it."""
    onde = [n for n, linha in enumerate(vt.linhas(), 1)
            if linha.split()[-1:] == [caminho(e)]]
    assert len(onde) == 1, f"{e.id}: o caminho não se vê\n" + "\n".join(
        vt.linhas())
    return onde[0]


def diz_enter(texto: str) -> bool:
    return bool(re.search(r"\b(enter|entrée)\b", texto))


def confere_ao_abrir(vt, e, depois_de=None) -> None:
    """In sight, with nothing pressed: where, in what, and what to press."""
    linhas = vt.linhas()
    assert vt.rolou == 0 and linhas[vt.y] == PROMPT, e.id
    #: A sign only when something happened: opening is not it.
    assert re.match(r" [^\W\d_]" if depois_de is None else " ✔ ", linhas[2]), \
        f"{e.id}: {linhas[2]}"
    if depois_de is not None:
        assert depois_de.title[:40] in linhas[2], e.id
    assert diz_enter(linhas[3]), f"{e.id}: {linhas[3]}"
    if ficheiro(e):
        #: Under the message, when there is one too long for the band.
        aviso = not re.match(r" +(Ficheiro|File|Fichier|Pasta|Folder|Dossier)\b",
                             vt.linhas()[5])
        assert linha_do_caminho(vt, e) <= (12 if aviso else 8), \
            f"{e.id}: o cartão cresceu"


def confere_a_falha(vt, e) -> None:
    linhas = vt.linhas()
    assert vt.rolou == 0 and linhas[vt.y] == PROMPT, e.id
    #: A title longer than the band goes whole to the start of the body.
    assert linhas[2].startswith(" ✘ ") and linhas[5].startswith(
        " ✘ caso 1"), f"{e.id}: {linhas[2:6]}"
    #: With several lines, what grades is the empty one.
    assert diz_enter(linhas[3]) or exercicio.Exercise(e).varias_linhas and re.search(
        "linha vazia corrige|empty line grades it|ligne vide corrige",
        linhas[3]), f"{e.id}: {linhas[3]}"
    cartao = linhas[5:14]
    for sinal in ("QUIS", "VEIO"):
        assert any(sinal in linha for linha in cartao), f"{e.id}: {cartao}"
    if ficheiro(e):
        assert linha_do_caminho(vt, e) <= 14, f"{e.id}: o cartão cresceu"


# ===========================================================================
#  All of them, in the three languages
# ===========================================================================


@pytest.mark.parametrize("trilho", TRILHOS)
@pytest.mark.parametrize("lang", LINGUAS)
def test_ao_abrir_ve_se_onde_como_e_enter(abre_ctx, lang, trilho):
    ctx = abre_ctx(lang)
    for e in ctx.track(trilho):
        vt, = desenha(ctx, exercicio.abre(ctx, e))
        confere_ao_abrir(vt, e)


@pytest.mark.parametrize("trilho", TRILHOS)
@pytest.mark.parametrize("lang", LINGUAS)
def test_depois_de_falhar_ve_se_o_erro(abre_ctx, lang, trilho):
    """With the statement scrolled before: the error is what matters now."""
    ctx = abre_ctx(lang)
    for e in ctx.track(trilho):
        errada = ERRADO.strip()
        if ficheiro(e):
            escreve(ctx, e, ERRADO)
            errada = ""
        vt = desenha(ctx, exercicio.abre(ctx, e), ["n", errada])[-1]
        confere_a_falha(vt, e)


@pytest.mark.parametrize("trilho", SEGUIDOS)
@pytest.mark.parametrize("lang", LINGUAS)
def test_depois_de_passar_veem_se_o_visto_e_o_caminho(
        abre_ctx, monkeypatch, lang, trilho):
    """A whole track, one after the other, with nothing but the answers."""
    ctx = abre_ctx(lang)
    todos = seguidos(ctx, trilho)
    for e in todos:
        if ficheiro(e):
            escreve(ctx, e, CERTO)
    abertos, abre = [], exercicio.abre
    monkeypatch.setattr(exercicio, "abre", lambda ctx, e, *resto: (
        abertos.append(e), abre(ctx, e, *resto))[1])
    certa = CERTO.strip() if trilho == "shell" else ""
    vistos = desenha(ctx, exercicio.abre(ctx, todos[0]),
                     [certa] * (len(todos) - 1))
    assert {e.id for e in abertos} == {e.id for e in todos}
    for vt, antes, e in zip(vistos[1:], abertos, abertos[1:]):
        confere_ao_abrir(vt, e, depois_de=antes)


#: The same on a real terminal, in one process: what `desenha` cannot see is
#: what the terminal itself does with the keys and with the screen.
NO_TERMINAL = """
import sys
sys.path[:0] = [{src!r}, {tests!r}]
from ft42 import app
from ft42.ui import exercicio, terminal
from test_cartao import Corretor
app.Context.runner_for = lambda _, e: Corretor(e)
with app.Context(lang="pt") as ctx:
    app.run(ctx, exercicio.abre(ctx, ctx.track({trilho!r})[0]))
"""


@pytest.mark.parametrize("trilho", ["make", "exame", "python"])
def test_os_625_num_terminal(casa, trilho):
    with app.Context(casa / "fora.db", lang="pt") as ctx:
        por_abrir = {e.title: e for e in seguidos(ctx, trilho)}
        ordem = seguidos(ctx, trilho)
    pasta = casa / "ft42-rendu"
    env = {k: v for k, v in os.environ.items() if k not in ("COLUMNS", "LINES")}
    #: It imports this file, and so pytest, which may be installed in the real
    #: home: `pip install --user`, or the system's pip.
    env.update(HOME=str(casa), TERM="xterm-256color",
               PYTHONUSERBASE=site.getuserbase())
    programa = NO_TERMINAL.format(src=str(RAIZ / "src"),
                                  tests=str(RAIZ / "tests"), trilho=trilho)
    with Sessao(sys.executable, "-c", programa, env=env) as s:
        assert s.le(), s.bruto
        antes, e = None, ordem[0]
        for _ in ordem:
            por_abrir.pop(e.title, None)
            confere_ao_abrir(s.vt, e, depois_de=antes)
            alvo = respostas.resposta(pasta, e)
            alvo.write_text(ERRADO)
            s.linha("n")
            s.linha("")
            confere_a_falha(s.vt, e)
            if not por_abrir:
                break
            alvo.write_text(CERTO)
            s.linha("")
            antes = e
            e = next(o for o in ordem if o.id == respostas.em_subject(pasta)[0])
        assert not por_abrir
        s.linha("q")
        assert not s.vivo and s.fecha() == 0


# ===========================================================================
#  The path works where it is pasted
# ===========================================================================


@pytest.mark.parametrize("onde", [
    "ft42-rendu", "os meus treinos/ft42", "ça c'est $HOME `x`/*/ft42",
    "/fora/de casa"])
def test_gravar_no_caminho_mostrado_funciona(abre_ctx, casa, tmp_path_factory,
                                             onde):
    """Copied to a shell in another folder, in each of them."""
    ctx = abre_ctx()
    if onde.startswith("/"):
        ctx.pasta = tmp_path_factory.mktemp("fora") / "de casa"
    else:
        ctx.pasta = casa / onde
    comandos, alvos = [], []
    exs = [e for e in ctx.exercises if ficheiro(e)]
    assert len(exs) == 651
    for e in exs if onde == "ft42-rendu" else exs[::25]:
        vt, = desenha(ctx, exercicio.abre(ctx, e), cols=200)
        mostrado, = [linha.split(maxsplit=1)[1] for linha in vt.linhas()
                     if linha.rstrip("'").endswith("/" + e.filename)]
        comandos.append(f"printf %s {shlex.quote(e.id)} > {mostrado}")
        alvos.append((respostas.resposta(ctx.pasta, e), e.id))
    outra = tmp_path_factory.mktemp("outra")
    subprocess.run(["bash", "-e"], input="\n".join(comandos), text=True,
                   cwd=outra, env={**os.environ, "HOME": str(casa)}, check=True)
    for alvo, eid in alvos:
        assert alvo.read_text() == eid


def test_o_drill_mostra_um_caminho_que_funciona(abre_ctx, casa, capsys,
                                                monkeypatch, tmp_path_factory):
    """`--dir` relative and with spaces: neither works as it was typed."""
    ctx = abre_ctx()
    monkeypatch.chdir(casa)
    treino = casa / "os meus treinos"
    for args, pergunta in ((["--status"], "resposta"), (["--grade"], "cria ")):
        rendu.cmd_rendu(ctx, build_parser().parse_args(
            ["drill", "--dir", "os meus treinos", *args]))
        mostrado = next(linha for linha in capsys.readouterr().out.splitlines()
                        if pergunta in linha).split(pergunta, 1)[1].strip()
        subprocess.run(["bash", "-ec", f"printf x > {mostrado}"],
                       cwd=tmp_path_factory.mktemp("outra"), check=True)
        eid, alvo = respostas.em_subject(treino)
        assert alvo.read_text() == "x" and "/ft42-" not in str(alvo)
        alvo.unlink()
    assert shlex.quote(str(alvo)) in (
        treino / "subject" / "subject.txt").read_text()


@pytest.mark.parametrize("cols", [40, 60, 120])
def test_num_terminal_estreito_o_caminho_dobra_nas_barras(abre_ctx, cols):
    ctx = abre_ctx()
    e = ctx.by_id["exame/016-dernier_mot_retour"] \
        if "exame/016-dernier_mot_retour" in ctx.by_id \
        else max((e for e in ctx.track("exame")), key=lambda e: len(caminho(e)))
    vt, = desenha(ctx, exercicio.abre(ctx, e), cols=cols, rows=30)
    partes, dentro = [], False
    for linha in vt.linhas():
        linha = linha.removeprefix(" Ficheiro  ")
        dentro = dentro or linha.strip().startswith("~/ft42-rendu/")
        if dentro and linha.strip():
            partes.append(linha.strip())
        if dentro and linha.endswith(e.filename):
            break
    assert "".join(partes) == caminho(e)
    assert all(parte.endswith("/") for parte in partes[:-1])
    assert vt.rolou == 0 and (cols < 80 or len(partes) == 1)


# ===========================================================================
#  Grading
# ===========================================================================


@pytest.mark.parametrize("comando", ["", "grademe"])
def test_a_janela_volta_ao_topo(abre_ctx, comando):
    ctx = abre_ctx()
    e = ctx.by_id[C]
    escreve(ctx, e, ERRADO)
    vistos = desenha(ctx, exercicio.abre(ctx, e), ["n", "n", comando])
    assert not vistos[2].onde(caminho(e)), "nem tinha rolado"
    confere_a_falha(vistos[3], e)


def test_a_solucao_pedida_ve_se(abre_ctx):
    """It opened below the statement, out of sight, and nothing changed. Now it
    is offered, and shown only to whoever asks for it and says yes."""
    ctx = abre_ctx()
    e = ctx.by_id[C]
    escreve(ctx, e, ERRADO)
    #: The same file graded again is not another attempt.
    vistos = desenha(ctx, exercicio.abre(ctx, e), [
        "", lambda: escreve(ctx, e, ERRADO + "2"),
        "", lambda: escreve(ctx, e, ERRADO + "3"), "", "n", "h", "y"])
    assert vistos[3].onde("h  ver a solução"), "não diz que já a podes ver"
    assert vistos[5].onde("y ver a solução")
    primeira = next(l for l in e.solution.splitlines() if l.strip())
    assert not any(vt.onde(primeira.strip()) for vt in vistos[:6])
    assert vistos[6].onde(primeira.strip()) and vistos[6].onde(caminho(e))


def test_a_explicacao_do_que_passou_le_se_inteira(abre_ctx):
    """It gives its space to the card, and scrolls whole after it."""
    ctx = abre_ctx()
    e = max(ctx.track("make"), key=lambda e: len(e.explanation))
    escreve(ctx, e, CERTO)
    vistos = desenha(ctx, exercicio.abre(ctx, e), ["", *["n"] * 6])[1:]
    lido = "\n".join("\n".join(vt.linhas()[4:20]) for vt in vistos)
    canvas = ctx.canvas()
    canvas.text(e.explanation.strip(), indent="  ")
    for linha in canvas.lines:
        assert linha.rstrip() in lido, linha
    assert vistos[0].linhas()[2].startswith(" ✔ ")


def test_tres_enters_seguidos_sao_uma_tentativa(casa):
    """Someone impatient, while the compiler is running."""
    with ft42("--lang", "pt", "shell", C, home=casa) as s:
        s.le()
        alvo = casa / "ft42-rendu/rendu/ft_strcpy/ft_strcpy.c"
        alvo.write_text("int errado;\n")
        s.envia("\r")
        #: «A corrigir…» is on the screen: from here on, they are impatient.
        s.le(pronto=lambda vt: vt.onde("a corrigir"), calma=0)
        s.envia("\r\r")
        s.le()
        assert s.vt.onde("✘")
        s.linha("q")
    with Progress(casa / ".ft42" / "progress.db") as progresso:
        assert progresso.stats(C).attempts == 1


def test_so_num_ficheiro_se_descartam_as_teclas(abre_ctx, monkeypatch):
    """In the shell, what is typed ahead is the next answer."""
    ctx, ordem = abre_ctx(), []
    avalia = correcao.avalia
    monkeypatch.setattr(correcao, "avalia", lambda *a: (
        ordem.append("corrige"), avalia(*a))[1])
    monkeypatch.setattr(terminal, "descarta_teclas",
                        lambda: ordem.append("descarta"))
    escreve(ctx, ctx.by_id[C], ERRADO)
    desenha(ctx, exercicio.abre(ctx, ctx.by_id[C]), [""])
    assert ordem == ["corrige", "descarta"]
    desenha(ctx, exercicio.abre(ctx, ctx.by_id["shell/001"]), ["ls -l"])
    assert ordem[2:] == ["corrige"]


def test_num_ficheiro_as_teclas_sao_teclas(abre_ctx):
    """It took every word as an answer: no arrows, and `/pipe` was graded."""
    ctx = abre_ctx()
    e = ctx.by_id[C]
    vistos = desenha(ctx, exercicio.abre(ctx, e), [
        terminal.BAIXO, terminal.CIMA, "/pipe", "b", "?", "b",
        "char *ft_strcpy(char *a, char *b)", "42"])
    assert vistos[1].onde("p texto acima") \
        and not vistos[2].onde("p texto acima")
    assert vistos[3].onde("Procura: pipe")
    assert vistos[5].onde("Teclas válidas em")
    for vt in vistos[7:]:
        assert vt.onde("não se escreve aqui") and linha_do_caminho(vt, e)
    assert ctx.progress.stats(e.id).attempts == 0


@pytest.mark.parametrize("nome", ["031-broken_gnl", "032-tsp"])
def test_ficheiro_inicial_intacto_nao_conta(abre_ctx, nome):
    ctx = abre_ctx()
    e = ctx.by_id[f"exame/{nome}"]
    vistos = desenha(ctx, exercicio.abre(ctx, e), ["", "n", "grademe"])
    alvo = respostas.resposta(ctx.pasta, e)
    assert alvo.read_text().strip() == e.starter.strip()
    assert ctx.progress.stats(e.id).attempts == 0
    for vt in (vistos[1], vistos[3]):
        assert vt.onde("como veio") and vt.onde(caminho(e)) \
            and not vt.onde("✘")
    alvo.write_text(alvo.read_text() + "\n")
    confere_a_falha(desenha(ctx, exercicio.abre(ctx, e), [""])[1], e)
    assert ctx.progress.stats(e.id).attempts == 1


@pytest.mark.parametrize("porque", ["só de leitura", "é um ficheiro"])
@pytest.mark.parametrize("lang", LINGUAS)
def test_pasta_so_de_leitura(abre_ctx, casa, lang, porque):
    """The statement opens, the card says why, and enter tries again."""
    ctx = abre_ctx(lang)
    raiz = casa / "raiz"
    if porque == "é um ficheiro":
        raiz.write_text("")
    elif os.geteuid() == 0:
        pytest.skip("root escreve em todo o lado")
    else:
        raiz.mkdir(mode=0o555)
    ctx.pasta = raiz / "ft42-rendu"
    e = ctx.by_id[C]

    def arranja():
        raiz.unlink() if raiz.is_file() else raiz.chmod(0o755)

    try:
        vistos = desenha(ctx, exercicio.abre(ctx, e), ["", "n"])
        for vt in vistos[:2]:
            assert vt.onde("⚠") and vt.rolou == 0
            assert vt.onde("Not a directory" if porque == "é um ficheiro"
                           else "Permission denied"), vt.linhas()
            assert vt.onde("Assignment name")
        assert ctx.progress.stats(e.id).attempts == 0
    finally:
        arranja()
    depois = desenha(ctx, exercicio.abre(ctx, e), [""])[1]
    assert not depois.onde("⚠")
    assert respostas.resposta(ctx.pasta, e).parent.is_dir()


@pytest.mark.parametrize("lang", LINGUAS)
def test_o_ecra_diz_onde_ficou_o_que_mudaste(abre_ctx, casa, lang):
    """Also with the longest name there is, and also after passing."""
    ctx = abre_ctx(lang)
    longo = max(ctx.track("exame"), key=lambda e: len(e.title))
    seguinte = ctx.next_after(longo)
    desenha(ctx, exercicio.abre(ctx, longo))
    subject = ctx.pasta / "subject"
    (subject / "main.c").write_text("/* os meus casos */\n")
    escreve(ctx, longo, CERTO)
    vt = desenha(ctx, exercicio.abre(ctx, longo), [""])[1]
    guardada = f"~/ft42-rendu/subject-{longo.title}"
    assert vt.onde(guardada), vt.linhas()
    confere_ao_abrir(vt, seguinte, depois_de=longo)
    assert (casa / guardada[2:] / "main.c").read_text() \
        == "/* os meus casos */\n"


def test_uma_resposta_de_uma_linha_nao_pede_outra(abre_ctx):
    """`echo copiado` ends in «do» and `<<<` has `<<`: both asked for more."""
    assert not exercicio._wants_more("echo copiado")
    assert not exercicio._wants_more('wc -w <<< "uma duas"')
    for abre in ("for x in 1 2; do", "if true;then", "do", "cat <<FIM",
                 "cat <<-'FIM' > f"):
        assert exercicio._wants_more(abre), abre
    ctx = abre_ctx()
    for e in ctx.track("shell"):
        if "\n" not in e.solution.strip():
            assert not exercicio._wants_more(e.solution), e.id


@pytest.mark.parametrize("prova, ve_se", [
    ("", "porque"),
    ("uma linha qualquer", "uma linha qualquer"),
    ("esperado:\n…\nLINHA\n…\n--- obtido:\n…\nOUTRA\n…", "OUTRA"),
    ("esperado:\nigual \n--- obtido:\nigual", "porque"),
    ("--- obtido:\nsem o outro lado", "sem o outro lado"),
    ("f.c: In function\nf.c:3:1: error: isto\nf.c:9:1: error: e isto",
     "f.c:3:1: error: isto"),
    #: The linker says why first, and the compiler only that it failed.
    ("/usr/bin/ld: /tmp/ft42-c-x1/f.o: in function `main':\n"
     "f.c:(.text+0xe): undefined reference to `foo'\n"
     "collect2: error: ld returned 1 exit status",
     "f.c:(.text+0xe): undefined reference to `foo'"),
    ("/usr/bin/ld: /tmp/ft42-c-x1/f.o: in function `main':\n"
     "f.c:(.text+0x0): multiple definition of `main'; g.o:g.c: first defined "
     "here\ncollect2: error: ld returned 1 exit status",
     "multiple definition of `main'"),
    ('Undefined symbols for architecture arm64:\n  "_foo", referenced from:\n'
     "      _main in f.o\nld: symbol(s) not found for architecture arm64\n"
     "clang: error: linker command failed with exit code 1",
     '"_foo", referenced from:'),
    ('  File "f.py", line 2\n    x\nZeroDivisionError: zero', "ZeroDivisionError"),
])
def test_o_primeiro_erro_em_qualquer_formato(prova, ve_se):
    """The evidence is the graders' to change: the card shows what there is."""
    achado = Finding(Severity.FAIL, "título", why="porque", evidence=prova)
    linhas = relatorio.primeiro_erro(achado, 77)
    assert 1 <= len(linhas) <= 2 and ve_se in " ".join(linhas), linhas
    assert all(linha.strip() and len(linha) <= 77 for linha in linhas)


def test_o_que_o_programa_escreve_nao_mexe_no_ecra(abre_ctx, monkeypatch):
    """The card shows output of the person's program: always neutralized."""
    ctx = abre_ctx()
    mau = "\x1b[2J\x1b[H\x1b[31mapagado\x07"
    monkeypatch.setattr(Corretor, "check", lambda self, _: Report(
        self.id, total_cases=1, findings=[Finding(
            Severity.FAIL, "caso 1 " + mau, why=mau, fix=mau,
            evidence=f"esperado:\nx\n--- obtido:\n{mau}\n")]))
    e = ctx.by_id[C]
    escreve(ctx, e, ERRADO)
    vt = desenha(ctx, exercicio.abre(ctx, e), [""])[1]
    assert vt.linhas()[2].startswith(" ✘ caso 1") and linha_do_caminho(vt, e)


@pytest.mark.parametrize("fault", [f for f in Fault if not f.blames_student])
def test_uma_falha_que_nao_e_da_pessoa_nao_manda_corrigir(
        abre_ctx, monkeypatch, fault):
    ctx = abre_ctx()
    monkeypatch.setattr(Corretor, "check", lambda self, _: Report(
        self.id, total_cases=1, findings=[Finding(
            Severity.FAIL, "a referência não compila", fault=fault)]))
    e = ctx.by_id[C]
    escreve(ctx, e, ERRADO)
    vt = desenha(ctx, exercicio.abre(ctx, e), [""])[1]
    assert vt.linhas()[2].startswith(" ⚠ ") and not vt.onde("✘")
    assert vt.onde(fault.rotulo) and not vt.onde("Corrige")
    assert linha_do_caminho(vt, e)
