"""O que o corretor diz tem de ser verdade.

Each case here gave a wrong verdict, or none at all: an answer that hung the
corrector, a right one refused for its text, a copied result accepted, a
message about something that did not happen. For each rule there is an unusual
right answer that has to pass and a wrong one that has to fail.
"""

from __future__ import annotations

import contextlib
import os
import re
import resource
import shutil
import signal
import subprocess
import tempfile
from types import SimpleNamespace

import pytest

from ft42.core import cex, makeex, project, runner, shellex
from ft42.core.cex import CCase, CExercise, CRunner
from ft42.core.curriculum import Level
from ft42.core.makeex import MakeCase, MakeExercise, MakeRunner
from ft42.core.makepack import load_make_pack
from ft42.core.project import audit_script, load_subjects
from ft42.core.sandbox import Sandbox
from ft42.core.shellex import Case, ShellExercise, ShellRunner
from ft42.core.traducao import localiza
from ft42.core.verdict import Fault, Report


def shell(certa: str, resposta: str, *compare: str, setup: str = "",
          casos: tuple[Case, ...] = ()) -> Report:
    casos = casos or (Case(setup=setup, compare=compare or ("tree", "status"),
                           timeout=8.0),)
    return ShellRunner(ShellExercise(
        id="shell/x", title="t", level=Level.AVANCADO, statement="e" * 50,
        solution=certa, cases=casos)).check(resposta)


def make(certa: str, resposta: str, *steps: str, setup: str = "",
         compare: tuple[str, ...] = ("effect", "status"),
         statement: str = "e" * 50) -> Report:
    return MakeRunner(MakeExercise(
        id="make/x", title="t", level=Level.AVANCADO, statement=statement,
        solution=certa, cases=(MakeCase(
            setup=setup, steps=steps or ("make",), compare=compare),),
    )).check(resposta)


def texto(report: Report) -> str:
    return "\n".join(f"{f.title}\n{f.why}\n{f.fix}\n{f.evidence}"
                     for f in report.findings)


# ===========================================================================
#  An answer cannot hang the corrector, nor leave rubbish behind
# ===========================================================================

class Preso(BaseException):
    """Not an `Exception`: the corrector catches those, and would go on."""


@pytest.fixture
def prazo():
    """A hang is a failure, not a suite that never ends."""
    def acabou(*_):
        raise Preso("o corretor ficou preso")

    antes = signal.signal(signal.SIGALRM, acabou)
    signal.alarm(40)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, antes)


@pytest.fixture
def teto():
    """Reading `/dev/zero` to the end is a failure, not a machine without memory."""
    antes = resource.getrlimit(resource.RLIMIT_AS)
    limite = 2 * 1024 ** 3
    if antes[0] == resource.RLIM_INFINITY or antes[0] > limite:
        with contextlib.suppress(ValueError, OSError):      # macOS refuses it
            resource.setrlimit(resource.RLIMIT_AS, (limite, antes[1]))
    yield
    with contextlib.suppress(ValueError, OSError):
        resource.setrlimit(resource.RLIMIT_AS, antes)


@pytest.fixture
def temporarios(tmp_path, monkeypatch):
    """The folder where the corrector works, to see what it leaves there."""
    pasta = tmp_path / "tmp"
    pasta.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(pasta))
    return pasta


#: Longer than the longest path the system takes, and deeper than Python goes.
FUNDA = ("python3 -c \"import os; "
         "[(os.mkdir('d'), os.chdir('d')) for _ in range(3000)]\"")
ESTRANHOS = {
    "fifo": "mkfifo p",
    "socket": "python3 -c \"import socket; "
              "socket.socket(socket.AF_UNIX).bind('p')\"",
    "ligacao sem fim": "ln -s /dev/zero p",
    "ligacao a um terminal": "ln -s /dev/tty p",
    "ficheiro com um buraco": "truncate -s 50G p || truncate -s 90M p",
    "pasta muito funda": FUNDA,
    "pasta fechada": "mkdir -p p/q; touch p/q/r; chmod 000 p/q p",
    "nome que nao e utf-8": "touch $'p\\xff'",
}


@pytest.mark.parametrize("resposta", ESTRANHOS.values(), ids=ESTRANHOS)
def test_shell_acaba_com_qualquer_ficheiro(prazo, teto, temporarios, resposta):
    report = shell("touch certo", resposta)
    assert report.student_failures
    assert "certo" in report.findings[0].why
    texto(report).encode()
    assert list(temporarios.iterdir()) == [], "ficou lixo para trás"


@pytest.mark.parametrize("resposta", ESTRANHOS.values(), ids=ESTRANHOS)
def test_make_acaba_com_qualquer_ficheiro(prazo, teto, temporarios, resposta):
    receita = resposta.replace("$", "$$")
    if "\\xff" in receita:
        receita = "bash -c \"touch $$'p\\xff'\""
    report = make("all:\n\ttouch certo\n", f"all:\n\t{receita}\n")
    assert report.student_failures
    texto(report).encode()
    assert list(temporarios.iterdir()) == [], "ficou lixo para trás"


def test_uma_entrega_enorme_nao_enche_a_memoria(prazo, teto, tmp_path):
    (tmp_path / "Makefile").write_text("NAME = libft.a\nall:\n")
    assert project.detect(tmp_path, load_subjects()).id == "libft"
    for nome in ("Makefile", "README.md", "pyproject.toml"):
        with open(tmp_path / nome, "a") as ficheiro:
            ficheiro.truncate(50 * 1024 ** 3)
        assert len(project._read(tmp_path / nome)) < 10 * 1024 ** 2
    assert project.detect(tmp_path, load_subjects()).id == "libft"


def test_um_fifo_pedido_e_um_fifo_dado(prazo):
    assert shell("mkfifo p", "mkfifo -m 664 p").resolvido
    assert not shell("mkfifo p", "touch p").resolvido


def test_apagar_nao_segue_uma_pasta_trocada_a_meio(tmp_path, monkeypatch):
    """Without bwrap, a process the answer left behind can do the swap."""
    fora, raiz = tmp_path / "fora", tmp_path / "raiz"
    fora.mkdir()
    (raiz / "d").mkdir(parents=True)
    fora.chmod(0o500)
    ve = os.scandir

    def troca(onde):
        with ve(onde) as visto:
            entradas = list(visto)
        if not (raiz / "d").is_symlink():
            (raiz / "d").rename(tmp_path / "d")
            (raiz / "d").symlink_to(fora)
        return contextlib.nullcontext(entradas)

    with monkeypatch.context() as m:
        m.setattr(shellex.shutil, "rmtree", lambda *a, **k: None)
        m.setattr(shellex.os, "scandir", troca)
        shellex.wipe(raiz)
    assert (raiz / "d").is_symlink()
    assert fora.stat().st_mode & 0o777 == 0o500


def test_a_pasta_ve_se_sempre_pela_mesma_ordem(tmp_path, monkeypatch):
    """What is past the limit is seen by size, and it has to be the same file."""
    for nome in "abc":
        (tmp_path / nome).write_text("x" * 40)
    monkeypatch.setattr(shellex, "MAX_BYTES", 100)
    ve, vistos = os.scandir, []
    for ordem in (False, True):
        def baralha(onde, ordem=ordem):
            with ve(onde) as visto:
                return contextlib.nullcontext(
                    sorted(visto, key=lambda e: e.name, reverse=ordem))
        monkeypatch.setattr(shellex.os, "scandir", baralha)
        vistos.append(shellex._snapshot(tmp_path)[0])
    assert vistos[0] == vistos[1]


def test_apagar_nao_segue_uma_ligacao(tmp_path):
    """`wipe` is given a folder an answer could have replaced by a link."""
    fora = tmp_path / "home"
    fora.mkdir(mode=0o755)
    (fora / "carta").write_text("x")
    ligacao = tmp_path / "trabalho"
    ligacao.symlink_to(fora)
    shellex.wipe(ligacao)
    assert not ligacao.is_symlink()
    assert (fora / "carta").exists()
    assert fora.stat().st_mode & 0o777 == 0o755


# ===========================================================================
#  A script is what it does, not how it is written
# ===========================================================================

GUIAO = "cat > conta.sh <<'E'\n#!/bin/bash\necho \"$#\"\nE\nbash conta.sh a b"
TUDO = ("stdout", "status", "tree")


@pytest.mark.parametrize("resposta", [
    "echo 'echo $#' > conta.sh; bash conta.sh a b",
    "printf '#!/bin/sh\\nn=0\\nfor a; do n=$((n+1)); done\\necho $n\\n' "
    "> conta.sh\nchmod +x conta.sh\n./conta.sh a b",
])
def test_um_guiao_certo_com_outro_texto_passa(resposta):
    assert shell(GUIAO, resposta, *TUDO).resolvido


@pytest.mark.parametrize("resposta,diz", [
    ("echo 2", "falta: conta.sh"),
    ("echo 'echo $0' > conta.sh; bash conta.sh a b", "saída diferente"),
    ("echo 'echo $#' > outro.sh; bash outro.sh a b", "falta: conta.sh"),
    ("touch conta.sh; echo 2", "conta.sh não tem nenhum comando"),
    ("echo '#!/bin/bash' > conta.sh; echo 2", "nenhum comando"),
    ("mkdir conta.sh; echo 2", "conta.sh"),
])
def test_um_guiao_errado_chumba(resposta, diz):
    report = shell(GUIAO, resposta, *TUDO)
    assert report.student_failures
    assert diz in texto(report)


def test_um_guiao_que_ja_la_estava_compara_se_pelo_texto():
    """There the exercise is about the text: `sed -i` on a script."""
    setup = "printf 'echo yes\\n' > a.sh"
    assert shell("sed -i s/yes/no/ a.sh", "perl -pi -e 's/yes/no/' a.sh",
                 setup=setup).resolvido
    assert not shell("sed -i s/yes/no/ a.sh", "sed -i s/yes/nao/ a.sh",
                     setup=setup).resolvido


@pytest.mark.parametrize("certa,outra,igual", [
    ("mv a.sh b.sh", "rm a.sh; echo ls > b.sh", "cat a.sh > b.sh; rm a.sh"),
    ("cp a.sh b.sh", "echo ls > b.sh", "cat a.sh > b.sh"),
])
def test_um_guiao_movido_ou_copiado_compara_se_pelo_texto(certa, outra, igual):
    setup = "printf '#!/bin/bash\\necho ola\\n' > a.sh"
    assert not shell(certa, outra, "tree", setup=setup).resolvido
    assert shell(certa, igual, "tree", setup=setup).resolvido


def test_do_guiao_so_diz_que_o_viu():
    """The text was not read, and a pass must not sound as if it had been."""
    report = shell(GUIAO, "echo 'echo $#' > conta.sh; bash conta.sh a b",
                   *TUDO)
    assert report.resolvido
    [ficou] = report.unchecked
    assert ficou.why == "só vi que o ficheiro existe"
    assert "conta.sh" in ficou.what
    #: The same text as the reference's was compared, whole.
    assert shell(GUIAO, GUIAO, *TUDO).unchecked == []


# ===========================================================================
#  The final state: permissions, and files where the order says nothing
# ===========================================================================

@pytest.mark.parametrize("certa,resposta,passa", [
    ("chmod +x f", "chmod u+x f", True),
    ("chmod +x f", "chmod 755 f", True),
    ("chmod +x f", "chmod 644 f", False),
    ("chmod u+x f", "chmod +x f", True),
    ("chmod 660 f", "chmod ug=rw,o= f", True),
    ("chmod 660 f", "chmod 666 f", False),
    ("chmod 660 f", "chmod 600 f", False),
    ("mkdir d; chmod 2770 d", "install -d -m 2770 d", True),
    ("mkdir d; chmod 2770 d", "mkdir d; chmod 0770 d; chmod g+s d", True),
    ("mkdir d; chmod 2770 d", "mkdir d; chmod 700 d", False),
    ("mkdir d; chmod 2770 d", "mkdir d; chmod 770 d", False),
    ("mkdir d; chmod 1777 d", "mkdir d; chmod 777 d", False),
    ("mkdir d", "install -d d", True),
])
def test_as_permissoes_que_importam(certa, resposta, passa):
    report = shell(certa, resposta, "status", "modes",
                   setup="echo x > f; chmod 644 f")
    assert report.resolvido is passa, texto(report)


@pytest.fixture(params=[0o002, 0o022, 0o077], ids=["002", "022", "077"])
def umask(request):
    antes = os.umask(request.param)
    yield
    os.umask(antes)


@pytest.mark.parametrize("certa,resposta,passa", [
    ("mkdir d; chmod 755 d", "mkdir -m 700 d", True),
    ("mkdir d", "mkdir -m 755 d", True),
    ("mkdir d; chmod 750 d", "install -d -m 750 d", True),
    ("mkdir d; chmod 750 d", "mkdir d", False),
    ("mkdir d; chmod 700 d", "mkdir d", False),
    ("touch f; chmod 755 f", "touch f; chmod 744 f", True),
    ("mkdir p; chmod 2775 p; mkdir p/q", "mkdir -p p/q; chmod 2775 p", True),
    ("mkdir p; chmod 2775 p; mkdir p/q", "mkdir -p p/q", False),
])
def test_as_permissoes_nao_dependem_do_umask(umask, certa, resposta, passa):
    report = shell(certa, resposta, "modes")
    assert report.resolvido is passa, texto(report)


def test_as_permissoes_dizem_se_das_duas_maneiras():
    report = shell("mkdir d; chmod 2770 d", "mkdir -m 700 d", "modes")
    assert "esperado drwxrws--- (2770), obtido drwx------ (700)" \
        in report.findings[0].why


UNIT = ("printf '[Unit]\\nDescription=notas\\n\\n[Service]\\nUser=ana\\n"
        "ExecStart=/bin/a\\nExecStart=/bin/b\\n' > n.service")


@pytest.mark.parametrize("resposta,passa", [
    ("printf '[Service]\\nExecStart=/bin/a\\nExecStart=/bin/b\\nUser=ana\\n"
     "[Unit]\\nDescription=notas\\n' > n.service", True),
    ("printf '[Service]\\nExecStart=/bin/b\\nExecStart=/bin/a\\nUser=ana\\n"
     "[Unit]\\nDescription=notas\\n' > n.service", False),
    ("printf '[Unit]\\nDescription=notas\\nUser=ana\\n[Service]\\n"
     "ExecStart=/bin/a\\nExecStart=/bin/b\\n' > n.service", False),
    ("printf '[Unit]\\nDescription=notas\\n' > n.service", False),
])
def test_a_ordem_das_seccoes_nao_conta_onde_se_pede(resposta, passa):
    assert shell(UNIT, resposta, "tree", "settings").resolvido is passa
    #: Without asking, the text is the text.
    assert not shell(UNIT, resposta, "tree").resolvido


def test_a_ordem_das_seccoes_so_se_pede_com_a_pasta():
    with pytest.raises(ValueError):
        Case(compare=("stdout", "settings"))


@pytest.mark.parametrize("certa,linhas", [
    ("sort l > o", "[c]\\n[a]\\n[b]\\n"),
    ("sort -u l > o", "[a]\\n[b]\\n[a]\\n"),
])
def test_linhas_entre_parenteses_retos_sao_linhas(certa, linhas):
    setup = f"printf '{linhas}' > l"
    assert shell(certa, certa.replace("> o", "| cat > o"), "tree",
                 setup=setup).resolvido
    assert not shell(certa, "cat l > o", "tree", setup=setup).resolvido


def test_a_ordem_das_linhas_conta_onde_e_o_que_se_pede():
    setup = "printf 'b\\na\\n' > x"
    assert not shell("sort x > y", "cat x > y", setup=setup).resolvido


# ===========================================================================
#  The counterproof: the result has to come from the files
# ===========================================================================

NOMES = "printf 'ana\\nrui\\nana\\n' > nomes.txt"


@pytest.mark.parametrize("certa,copiada", [
    ("sort nomes.txt | uniq", "echo ana; echo rui"),
    ("sort -u nomes.txt > lista.txt", "printf 'ana\\nrui\\n' > lista.txt"),
    ("wc -l < nomes.txt", "ls > /dev/null; echo 3"),
])
def test_um_resultado_escrito_a_mao_nao_passa(certa, copiada):
    report = shell(certa, copiada, *TUDO, setup=NOMES)
    assert report.student_failures
    dito = texto(report).lower()
    assert "com outros dados" in dito
    for acusa in ("copi", "batot", "à mão", "engan"):
        assert acusa not in dito


@pytest.mark.parametrize("certa,resposta", [
    ("sort nomes.txt | uniq", "sort -u nomes.txt 2>/dev/null; exit 0"),
    ("sort nomes.txt | uniq", "o=$(sort -u nomes.txt 2>&1); echo \"$o\""),
    ("sort nomes.txt | uniq", "touch nomes.txt; awk '!v[$0]++' nomes.txt"),
    ("wc -l < nomes.txt", "grep -c '' nomes.txt"),
    #: Nothing in the output or in the folder: there is nothing to say.
    ("grep -q ana nomes.txt", "true"),
    #: Right with and without the files: the exercise does not need them.
    ("echo ola", "printf 'ola\\n'"),
    #: Makes sure of the folder first, so it works without it too.
    ("cd p && echo $((1 + 1)) && ls", "mkdir -p p; cd p; echo 2; ls"),
])
def test_uma_resposta_certa_passa_na_contraprova(certa, resposta):
    report = shell(certa, resposta, *TUDO, setup=NOMES + "; mkdir p")
    assert report.resolvido, texto(report)


def test_sem_ficheiros_do_exercicio_nao_ha_contraprova():
    assert shell("seq 3", "printf '1\\n2\\n3\\n'", *TUDO).resolvido


# ===========================================================================
#  make
# ===========================================================================

FONTE = "printf 'int main(void){return (0);}\\n' > main.c"
PROGRAMA = "programa: main.c\n\tcc main.c -o programa\n"
LIB = ("lib.a: main.o\n\tar rcs lib.a main.o\n"
       "main.o: main.c\n\tcc -c main.c\n")


@pytest.mark.parametrize("certa,resposta,passa", [
    (PROGRAMA, "programa: main.c\n\ttouch programa\n", False),
    (PROGRAMA, "programa: main.c\n\t@echo oi > $@\n", False),
    (PROGRAMA, "programa: main.c\n\t@$(CC) -g -O2 $< -o $@\n", True),
    (LIB, LIB.replace("ar rcs lib.a main.o", "touch lib.a"), False),
    (LIB, LIB.replace("cc -c main.c", "touch main.o"), False),
    (LIB, LIB.replace("ar rcs", "ar rcsT"), True),
])
def test_um_programa_tem_de_ser_um_programa(certa, resposta, passa):
    report = make(certa, resposta, setup=FONTE)
    assert report.resolvido is passa, texto(report)


OBJ = ("programa: obj/main.o\n\tcc obj/main.o -o programa\n"
       "obj/main.o: main.c\n\t@mkdir -p obj\n\tcc -c main.c -o obj/main.o\n"
       "clean:\n\trm -rf obj\n"
       "fclean: clean\n\trm -f programa\n"
       "re: fclean programa\n")


@pytest.mark.parametrize("receita,passa", [
    ("rm -f obj/main.o", True),
    ("rm -f obj/*.o", True),
    ("@true", False),
    ("rm -f obj/outro.o", False),
    ("rm -rf obj main.c", False),
])
def test_limpar_os_objetos_pode_deixar_a_pasta_vazia(receita, passa):
    """`rm -f $(OBJS)` deletes the objects as well as `rm -rf obj`."""
    report = make(OBJ, OBJ.replace("rm -rf obj", receita), "make",
                  "make clean", "make", "make clean", "make re", "make fclean",
                  setup=FONTE)
    assert report.resolvido is passa, texto(report)


def test_o_fclean_pode_apagar_a_pasta_que_o_clean_deixou():
    resposta = OBJ.replace("rm -rf obj", "rm -f obj/main.o").replace(
        "rm -f programa", "rm -rf programa obj")
    report = make(OBJ, resposta, "make", "make clean", "make fclean",
                  setup=FONTE)
    assert report.resolvido, texto(report)


SUB = "mkdir lib && printf 'all:\\n\\t@echo na lib\\n' > lib/Makefile"
CALADO = "all:\n\t@$(MAKE) --no-print-directory -C lib\n"


@pytest.mark.parametrize("resposta,enunciado,passa", [
    ("all:\n\t@$(MAKE) -C lib\n", "Chama o make da pasta.", True),
    ("all:\n\t@$(MAKE) -C lib\n", "Usa `--no-print-directory`.", False),
    ("all:\n\t@echo outra\n", "Chama o make da pasta.", False),
])
def test_o_que_o_make_diz_das_pastas_nao_conta(resposta, enunciado, passa):
    report = make(CALADO, resposta, setup=SUB, statement=enunciado,
                  compare=("effect", "status", "stdout"))
    assert report.resolvido is passa, texto(report)


@pytest.mark.parametrize("receita,passa", [
    ("@echo falta; exit 1", True),
    ("@echo falta >&2; exit 1", True),
    ("@echo outra; exit 1", False),
    ("@exit 1", False),
    ("@echo falta; exit 3", False),
])
def test_a_mensagem_do_erro_pode_ir_para_o_stdout(receita, passa):
    report = make("all:\n\t@echo falta >&2; exit 1\n", f"all:\n\t{receita}\n")
    assert report.resolvido is passa, texto(report)


RECUSA = "clean:\n\t$(if $(DIR),,$(error DIR vazio: recuso))\n\t@true\n"


@pytest.mark.parametrize("resposta,enunciado,passa", [
    (RECUSA.replace("DIR vazio: recuso", "falta a pasta"), "Recusa.", True),
    (RECUSA.replace("DIR vazio: recuso", "falta a pasta"),
     "Recusa com `DIR vazio: recuso`.", False),
    #: Statements are wrapped: the wording asked for may be cut in two lines.
    (RECUSA.replace("DIR vazio: recuso", "falta a pasta"),
     "Recusa com `DIR vazio:\nrecuso`.", False),
    (RECUSA, "Recusa com `DIR vazio:\nrecuso`.", True),
    (RECUSA.replace("DIR vazio: recuso", "missing DIR"), "Recusa.", True),
    ("clean\n\t@true\n", "Recusa.", False),
    ("clean: falta\n\t@true\n", "Recusa.", False),
    ("clean:\n\t@exit 2\n", "Recusa.", False),
])
def test_quem_recusa_escolhe_as_palavras(resposta, enunciado, passa):
    report = make(RECUSA, resposta, "make clean", statement=enunciado)
    assert report.resolvido is passa, texto(report)


#: Every exercise of the pack that refuses with `$(error …)`, and whether its
#: statement leaves the words to whoever answers.
TEXTO_LIVRE = {"make/076": False, "make/184": False, "make/202": True,
               "make/211": True, "make/212": True}


def test_a_lista_dos_que_recusam_esta_completa():
    #: 094 has an `$(error …)` too, but its steps never reach it.
    assert {e.id for e in load_make_pack()
            if re.search(r"\$[({]error", e.solution)} == {*TEXTO_LIVRE, "make/094"}


@pytest.mark.parametrize("lingua", ["pt", "en"])
@pytest.mark.parametrize("ident, livre", TEXTO_LIVRE.items())
def test_o_texto_do_error_so_e_livre_se_nao_for_pedido(ident, livre, lingua):
    [exercicio] = [e for e in load_make_pack() if e.id == ident]
    exercicio = localiza(exercicio, lingua)
    certa = exercicio.solution
    outra = re.sub(r"(\$\(error )(?:[^()]|\$\(\w+\))+", r"\1sem isto paro",
                   certa)
    assert outra != certa
    assert MakeRunner(exercicio).check(certa).resolvido
    report = MakeRunner(exercicio).check(outra)
    assert report.resolvido is livre, texto(report)
    if not livre:
        assert "por outra razão" in report.findings[0].title


def test_um_makefile_que_nao_para_de_escrever_diz_isso_mesmo():
    report = make("all:\n\techo ola\n", "all:\n\tyes\n")
    [achado] = report.findings
    assert "não para de escrever" in achado.title
    assert "125" not in texto(report)
    assert len(achado.evidence) < 3000


def test_uma_referencia_de_make_que_nao_para_e_do_exercicio():
    report = make("all:\n\tyes\n", "all:\n\techo ola\n")
    assert report.findings[0].fault is Fault.EXERCISE


def test_quando_o_make_falha_a_prova_diz_porque():
    report = make(PROGRAMA, "programa: falta.c\n\tcc falta.c -o programa\n",
                  setup=FONTE)
    assert "No rule to make target" in report.findings[0].evidence


def test_uma_saida_grande_de_make_corta_se_a_volta_da_diferenca():
    report = make("all:\n\t@seq 5000\n",
                  "all:\n\t@seq 5000 | sed s/^4000$$/x/\n",
                  compare=("stdout",))
    prova = report.findings[0].evidence
    assert "4000" in prova and len(prova) < 1000


# ===========================================================================
#  C: leaks, only where the exercise asks for it
# ===========================================================================

LIMPO = ("#include <stdlib.h>\n#include <stdio.h>\nint main(void)\n{\n"
         "\tchar *p = malloc(10);\n\tif (!p)\n\t\treturn (1);\n"
         "\tp[0] = 'a';\n\tputchar(p[0]);\n\tfree(p);\n\treturn (0);\n}\n")
SUJO = LIMPO.replace("\tfree(p);\n", "\tp = NULL;\n\t(void)p;\n")


def _c(resposta: str, certa: str = LIMPO, **mais) -> Report:
    return CRunner(CExercise(
        id="exame/x", title="t", level=Level.AVANCADO, statement="e" * 50,
        solution=certa, filename="x.c", cases=(CCase(),), **mais,
    )).check(resposta)


def test_as_fugas_nao_contam_por_omissao():
    assert _c(SUJO).findings == []


@pytest.mark.skipif(not cex.leaks_work(), reason="aqui não se veem fugas")
def test_as_fugas_contam_onde_o_exercicio_as_pede():
    report = _c(SUJO, leaks_fail=True)
    assert not report.resolvido
    assert "10 bytes" in report.findings[0].title
    assert "nunca e libertada" in report.findings[0].why
    assert _c(LIMPO, leaks_fail=True).findings == []


@pytest.mark.skipif(not cex.leaks_work(), reason="aqui não se veem fugas")
def test_uma_fuga_que_a_referencia_tambem_tem_nao_e_do_aluno():
    """The `main` does not free, and each answer asks for its own bytes."""
    maior = SUJO.replace("malloc(10)", "malloc(12)")
    assert _c(maior, certa=SUJO, leaks_fail=True).findings == []


# ===========================================================================
#  Projects
# ===========================================================================

def test_a_norma_aparece_sem_codigos_de_cor(tmp_path, monkeypatch):
    (tmp_path / "a.c").write_text("int a;\n")
    saida = ("\x1b[91ma.c: Error!\x1b[0m\n"
             "Error: INVALID_HEADER       (line:   1, col:   1):\t"
             "\x1b[97mMissing or invalid 42 header\x1b[0m\n")
    monkeypatch.setattr(runner, "tool_available", lambda _: True)
    monkeypatch.setattr(runner, "run", lambda *_, **__: runner.Result(
        status=1, stdout=saida, stderr=""))
    report = Report(target="x")
    ctx = SimpleNamespace(work=tmp_path, report=report,
                          subject=SimpleNamespace(norm=True,
                                                  required_files=()))
    monkeypatch.setattr(project, "delivered_sources",
                        lambda *_: [tmp_path / "a.c"])
    assert project.check_norm(ctx) is False
    [achado] = report.findings
    assert "\x1b" not in achado.evidence + achado.title
    assert "Missing or invalid 42 header" in achado.evidence
    assert achado.line == 1


CLASSICO = ('Defaults passwd_tries=3\nDefaults secure_path="/usr/bin"\n'
            'Defaults badpass_message="nao"\nDefaults requiretty\n'
            'Defaults logfile="/var/log/sudo/sudo.log"\n'
            'Defaults log_input,log_output\n')
RS = 'Defaults passwd_tries=3\nDefaults secure_path="/usr/bin"\n'


def _audita(tmp_path, versao: str, regras: str) -> str:
    """The `SUDO` part of the audit, with an invented sudo and rules."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "sudo").write_text(f"#!/bin/sh\necho '{versao}'\n")
    (bin_ / "sudo").chmod(0o755)
    (tmp_path / "sudoers").write_text(regras)
    texto = audit_script(load_subjects()["born2beroot"]).read_text()
    parte = texto[texto.index("titulo \"SUDO\""):
                  texto.index("titulo \"MONITORING\"")]
    guiao = tmp_path / "parte.sh"
    guiao.write_text(
        texto[:texto.index('if [ "$(id -u)"')]
        + parte.replace("/etc/sudoers.d/*", "/nada/*")
               .replace("/etc/sudoers", str(tmp_path / "sudoers"))
               .replace("/var/log/sudo ", f"{tmp_path}/log ")
        + 'echo "MAL $mal DUVIDA $duvida"\n')
    return runner.run(["bash", str(guiao)], timeout=20, env={
        "PATH": f"{bin_}:/usr/bin:/bin"}).stdout


def test_a_auditoria_nao_exige_ao_sudo_rs_o_que_ele_recusa(tmp_path):
    saida = _audita(tmp_path, "sudo-rs 0.2.13", RS)
    assert "MAL 0 DUVIDA 6" in saida, saida
    assert "não avaliado" in saida and "sudo-rs" in saida


@pytest.mark.parametrize("regras,mal", [
    (CLASSICO, 1),                          # only the folder is missing
    (RS, 6),
    (CLASSICO.replace("Defaults requiretty", "#Defaults requiretty"), 2),
])
def test_a_auditoria_continua_a_exigir_tudo_ao_sudo_classico(
        tmp_path, regras, mal):
    saida = _audita(tmp_path, "Sudo version 1.9.16p2", regras)
    assert f"MAL {mal} DUVIDA 0" in saida, saida


# ===========================================================================
#  Looking at the student's repository does not write in it
# ===========================================================================

@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_copiar_o_projeto_nao_mexe_no_git_dele(tmp_path):
    projeto = tmp_path / "projeto"
    projeto.mkdir()
    (projeto / "a.c").write_text("int a;\n")
    (projeto / ".gitignore").write_text("*.log\n")
    (projeto / "x.log").write_text("x\n")
    for comando in (["init", "-q"], ["add", "."]):
        subprocess.run(["git", "-C", str(projeto), *comando], check=True)
    #: Tracked, same content, another date: `git status` wants to note it down.
    os.utime(projeto / "a.c", (1_000_000_000, 1_000_000_000))
    guardados = (projeto / ".git", projeto / ".git" / "index")
    for caminho in guardados:
        os.utime(caminho, (1_100_000_000, 1_100_000_000))
    with Sandbox(projeto) as copia:
        assert (copia / "a.c").exists() and not (copia / "x.log").exists()
    assert [p.stat().st_mtime for p in guardados] == [1_100_000_000] * 2


# ===========================================================================
#  A step that is not `make` does not blame `make`
# ===========================================================================

LIMPA = "all:\n\t@mkdir -p obj\nclean:\n\t@rm -rf obj\n"
NAO_LIMPA = "all:\n\t@mkdir -p obj\nclean:\n\t@true\n"
SEM_DESTINO = "all:\n\t@true\n"


@pytest.mark.parametrize("certa, resposta, passos, diz", [
    (LIMPA, NAO_LIMPA, ("make", "make clean", "test ! -e obj"),
     "`obj` ainda existe"),
    ("all:\n\t@cp /bin/true p\n", "all:\n\t@touch p\n",
     ("make", "test -x p && ./p"), "`p` não correu"),
    ("all:\n\t@mkdir -p d\n", SEM_DESTINO, ("make", "ls d"),
     "não se conseguiu ler `d`"),
    ("all:\n\t@mkdir -p d\n", SEM_DESTINO, ("make", "touch d/x"),
     "não se conseguiu escrever `d/x`"),
    ("all:\n\t@touch v\n", SEM_DESTINO, ("make", "cat v"),
     "Este passo não corre o make"),
])
def test_um_passo_que_nao_e_make_diz_o_que_falhou(certa, resposta, passos,
                                                  diz):
    #: Only the exit code, so that it is this message that comes out.
    assert make(certa, certa, *passos, compare=("status",)).resolvido
    report = make(certa, resposta, *passos, compare=("status",))
    dito = texto(report)
    assert not report.resolvido
    assert "O make falhou" not in dito and "mensagem do make" not in dito
    assert diz in dito and f"`{passos[-1]}`" in dito


@pytest.mark.parametrize("passo", [
    "make x", "CC=clang make x", "touch a && make x", "make -q x && echo y"])
def test_um_passo_com_make_continua_a_ser_do_make(passo):
    report = make("x:\n\t@true\n.PHONY: x\n" if "-q" not in passo
                  else "x: ;\n", "x:\n\t@false\n", passo,
                  compare=("status",))
    assert "O make falhou" in texto(report)


@pytest.mark.parametrize("passo", [
    "! make clean DIR=", "! DIR= make clean"])
def test_um_make_que_devia_recusar_e_nao_recusou_diz_isso(passo):
    recusa = "clean:\n\t$(if $(DIR),,$(error vazio))\n\t@true\n"
    assert make(recusa, recusa.replace("vazio", "nao"), passo).resolvido
    report = make(recusa, "clean:\n\t@true\n", passo)
    [achado] = report.findings
    assert "o make devia ter recusado" in achado.title, texto(report)
    assert f"`{passo[2:]}` tinha de parar com um erro" in achado.why
    dito = texto(report)
    assert "não corre o make" not in dito and "O make falhou" not in dito


# ===========================================================================
#  Thousands of compilation errors
# ===========================================================================

def test_milhares_de_erros_nao_se_escrevem_todos(monkeypatch):
    #: Other tests replace `runner.run`, and what `cc` is would stay as they left it.
    cex._few_errors.cache_clear()
    registos = []
    compila = runner.compile_c

    def espia(*args, **kwargs):
        registos.append(compila(*args, **kwargs))
        return registos[-1]

    monkeypatch.setattr(runner, "compile_c", espia)
    exercicio = CExercise(
        id="c/x", title="t", level=Level.AVANCADO, statement="e" * 50,
        solution="int main(void)\n{\n\treturn (0);\n}\n", filename="x.c",
        cases=(CCase(),))
    assert CRunner(exercicio).check(exercicio.solution).resolvido

    def corrige(erros: int) -> tuple[Report, str]:
        report = CRunner(exercicio).check("int main(void)\n{\n" + "".join(
            f"\tx{n} = 1;\n" for n in range(erros)) + "}\n")
        return report, registos[-1].log

    report, registo = corrige(3000)
    assert not report.resolvido
    assert "não compila" in texto(report)
    assert "x.c:3:" in report.findings[0].evidence.split("error:")[0]
    assert "x0" in report.findings[0].evidence
    assert registo.count("error:") <= 60

    #: What is shown is what the compiler writes when nothing stops it.
    pouco = corrige(40)[0].findings[0].evidence
    sem_pasta = [re.sub(r"\S*/ft42-[^/]+/", "", prova)[:1000]
                 for prova in (pouco, report.findings[0].evidence)]
    assert sem_pasta[0] == sem_pasta[1]
