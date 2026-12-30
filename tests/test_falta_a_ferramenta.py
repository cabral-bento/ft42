"""With a tool missing there is no verdict: nobody passes, nobody fails, no
attempt is spent, and the screen says what to install.

The answer is compared with a reference run on the same machine. Without
`make`, both sides stopped at the same missing program, and any text passed.
"""

from __future__ import annotations

import shutil

import pytest

from ft42 import correcao, rendu, respostas
from ft42.cli import build_parser
from ft42.core import cpack, jail, makeex, makepack, pyex, shellex, shellpack
from ft42.core.cex import CRunner
from ft42.core.corretor import corrige
from ft42.core.idioma import define
from ft42.core.project import evaluate, load_subjects
from ft42.core.verdict import Outcome
from ft42.ui import screens
from terminal24 import desenha
from test_duas_portas import poe_o_exame, tentativas
from test_ecras_shell import abre_ctx, ecra  # noqa: F401

pytestmark = pytest.mark.skipif(
    not all(map(shutil.which, ("make", "cc", "nm", "python3", "sed", "tar"))),
    reason="takes the tools away one by one, and needs them all")

LIXO = "lixo que nao e Makefile"
#: No exam asks for a Makefile.
PORTAS = ("menu", "grade", "exam", "exam-grade")
DIZ = {
    "pt": ("Resposta não avaliada: falta `{}`", "Não é um chumbo.",
           "Não conta como tentativa"),
    "en": ("Answer not evaluated: `{}` is missing", "This is not a fail.",
           "It does not count as an attempt"),
    "fr": ("Réponse non évaluée : il manque `{}`", "Ce n'est pas un échec.",
           "Cela ne compte pas comme"),
}


#: What these exercises call. Not every program there is: a link for each one,
#: in each test, used up all the files `/tmp` can have.
PROGRAMAS = (
    "sh bash make cc gcc nm ar as ld python3 sed tar gzip grep awk env cat ls "
    "cp mv rm ln mkdir rmdir touch echo printf true false test head tail wc "
    "sort tr cut chmod find xargs sleep prlimit").split()


@pytest.fixture
def sem(tmp_path, monkeypatch):
    """Takes programs off the PATH, for ft42 and for what it runs. Without the
    box, which only has the folders of the system."""
    def tira(*nomes: str) -> None:
        pasta = tmp_path / "bin"
        pasta.mkdir()
        for nome in PROGRAMAS:
            onde = shutil.which(nome, path=jail.CAMINHO)
            if onde and nome not in nomes:
                (pasta / nome).symlink_to(onde)
        monkeypatch.setattr(jail, "CAMINHO", str(pasta))
        monkeypatch.setenv("PATH", str(pasta))
        monkeypatch.setattr(jail, "available",
                            lambda: jail.Isolation.REDIRECTED)
    return tira


def _de(lista, eid: str):
    return next(e for e in lista if e.id == eid)


def make(eid):
    return makeex.MakeRunner(_de(makepack.load_make_pack(), eid))


def shell(eid):
    return shellex.ShellRunner(_de(shellpack.load_shell_pack(), eid))


def c(eid):
    return CRunner(_de(cpack.load_c_pack(), eid))


def python(eid):
    return pyex.PyRunner(_de(pyex.load_py_pack(), eid))


#: One of each tester, an answer that is wrong, and what the reference calls:
#: in the answer, in the files the case starts with, and to look at the answer.
CASOS = [
    (make, "make/001", LIXO, "make"),
    (make, "make/003", "all:\n\t$(CC) main.c -o programa\n", "cc"),
    (make, "make/211", "$(error x)\n", "cc"),
    (make, "make/024", "all:\n\ttouch libft.a\n", "ar"),
    (shell, "shell/037", "false", "sed"),
    (shell, "shell/126", "true", "tar"),
    (c, "exame/020-ft_strcpy", "char *ft_strcpy(char *s1, char *s2)\n"
     "{\n\t(void)s2;\n\treturn (s1);\n}\n", "cc"),
    (c, "exame/020-ft_strcpy", "#include <string.h>\n"
     "char *ft_strcpy(char *s1, char *s2)\n{\n\treturn (strcpy(s1, s2));\n}\n",
     "nm"),
    (python, "python/001", "raise SystemExit(3)\n", "python3"),
]


@pytest.mark.parametrize("tester, eid, errada, falta", CASOS,
                         ids=[f"{c[1]}-{c[3]}" for c in CASOS])
def test_sem_a_ferramenta_ninguem_passa_nem_chumba(
        sem, tester, eid, errada, falta):
    corretor = tester(eid)
    certa = corretor.exercise.solution
    assert corrige(corretor, certa, eid).resolvido
    assert corrige(corretor, errada, eid).exit_code == 1
    sem(falta)
    for resposta in (errada, certa):
        visto = corrige(corretor, resposta, eid)
        assert correcao.por_avaliar(visto), visto.findings
        assert visto.exit_code == 2
        achado, = visto.not_student_fault
        assert f"`{falta}`" in achado.title
        assert "sudo apt install" in achado.fix


def _make(solution="all:\n\ttrue\n", **case):
    return makeex.MakeRunner(makeex.MakeExercise(
        id="prova/sem", title="sem", level=0, statement="x",
        solution=solution, cases=(makeex.MakeCase(**case),)))


def _shell(solution="true", **case):
    return shellex.ShellRunner(shellex.ShellExercise(
        id="prova/sem", title="sem", level=0, statement="x",
        solution=solution, cases=(shellex.Case(**case),)))


#: A program no machine has, in each place where a reference can call it.
NAO_HA = {
    "a recipe": lambda: _make("all:\n\t@ft42-nao-ha\n"),
    "a recipe, said on the output": lambda: _make(
        "all:\n\t@ft42-nao-ha -x\n", steps=("make 2>&1",)),
    "the files of a Makefile": lambda: _make(setup="ft42-nao-ha"),
    "and the files went on": lambda: _make(setup="ft42-nao-ha; true"),
    "a command": lambda: _shell("ft42-nao-ha"),
    "a command, said on the output": lambda: _shell("ft42-nao-ha 2>&1"),
    "the files of a command": lambda: _shell(setup="ft42-nao-ha"),
    "and those files went on": lambda: _shell(setup="ft42-nao-ha; true"),
    "what looks at the answer": lambda: _shell(verifica=("ft42-nao-ha",)),
}


@pytest.mark.parametrize("onde", NAO_HA)
@pytest.mark.parametrize("lingua", ["", "pt"])
def test_uma_referencia_sem_um_programa_nao_aprova(monkeypatch, onde, lingua):
    """In the real box, where there is one. The files are made with the
    person's own language, in which the shell also says what is missing."""
    if lingua:
        monkeypatch.setenv("LC_ALL", "pt_PT.UTF-8")
        monkeypatch.setenv("LANGUAGE", lingua)
    corretor = NAO_HA[onde]()
    visto = corretor.check("all:\n\t@ft42-nao-ha\n" if isinstance(
        corretor, makeex.MakeRunner) else "true")
    assert correcao.por_avaliar(visto), visto.findings
    assert "`ft42-nao-ha`" in visto.findings[0].title


@pytest.mark.parametrize("tester, eid", [
    (make, "make/001"), (shell, "shell/001"), (python, "python/001")])
def test_sem_bash_diz_que_falta_o_bash(sem, tester, eid):
    corretor = tester(eid)
    sem("bash")
    visto = corretor.check(corretor.exercise.solution)
    assert correcao.por_avaliar(visto)
    assert "`bash`" in visto.findings[0].title


def test_sem_make_nem_que_o_exercicio_cale_os_erros(sem):
    corretor = _make(steps=("make 2>/dev/null",))
    sem("make")
    visto = corretor.check(LIXO)
    assert correcao.por_avaliar(visto)
    assert "`make`" in visto.findings[0].title


def test_um_comando_que_nao_existe_na_resposta_continua_a_chumbar():
    for corretor, resposta in ((shell("shell/037"), "sedd s/a/b/ receita.txt"),
                               (make("make/003"), "programa:\n\tccc main.c\n")):
        assert corretor.check(resposta).exit_code == 1


@pytest.mark.parametrize("erro, falta", [
    ("x.sh: line 1: ft42-x: command not found", "ft42-x"),
    ("/bin/sh: 1: ft42-x: not found", "ft42-x"),
    ("make: ft42-x: No such file or directory\nmake: *** [all] Error 127",
     "ft42-x"),
    ("make[1]: ft42-x: Command not found", "ft42-x"),
    ("env: 'ft42-x': No such file or directory", "ft42-x"),
    ("xargs: ft42-x: No such file or directory", "ft42-x"),
    ("cat: ft42-x: No such file or directory", ""),
    ("Makefile:1: ft42-x: No such file or directory", ""),
    ("find: 'ft42-x': No such file or directory", ""),
    ("sh: 1: sh: not found", ""),
])
def test_o_que_diz_que_falta_um_programa(erro, falta):
    from ft42.core import verifica

    achado = verifica.faltou(erro)
    assert (f"`{falta}`" in achado.title) if falta else achado is None


# ---------------------------------------------------------------------------
#  The doors
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lang", DIZ)
@pytest.mark.parametrize("porta, eid, falta, pacote", [
    *((porta, "make/001", "make", "make") for porta in PORTAS[:2]),
    *((porta, "exame/020-fizzbuzz", "cc", "gcc") for porta in PORTAS)])
def test_em_cada_porta_o_ecra_diz_o_que_instalar(
        abre_ctx, sem, capsys, tmp_path, porta, eid, falta, pacote,  # noqa: F811
        lang):
    ctx = abre_ctx(lang)
    e = ctx.by_id[eid]
    pasta = "rendu"
    if porta.startswith("exam"):
        pasta = poe_o_exame(ctx, eid)
        rendu.cmd_rendu(ctx, build_parser().parse_args(
            ["drill", "--exam", "--status"]))
    else:
        rendu.prepara(ctx, ctx.pasta, e)
    alvo = respostas.resposta(ctx.pasta, e, pasta)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(LIXO)
    sem(falta)
    capsys.readouterr()
    if porta.endswith("grade"):
        assert rendu.cmd_rendu(
            ctx, build_parser().parse_args(["drill", "--grade"])) == 2
        visto = capsys.readouterr().out
    else:
        abre = screens.abre(ctx, e)
        assert abre.no_exame == (porta == "exam")
        vt = desenha(ctx, abre, [""])[-1]
        assert vt.rolou == 0
        visto = ecra(vt)
    junto = " ".join(visto.split())
    titulo, chumbo, conta = DIZ[lang]
    assert titulo.format(falta) in junto, visto
    assert chumbo in junto, visto
    assert f"sudo apt install {pacote}`" in junto, visto
    assert conta in junto, visto
    assert "bug" not in junto and "✔" not in junto.split(titulo[:9])[-1]
    assert tentativas(tmp_path / "p.db") == []


# ---------------------------------------------------------------------------
#  Projects
# ---------------------------------------------------------------------------


MAKEFILE = """NAME = libftprintf.a
all: $(NAME)
$(NAME): x.o
\tar rcs $@ $^
x.o: x.c
\tcc -Wall -Wextra -Werror -c $< -o $@
clean:
\trm -f x.o
fclean: clean
\trm -f $(NAME)
re: fclean all
.PHONY: all clean fclean re
"""


@pytest.mark.parametrize("projeto, falta", [
    ("ft_printf", "make"), ("ft_printf", "cc"), ("ft_printf", "nm"),
    ("get_next_line", "cc")])
def test_um_projeto_sem_a_ferramenta_fica_por_avaliar(
        sem, tmp_path, projeto, falta):
    """One that builds. Without the tool it was a fail of the student's."""
    define("en")
    contrato = load_subjects()[projeto]
    projeto = tmp_path / "projeto"
    projeto.mkdir()
    for nome in (*contrato.required_files, "x.c", "README.md"):
        (projeto / nome).write_text(
            MAKEFILE if nome == "Makefile" else
            f"int\tf{len(nome)}(void)\n{{\n\treturn (0);\n}}\n"
            if nome.endswith(".c") else "")
    fases = {"build", "symbols"}
    antes = evaluate(projeto, contrato, only={"build"})
    assert not antes.student_failures, antes.findings
    sem(falta)
    visto = evaluate(projeto, contrato, only=fases)
    assert visto.outcome is Outcome.UNKNOWN, visto.findings
    assert visto.exit_code == 3
    por_ver = next(u for u in visto.unchecked if u.phase == "build")
    assert f"`{falta}` is missing" in por_ver.why
    assert "sudo apt install" in por_ver.fix
