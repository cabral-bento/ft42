"""«Not evaluated» is for what is missing here, or for a broken exercise. What
an answer does is never a way out of a fail: it would leave no attempt, no hint
and no solution, and in an exam the level would not move.
"""

from __future__ import annotations

import os
import shutil

import pytest

from ft42 import app, correcao, rendu
from ft42.cli import build_parser
from ft42.core import cena, cex, jail, runner, verifica
from ft42.core.cex import CExercise, CCase, CRunner
from ft42.core.idioma import define
from ft42.core.shellex import Case, ShellExercise, ShellRunner
from ft42.core.verdict import Finding, Outcome, Severity
from ft42.ui.screen import Palette

com_caixa = pytest.mark.skipif(not jail.available().is_real,
                               reason="needs bwrap working")
com_c = pytest.mark.skipif(
    shutil.which("cc") is None or not runner.sanitizer_works(),
    reason="the sanitizer does not work here")


@pytest.fixture(scope="module")
def ctx(tmp_path_factory):
    """One for all: loading every pack for each test is most of the time."""
    casa = tmp_path_factory.mktemp("casa")
    with pytest.MonkeyPatch.context() as muda:
        muda.setenv("HOME", str(casa))
        muda.setenv("FT42_WORK", str(casa / "ft42-rendu"))
        define("pt")
        with app.Context(casa / "p.db", lang="pt",
                         palette=Palette(enabled=False)) as aberto:
            yield aberto


def corrige(ctx, eid: str, resposta: str):
    """What the grade says, and that a fail leaves an attempt behind."""
    antes = ctx.progress.stats(eid).attempts
    relatorio, gravado = correcao.avalia(ctx, ctx.by_id[eid], resposta, 1)
    assert gravado
    assert ctx.progress.stats(eid).attempts == antes + 1, relatorio.findings
    assert not correcao.por_avaliar(relatorio)
    return relatorio


# ---------------------------------------------------------------------------
#  C: the `main.c` is proven by the reference
# ---------------------------------------------------------------------------

@com_c
@pytest.mark.parametrize("eid, tira, diz", [
    ("exame/020-ft_strcpy", "\ts1[i] = '\\0';\n", "falta o terminador"),
    ("exame/023-ft_split", "\tarray[num_words] = 0;\n", ""),
    ("exame/015-copia_argv", "\tfora[quantos] = 0;\n", ""),
    ("exame/016-lista_de_argv", "\t\tnovo->next = 0;\n", ""),
])
def test_rebentar_no_main_do_exercicio_e_uma_falha(ctx, eid, tira, diz):
    certa = ctx.by_id[eid].solution
    assert certa.count(tira) == 1
    relatorio = corrige(ctx, eid, certa.replace(tira, ""))
    achado = relatorio.findings[0]
    assert relatorio.outcome is Outcome.FAILS
    assert "`main.c`" in achado.why and "referência" in achado.why
    assert "do código de teste" not in achado.why
    #: The terminator is only blamed when the report shows it.
    assert ("terminador" in achado.why) is bool(diz) and diz in achado.why
    assert corrige(ctx, eid, certa).resolvido


@com_c
@pytest.mark.parametrize("resposta", [
    "char *ft_strcpy(char *d, char *s)\n{\n\tchar *p = d;\n\n"
    "\twhile ((*p++ = *s++))\n\t\t;\n\treturn (d);\n}\n",
    "char *ft_strcpy(char *d, char *s)\n{\n\t*d = *s;\n\tif (*s)\n"
    "\t\tft_strcpy(d + 1, s + 1);\n\treturn (d);\n}\n",
    "char *ft_strcpy(char *d, char *s)\n{\n\tint n = 0;\n\n"
    "\twhile (s[n])\n\t\tn++;\n\tdo\n\t\td[n] = s[n];\n\twhile (n--);\n"
    "\treturn (d);\n}\n",
])
def test_as_formas_certas_de_copiar_continuam_a_passar(ctx, resposta):
    assert corrige(ctx, "exame/020-ft_strcpy", resposta).resolvido


@pytest.mark.parametrize("tamanho, funcao, culpa", [
    (6, "strlen", True), (1, "strlen", False), (6, "conta", False),
    (4, "main", False)])
def test_so_se_fala_do_terminador_quando_foi_ele(tamanho, funcao, culpa):
    """A text function that read past the end, and more than one byte."""
    achado = Finding(
        severity=Severity.FAIL, title="x (caso 1)", file="main.c",
        evidence=f"READ of size {tamanho} at 0x60 thread T0\n"
                 f"    #0 0x7f1 in {funcao} main.c:3\n"
                 "0x60 is located 0 bytes after 5-byte region")
    porque, arranjo = cex._outside_the_answer(achado, False)
    assert ("terminador" in porque) is culpa
    assert ("'\\0'" in arranjo) is culpa


ESTRAGADO = ("#include <stdio.h>\n#include <stdlib.h>\nint *f(void);\n"
             "int main(void)\n{\n\tint *p = f();\n"
             "\tvolatile int fora = p[1];\n\n\t(void)fora;\n"
             "\tprintf(\"%d\\n\", p[0]);\n\treturn (0);\n}\n")


def do_main(main: str, solucao: str) -> CExercise:
    return CExercise(id="t/1", title="t", level=1, statement="s",
                     solution=solucao, filename="f.c",
                     given={"main.c": main}, cases=(CCase(),))


@com_c
def test_num_main_estragado_nem_se_chumba_nem_se_prende_ninguem():
    """The reference trips in the same case: it says nothing of the answer."""
    nova = ("#include <stdlib.h>\nint *f(void)\n{\n"
            "\tint *p = malloc(sizeof(int));\n\n\t*p = 4;\n\treturn (p);\n}\n")
    fixa = "static int g_x = 4;\nint *f(void)\n{\n\treturn (&g_x);\n}\n"
    corretor = CRunner(do_main(ESTRAGADO, nova))
    assert corretor.check(nova).resolvido
    assert corretor.check(fixa).resolvido, "another kind of error, same main"


@com_c
def test_um_aviso_de_um_caso_nao_esconde_o_erro_do_seguinte():
    main = ("#include <stdio.h>\n#include <stdlib.h>\nint f(int n, char *s);\n"
            "int main(int ac, char **av)\n{\n\tchar *s = malloc(4);\n\n"
            "\t(void)ac;\n\tprintf(\"%d\\n\", f(atoi(av[1]), s) != 7);\n"
            "\tfree(s);\n\treturn (0);\n}\n")
    certa = "int f(int n, char *s)\n{\n\ts[0] = 0;\n\treturn (n == 0);\n}\n"
    errada = ("int f(int n, char *s)\n{\n\tif (n == 1)\n"
              "\t\tn = 2147483647 + n;\n\telse\n\t\ts[4] = 0;\n"
              "\treturn (n == 0);\n}\n")
    e = CExercise(id="t/2", title="t", level=1, statement="s", solution=certa,
                  filename="f.c", given={"main.c": main},
                  cases=(CCase(args=("1",)), CCase(args=("2",))))
    assert CRunner(e).check(certa).resolvido
    assert CRunner(e).check(errada).outcome is Outcome.FAILS


# ---------------------------------------------------------------------------
#  Other things an answer does
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("eid", [
    "exame/020-ft_strcpy", "shell/043", "make/001", "python/136"])
def test_texto_com_meias_letras_conta_na_mesma(ctx, eid):
    assert corrige(ctx, eid, "x \udcff").outcome is Outcome.FAILS


TRANCA = ('import sys\nos = sys.modules["os"]\n'
          'os.makedirs("a/b", exist_ok=True)\nos.chmod("a", 0)\n')


def test_uma_pasta_trancada_nao_rebenta_o_corretor_de_python(ctx):
    certa = ctx.by_id["python/136"].solution
    assert corrige(ctx, "python/136", TRANCA + certa).resolvido
    assert corrige(ctx, "python/136", TRANCA).outcome is Outcome.FAILS


@com_caixa
@pytest.mark.parametrize("sempre", [False, True])
def test_quem_estraga_a_caixa_falha_se_a_referencia_nao_a_estraga(
        monkeypatch, sempre):
    e = ShellExercise(
        id="t/3", title="t", level=1, statement="s", solution="echo certa",
        cases=(Case(cena="true", verifica=("echo ola",)),))
    verdadeiro, vezes = verifica.corre_com_cena, []

    def corre(resposta, *resto):
        vezes.append(resposta)
        if "estraga" in resposta or sempre and len(vezes) > 2:
            raise verifica.SemRelatorio("a caixa não respondeu")
        return verdadeiro(resposta, *resto)

    monkeypatch.setattr(verifica, "corre_com_cena", corre)
    relatorio = ShellRunner(e).check("echo estraga")
    assert relatorio.outcome is (Outcome.UNKNOWN if sempre else Outcome.FAILS)
    if not sempre:
        assert ShellRunner(e).check("echo certa").resolvido


# ---------------------------------------------------------------------------
#  The language a script declares
# ---------------------------------------------------------------------------

VERDADEIRAS = (
    "bash", "sh", "zsh", "ksh93", "oksh", "mksh", "fish", "python", "python3",
    "python3.12", "python2.7", "pypy3.10", "ruby3.2", "expect", "pwsh",
    "Rscript", "node", "nodejs", "perl", "lua5.4", "tclsh8.6", "gawk")
ENGANOS = (
    "python33", "python3.", "python3.99", "python3x", "basch", "bahs", "Bash",
    "bash-e", "bash.", "shh", "pyhton3", "nodes", "perll", "rubyy", "luaa",
    "phpp", "/bin/", "zshh")


@pytest.mark.parametrize("nome", VERDADEIRAS)
def test_uma_linguagem_que_falta_nao_e_avaliada(nome):
    achado = verifica._sem_a_linguagem("x.sh", nome).achado
    assert not achado.counts_against_student, achado.title


@pytest.mark.parametrize("nome", ENGANOS)
def test_um_nome_mal_escrito_e_uma_falha(nome):
    achado = verifica._sem_a_linguagem("x.sh", nome).achado
    assert achado.counts_against_student and f"`{nome}`" in achado.title


@pytest.mark.parametrize("linha, corre", [
    ("#!/usr/bin/env -S bash -e", "bash -e ./x.sh"),
    ("#!/usr/bin/env -S bash -o errexit", "bash -o errexit ./x.sh"),
    ("#!/usr/bin/env -S LC_ALL=C bash -eu", "bash -eu ./x.sh"),
    ("#!/usr/bin/env bash", "bash ./x.sh"),
    ("#!/bin/sh -eu", "sh -eu ./x.sh"),
    ("#!/usr/bin/env", "bash ./x.sh"),
    ("#!/bin/bash\r", "bash ./x.sh"),
])
def test_a_primeira_linha_diz_quem_o_le_e_com_que_opcoes(
        tmp_path, linha, corre):
    (tmp_path / "x.sh").write_text(f"{linha}\necho x\n", newline="")
    assert cena.in_its_language("bash ./x.sh", str(tmp_path)) == corre


def test_uma_primeira_linha_sem_nome_diz_o_que_la_esta(tmp_path):
    (tmp_path / "x.sh").write_text("#!/bin/\necho x\n")
    with pytest.raises(cena.Missing) as falta:
        cena.in_its_language("bash ./x.sh", str(tmp_path))
    assert falta.value.args == ("x.sh", "/bin/")


@com_caixa
def test_o_fim_de_linha_do_windows_diz_se_antes_do_chmod(ctx):
    resposta = ("printf '#!/bin/bash\\r\\necho Ola\\n' > ola.sh\n"
                "chmod +x ola.sh\n./ola.sh")
    achado = corrige(ctx, "shell/043", resposta).findings[0]
    assert "chmod" not in achado.fix and "primeira linha" in achado.fix
    sem = corrige(ctx, "shell/043", "echo 'echo Ola' > ola.sh\n./ola.sh")
    assert "chmod +x" in sem.findings[0].fix


# ---------------------------------------------------------------------------
#  The exit code of a check
# ---------------------------------------------------------------------------

@com_caixa
@pytest.mark.parametrize("prepara", ["", "true"], ids=["box each", "scene"])
def test_o_codigo_de_saida_da_verifica_conta(prepara):
    e = ShellExercise(
        id="t/4", title="t", level=1, statement="s",
        solution="echo 'echo x; exit 3' > x.sh",
        cases=(Case(cena=prepara, compare=(), verifica=("bash ./x.sh",)),))
    assert ShellRunner(e).check("echo 'echo x; (exit 3)' > x.sh").resolvido
    relatorio = ShellRunner(e).check("echo 'echo x; exit 1' > x.sh")
    assert relatorio.outcome is Outcome.FAILS
    assert "saiu com 1, esperava 3" in relatorio.findings[0].title


# ---------------------------------------------------------------------------
#  Graded at last
# ---------------------------------------------------------------------------

def test_o_que_ja_se_avaliou_volta_a_ser_proposto(ctx):
    """With the tool installed, the exercise is an ordinary one again."""
    ctx.por_avaliar.add("make/001")
    corrige(ctx, "make/001", "all:\n\tfalse\n")
    assert "make/001" not in ctx.por_avaliar


@pytest.mark.parametrize("pedido, codigo", [
    (("--track", "shell"), 1), (("--track", "shell", "--grade"), 2),
    (("--review", "--grade"), 2)])
def test_sem_nada_para_corrigir_o_grade_sai_com_2(
        ctx, monkeypatch, pedido, codigo):
    """1 is «it failed», and nothing was graded."""
    monkeypatch.setitem(ctx._trilhos, "shell", [
        e for e in ctx.track("shell") if not e.filename])
    args = build_parser().parse_args(["drill", *pedido])
    assert rendu.cmd_rendu(ctx, args) == codigo


# ---------------------------------------------------------------------------
#  What a script does inside: `ft42-watch`
# ---------------------------------------------------------------------------

BASH = "#!/bin/bash\n"
SE = "if [ -e temporario.txt ]; then echo existe; else echo limpo; fi"
CORRE = {
    "shell/176": ("parar.sh", './parar.sh\necho "$?"'),
    "shell/177": ("seguro.sh", './seguro.sh 2>/dev/null\necho "$?"'),
    "shell/183": ("limpar.sh", f"./limpar.sh\n{SE}"),
    "shell/184": ("falha-limpa.sh", f'./falha-limpa.sh\necho "$?"\n{SE}'),
    "shell/186": ("trabalhar.sh", "./trabalhar.sh"),
    "shell/188": ("registar.sh", "./registar.sh\ncat registo.txt"),
    "shell/202": ("limpa.sh", 'bash limpa.sh\necho "codigo $?"\n'
                  '[ -e "$(cat onde.txt)" ] && echo ficou || echo limpo'),
}
CD = "cd /nao-existe 2>/dev/null\necho continuei"
VAR = 'echo "$NAO_DEFINIDA" 2>/dev/null\necho cheguei'
TOCA, TRABALHA = "touch temporario.txt\n", 'echo "a trabalhar"'
DOIS = 'touch "$t/a" "$t/b"\nls "$t" | wc -l'
LINHAS = "\necho normal\necho erro >&2"
CERTAS = (
    ("shell/176", f"{BASH}set -eu\n{CD}"),
    ("shell/176", f"{BASH}set -o errexit\n{CD}"),
    ("shell/176", f"#!/bin/bash -e\n{CD}"),
    ("shell/176", f"#!/usr/bin/env -S bash -o errexit\n{CD}"),
    ("shell/176", f"{BASH}shopt -so errexit\n{CD}"),
    ("shell/177", f"{BASH}set -eu\n{VAR}"),
    ("shell/177", f"{BASH}set -o nounset\n{VAR}"),
    ("shell/177", f"#!/bin/bash -u\n{VAR}"),
    ("shell/183", f"{BASH}limpa() {{ rm -f temporario.txt; }}\n{TOCA}"
                  f"trap limpa EXIT\n{TRABALHA}"),
    ("shell/183", f"{BASH}trap 'rm -f temporario.txt' 0\n{TOCA}{TRABALHA}"),
    ("shell/183", f"#!/bin/sh\n{TOCA}trap 'rm -f temporario.txt' EXIT INT "
                  f"TERM\n{TRABALHA}"),
    #: The file last: the first command after it is the one of the `trap`.
    ("shell/183", f"{BASH}trap 'rm -f temporario.txt' EXIT\n{TRABALHA}\n"
                  f"{TOCA}"),
    ("shell/183", f"{BASH}set -euo pipefail\nmain() {{\n  local f=temporario"
                  f'.txt\n  trap "rm -f $f" EXIT\n  : > "$f"\n  {TRABALHA}\n}}'
                  '\nmain "$@"'),
    #: Right, and stopped too soon they were failed.
    ("shell/183", f"{BASH}{TOCA}builtin trap 'rm temporario.txt' EXIT\n"
                  f"{TRABALHA}"),
    ("shell/183", f"{BASH}set -o posix\n{TOCA}trap 'rm temporario.txt' EXIT\n"
                  f"{TRABALHA}"),
    ("shell/183", f"{BASH}{TOCA}{TRABALHA}\n"
                  "command trap 'rm temporario.txt' EXIT"),
    ("shell/183", f"{BASH}limpa() {{ [ -n \"$feito\" ] && return; feito=1; "
                  f"rm -f temporario.txt; }}\ntrap limpa EXIT\n{TOCA}"
                  f"{TRABALHA}\nlimpa"),
    #: Slow: running out of time to prove it accuses nobody.
    ("shell/183", f"{BASH}{TOCA}trap 'rm -f temporario.txt' EXIT\n{TRABALHA}\n"
                  "sleep 4.2\nrm temporario.txt"),
    ("shell/183", f"{BASH}{TOCA}trap 'rm -f temporario.txt' EXIT\n{TRABALHA}\n"
                  "sleep 6\nrm temporario.txt"),
    #: The trap of whoever left with an error, under `set -e`.
    ("shell/184", f"{BASH}set -e\n{TOCA}trap 'rm temporario.txt' EXIT\n"
                  "echo 'a meio'\nexit 1"),
    ("shell/186", f"{BASH}limpa() {{ rm \"$t\"/a \"$t\"/b && rmdir \"$t\"; }}\n"
                  f"t=$(mktemp -d)\ntrap limpa EXIT\n{DOIS}\nlimpa\ntrap - EXIT"),
    ("shell/183", f"{BASH}{TOCA}{TRABALHA}\ntrap 'rm temporario.txt' EXIT"),
    ("shell/183", f"{BASH}{TOCA}trap 'rm temporario.txt' EXIT\n{TRABALHA}\n"
                  "rm temporario.txt\ntrap - EXIT"),
    ("shell/184", f"{BASH}{TOCA}trap 'if [ $? -ne 0 ]; then rm temporario.txt;"
                  " fi' EXIT\necho 'a meio'\nexit 1"),
    ("shell/186", f"{BASH}set -euo pipefail\nt=$(mktemp -d)\n"
                  f"trap 'rm \"$t\"/*; rmdir \"$t\"' EXIT\n{DOIS}"),
    ("shell/186", f"{BASH}t=$(mktemp -d)\ntrap 'rm \"$t/a\" \"$t/b\" && "
                  f"rmdir \"$t\"' EXIT\n{DOIS}"),
    ("shell/186", f"{BASH}cria() {{ local d; d=$(mktemp -d); echo \"$d\"; }}\n"
                  f"trap 'rm -rf \"$t\"' EXIT\nt=$(cria)\n{DOIS}"),
    ("shell/186", f"{BASH}trap 'rm -rf \"$t\"' EXIT\nnovo=$(mktemp -d)\n"
                  f"readonly t=\"$novo\"\n{DOIS}"),
    ("shell/186", f"{BASH}(\nt=$(mktemp -d)\ntrap 'rm -rf \"$t\"' EXIT\n"
                  f"{DOIS}\n)"),
    ("shell/202", f"{BASH}t=$(mktemp)\ntrap 'rm -f \"$(cat onde.txt)\"' EXIT\n"
                  "echo \"$t\" > onde.txt\nexit 3"),
    ("shell/184", f"{BASH}exec 2>/dev/null\n{TOCA}trap 'c=$?; rm temporario"
                  ".txt; exit $c' TERM EXIT\necho 'a meio'\nexit 1"),
    ("shell/184", f"#!/bin/sh\n{TOCA}limpa()\n{{\n  if [ -f temporario.txt ]"
                  "; then\n    rm -- temporario.txt\n  fi\n}\n"
                  "trap limpa 0\necho 'a meio'\nexit 1"),
    ("shell/186", f"#!/bin/sh\nset -eu\nt=''\ntrap 'rm -rf \"$t\"' EXIT\n"
                  f"t=$(mktemp -d)\n{DOIS}"),
    ("shell/186", f"{BASH}trap 'rm -rf \"$t\"' EXIT INT\nnova=$(mktemp -d)\n"
                  f"t=$nova\n{DOIS}"),
    ("shell/186", f"{BASH}t=$(mktemp -d /tmp/meu.XXXXXX) || exit 1\n"
                  f"limpa() {{ rm -rf \"$t\"; }}\ntrap limpa EXIT\n{DOIS}"),
    ("shell/188", f"{BASH}exec &> registo.txt{LINHAS}"),
    ("shell/188", f"#!/bin/sh\nexec 1>registo.txt; exec 2>&1{LINHAS}"),
    ("shell/188", f"{BASH}regista() {{ exec >\"$1\" 2>&1; }}\n"
                  f"regista registo.txt{LINHAS}"),
    ("shell/202", f"{BASH}t=$(mktemp)\nlimpa() {{ rm -f \"$t\"; }}\n"
                  "trap limpa EXIT\necho \"$t\" > onde.txt\nexit 3"),
    ("shell/202", "#!/bin/sh\ntrap 'rm -f \"$t\"' 0 1 2 15\nt=$(mktemp)\n"
                  "echo \"$t\" > onde.txt\nexit 3"),
    ("shell/202", f"{BASH}mktemp > onde.txt\n"
                  "trap 'rm -f \"$(cat onde.txt)\"' EXIT\n(exit 3)"),
)
ERRADAS = (
    ("shell/176", f"{BASH}# set -e\n{CD.replace('null', 'null || exit 1')}"),
    ("shell/176", f"{BASH}echo 'set -e' >/dev/null\n"
                  f"{CD.replace('null', 'null || exit 1')}"),
    ("shell/177", f'{BASH}# set -u\n[ -z "$NAO_DEFINIDA" ] && exit 1\n'
                  "echo cheguei"),
    ("shell/177", f'{BASH}echo "${{NAO_DEFINIDA:?}}" 2>/dev/null\n'
                  "echo cheguei # -u"),
    ("shell/183", f"{BASH}{TOCA}{TRABALHA}\nrm temporario.txt"),
    ("shell/183", f"{BASH}{TOCA}# trap 'rm temporario.txt' EXIT\n"
                  f"{TRABALHA}\nrm temporario.txt"),
    ("shell/183", f"{BASH}{TOCA}trap 'rm temporario.txt' INT\n{TRABALHA}\n"
                  "rm temporario.txt"),
    ("shell/183", f"{BASH}{TOCA}{TRABALHA}\nrm temporario.txt\n"
                  "trap 'rm -f temporario.txt' EXIT\n:"),
    ("shell/183", f"{BASH}{TOCA}trap true EXIT\n{TRABALHA}\n"
                  "for i in {1..40}; do :; done\nrm temporario.txt"),
    ("shell/183", f"{BASH}trap 'rm -f outro.txt' EXIT\n{TOCA}{TRABALHA}\n"
                  "rm temporario.txt"),
    ("shell/184", f"{BASH}{TOCA}echo 'a meio'\nrm temporario.txt\nexit 1"),
    ("shell/184", f"{BASH}{TOCA}trap true EXIT\necho 'a meio'\n"
                  "rm temporario.txt\nexit 1"),
    ("shell/186", f"{BASH}t=$(mktemp -d)\n{DOIS}\nrm -r \"$t\""),
    ("shell/186", f"{BASH}t=$(mktemp -d)\ntrap true EXIT\n{DOIS}\n"
                  "rm -r \"$t\""),
    ("shell/188", f"{BASH}{{ echo normal; echo erro >&2; }} > registo.txt "
                  "2>&1"),
    ("shell/188", f"{BASH}# exec > registo.txt\necho normal > registo.txt\n"
                  "echo erro >> registo.txt"),
    ("shell/202", f"{BASH}t=$(mktemp)\noutro=$(mktemp)\ntrap 'rm \"$t\"' EXIT\n"
                  "echo \"$t\" > onde.txt\nexit 3"),
    ("shell/202", f"{BASH}t=$(mktemp)\necho \"$t\" > onde.txt\nrm \"$t\"\n"
                  "exit 3"),
    ("shell/202", f"{BASH}t=$(mktemp)\ntrap true EXIT\necho \"$t\" > onde.txt"
                  "\nrm \"$t\"\nexit 3"),
)


def guiao(eid: str, texto: str) -> str:
    nome, corre = CORRE[eid]
    return f"cat > {nome} <<'FIM'\n{texto}\nFIM\nchmod +x {nome}\n{corre}"


@com_caixa
@pytest.mark.parametrize("eid, texto", CERTAS)
def test_pedir_por_outra_forma_tambem_serve(ctx, eid, texto):
    relatorio = corrige(ctx, eid, guiao(eid, texto))
    assert relatorio.resolvido, relatorio.findings


@com_caixa
@pytest.mark.parametrize("eid, texto", ERRADAS)
def test_dar_o_resultado_sem_o_que_se_pediu_e_uma_falha(ctx, eid, texto):
    relatorio = corrige(ctx, eid, guiao(eid, texto))
    assert relatorio.outcome is Outcome.FAILS
    achado = relatorio.findings[0]
    assert any(x in achado.title for x in
               ("nunca usa", "não limpa tudo", "chega tarde"))
    #: The command is ft42's own: nobody can copy it.
    assert "ft42-watch" not in f"{achado.title}{achado.why}{achado.evidence}"


@pytest.mark.parametrize("comando, prepara", [
    ("ft42-watch ./x.sh", ""), ("ft42-watch -x ./x.sh", ""),
    ("ft42-watch -e x.sh", ""), ("ft42-watch exec ./x.sh f.txt", ""),
    ("ft42-watch -e ./x.sh | cat", ""), ("ft42-watch -e ./x.sh", "true")])
def test_um_ft42_watch_mal_escrito_e_recusado(comando, prepara):
    with pytest.raises(ValueError, match="ft42-watch"):
        verifica.recusa_o_caso((comando,), prepara)


@com_caixa
def test_espreitar_nao_deixa_nada_na_pasta(tmp_path):
    (tmp_path / "caso").mkdir()
    (tmp_path / "caso/x.sh").write_text("trap 'echo' EXIT\necho x\n")
    antes = os.listdir(tmp_path)
    vistos = verifica.corre(
        ("ft42-watch trap ./x.sh t.txt", "ls -A"), tmp_path / "caso", 10)
    assert [v.result.stdout for v in vistos] == ["yes\n", "x.sh\n"]
    assert os.listdir(tmp_path) == antes
