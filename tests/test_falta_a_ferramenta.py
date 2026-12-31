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
from ft42.core import (cpack, ferramentas, jail, makeex, makepack, pyex,
                       shellex, shellpack, verifica)
from ft42.core.cex import CRunner
from ft42.core.corretor import corrige
from ft42.core.idioma import define
from ft42.core.project import evaluate, load_subjects
from ft42.core.verdict import Outcome
from ft42.ui import exercicio
from comandos_dos_packs import de_makefile, de_shell, do_exercicio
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
    (shell, "shell/026", "true", "cat"),
    (shell, "shell/126", "true", "tar"),
    #: These three hide the error, and say themselves what they need.
    (shell, "shell/199", "false", "grep"),
    (shell, "shell/205", "false", "grep"),
    (shell, "shell/211", "false", "tar"),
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


#: Each place where a reference can call a program.
CHAMA = {
    "a recipe": lambda: _make("all:\n\t@awk 1\n"),
    "a recipe, said on the output": lambda: _make(
        "all:\n\t@awk 1 x\n", steps=("make 2>&1",)),
    "the files of a Makefile": lambda: _make(setup="awk 1"),
    "and the files went on": lambda: _make(setup="awk 1; true"),
    "a command": lambda: _shell("awk 1"),
    "a command, said on the output": lambda: _shell("awk 1 2>&1"),
    "the files of a command": lambda: _shell(setup="awk 1"),
    "and those files went on": lambda: _shell(setup="awk 1; true"),
    "what looks at the answer": lambda: _shell(verifica=("awk 1",)),
}


@pytest.mark.parametrize("onde", CHAMA)
@pytest.mark.parametrize("lingua", ["", "pt"])
def test_uma_referencia_sem_um_programa_nao_aprova(
        sem, monkeypatch, onde, lingua):
    """The files are made with the person's own language, in which the shell
    also says what is missing."""
    if lingua:
        monkeypatch.setenv("LC_ALL", "pt_PT.UTF-8")
        monkeypatch.setenv("LANGUAGE", lingua)
    corretor = CHAMA[onde]()
    sem("awk")
    visto = corretor.check("all:\n\t@awk 1\n" if isinstance(
        corretor, makeex.MakeRunner) else "true")
    assert correcao.por_avaliar(visto), visto.findings
    assert "`awk`" in visto.findings[0].title


@pytest.mark.skipif(not jail.available().is_real, reason="needs bwrap working")
def test_dentro_da_caixa_tambem(monkeypatch):
    """The box has every program there is: this one is only in the table."""
    monkeypatch.setitem(ferramentas._tabela(), "ft42-x", ("ft42-x", ""))
    visto = _make("all:\n\t@ft42-x\n").check("all:\n\t@ft42-x 1\n")
    assert correcao.por_avaliar(visto)
    assert "`ft42-x`" in visto.findings[0].title


#: Says that something is missing, and has nothing missing.
DE_PROPOSITO = {
    "the exit code 127": lambda: _shell("naoexiste 2>&1; echo $?"),
    "type": lambda: _shell("type naoexiste; echo $?"),
    "its own message": lambda: _shell("echo 'config: not found'"),
    "a file that says it": lambda: _shell(
        "cat log", setup="echo 'bash: gti: command not found' > log"),
    "make -f": lambda: _make("all:\n\t-$(MAKE) -f nada.mk\n"),
    "a recipe that fails": lambda: _make("all:\n\t-@naoexiste\n"),
}


@pytest.mark.parametrize("porque", DE_PROPOSITO)
def test_um_nome_que_falta_de_proposito_avalia_se(porque):
    corretor = DE_PROPOSITO[porque]()
    visto = corretor.check(corretor.exercise.solution)
    assert visto.resolvido, visto.findings


@pytest.mark.parametrize("nome", ["nvm", "valgrind"])
@pytest.mark.parametrize("tester, eid", [
    (shell, "shell/002"), (make, "make/003")])
def test_o_ficheiro_de_arranque_da_pessoa_nao_conta(
        sem, tmp_path, monkeypatch, tester, eid, nome):
    """A broken `BASH_ENV` is theirs, and says nothing of the exercise."""
    (tmp_path / "rc").write_text(f'echo "{nome}: command not found" >&2\n')
    monkeypatch.setenv("BASH_ENV", str(tmp_path / "rc"))
    corretor = tester(eid)
    sem()
    visto = corretor.check(corretor.exercise.solution)
    assert visto.resolvido, visto.findings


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


@pytest.mark.parametrize("corretor", [
    _make("all:\n\t@cat x 2>/dev/null || true\n"),
    _shell("cat x 2>/dev/null || true")], ids=["make", "shell"])
def test_sem_os_coreutils_nem_que_a_referencia_cale_os_erros(sem, corretor):
    sem("cat")
    visto = corretor.check("all:\n\t@true\n")
    assert correcao.por_avaliar(visto)
    assert "sudo apt install coreutils`" in visto.findings[0].fix


def test_a_preparacao_nao_ve_os_ficheiros_de_arranque(monkeypatch):
    monkeypatch.setenv("ENV", "/nada")
    assert _shell("cat e", setup='printf "$ENV" > e').check("true").resolvido


def test_um_comando_que_nao_existe_na_resposta_continua_a_chumbar():
    for corretor, resposta in ((shell("shell/037"), "sedd s/a/b/ receita.txt"),
                               (make("make/003"), "programa:\n\tccc main.c\n")):
        assert corretor.check(resposta).exit_code == 1


@pytest.mark.parametrize("erro, falta", [
    ("x.sh: line 1: awk: command not found", True),
    ("/bin/sh: 1: awk: not found", True),
    ("make: awk: No such file or directory\nmake: *** [all] Error 127", True),
    ("make[1]: awk: Command not found", True),
    ("env: 'awk': No such file or directory", True),
    ("xargs: awk: No such file or directory", True),
    ("cat: awk: No such file or directory", False),
    ("Makefile:1: awk: No such file or directory", False),
    ("find: 'awk': No such file or directory", False),
    ("x.sh: line 1: sed: command not found", False),
    ("x.sh: line 1: naoexiste: command not found", False),
])
def test_o_que_diz_que_falta_um_programa(sem, erro, falta):
    sem("awk")
    achado = verifica.faltou(erro)
    assert ("`awk`" in achado.title) if falta else achado is None


# ---------------------------------------------------------------------------
#  Every program the exercises use has to be known
# ---------------------------------------------------------------------------

#: Come with the shell, or with the coreutils: `cat` answers for all of these.
DO_BASH = set("""
    [ alias break builtin cd command continue declare echo eval exec exit export
    false getopts hash kill let local mapfile popd printf pushd pwd read readarray
    readonly return set shift shopt source test trap true type ulimit umask unset
    wait case for function select in done fi esac bash sh""".split())
DOS_COREUTILS = set("""
    b2sum base32 base64 basename cat chgrp chmod chown cksum comm cp csplit cut
    date dd df dir dirname du env expand expr factor fmt fold head id install join
    link ln ls md5sum mkdir mkfifo mktemp mv nl nohup nproc numfmt od paste
    printenv ptx readlink realpath rm rmdir seq sha1sum sha256sum shuf sleep sort
    split stat stty sum sync tac tail tee timeout touch tr truncate tsort tty
    uname unexpand uniq unlink wc who whoami yes""".split())
#: `cena.py` answers for it, and it is no program.
DO_FT42 = {"ft42-watch"}


def test_todos_os_programas_dos_exercicios_estao_na_tabela():
    """`faltou` only believes in these. One that is not known would go back to
    approving any answer where it is missing."""
    conhecidos = {*ferramentas._tabela(), *DO_BASH, *DOS_COREUTILS, *DO_FT42}
    fora = {}
    for e in (*shellpack.load_shell_pack(), *makepack.load_make_pack()):
        for nome in do_exercicio(e) - conhecidos - {*e.precisa}:
            fora.setdefault(nome, []).append(e.id)
    assert not fora, "put it in packs/ferramentas.tsv"


@pytest.mark.parametrize("le, texto, programas", [
    (de_shell, "a=1 jq . x | sort > y && LC_ALL=C rev < z", "jq sort rev"),
    (de_shell, 'echo "$(tac x)" \'sed\' # awk', "echo tac"),
    (de_shell, "find . -exec file {} + ; ls | xargs -n 1 jq", "find file ls xargs jq"),
    (de_shell, "f() { jq .; }\nf\nif cmp a b; then ls; fi", "jq cmp ls fi"),
    (de_shell, "a=(ana bo)\ncase $1 in\n    start) jq . ;;\nesac",
     "case jq esac"),
    (de_shell, "cat > x.sh <<'FIM'\n#!/bin/bash\njq .\nFIM\nls", "cat jq ls"),
    (de_shell, "cat > a.c <<'FIM'\nint main(void);\nFIM\nls", "cat ls"),
    (de_shell, "cat > Makefile <<'FIM'\nall:\n\tjq .\nFIM", "cat jq"),
    (de_makefile, "B := $(sort $(shell file $(addprefix a/,b)))\n", "file"),
    (de_makefile, "X = jq\nall: $(shell uname)\n\t@$(X) $(wildcard *.c)"
     "\n\t$(CC) $(A:.c=.o); ls", "jq uname cc ls"),
])
def test_a_leitura_dos_programas(le, texto, programas):
    assert le(texto) == set(programas.split())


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
        respostas.prepara(ctx, ctx.pasta, e)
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
        abre = exercicio.abre(ctx, e)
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


def _compila(tmp_path, projeto: str):
    define("en")
    contrato = load_subjects()[projeto]
    pasta = tmp_path / "pasta"
    pasta.mkdir()
    for nome in (*contrato.required_files, "x.c", "README.md"):
        (pasta / nome).write_text(
            MAKEFILE if nome == "Makefile" else
            f"int\tf{len(nome)}(void)\n{{\n\treturn (0);\n}}\n"
            if nome.endswith(".c") else "")
    return contrato, pasta


def test_um_projeto_sem_makefile_nao_precisa_do_make(sem, tmp_path):
    contrato, pasta = _compila(tmp_path, "get_next_line")
    sem("make")
    visto = evaluate(pasta, contrato, only={"build"})
    assert not visto.student_failures, visto.findings
    assert not [u for u in visto.unchecked if "`make`" in u.why]


@pytest.mark.parametrize("projeto, falta", [
    ("ft_printf", "make"), ("ft_printf", "cc"), ("ft_printf", "nm"),
    ("get_next_line", "cc")])
def test_um_projeto_sem_a_ferramenta_fica_por_avaliar(
        sem, tmp_path, projeto, falta):
    """One that builds. Without the tool it was a fail of the student's."""
    contrato, projeto = _compila(tmp_path, projeto)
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
