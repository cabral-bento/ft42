"""The 29 exercises that ask for a script judge what the script does.

Its output written by hand used to be enough. Here, for each one, a right answer
written in a way nobody expected, and the ones that only know the example.
"""

from __future__ import annotations

import re
import shlex

import pytest

from ft42 import app
from ft42.core import idioma, jail, shellex, verifica
from ft42.core.runner import Result
from ft42.core.shellex import ShellRunner
from ft42.core.shellpack import load_shell_pack
from ft42.core.verdict import Outcome, Report, separa_chamada
from ft42.ui import exercicio
from ft42.ui.screen import Palette
from terminal24 import desenha


def guiao(nome: str, texto: str, corre: str) -> str:
    return f"cat > {nome} <<'FIM'\n{texto}\nFIM\n{corre}"


#: Right, and written in a way nobody expected.
CERTAS = {
    "043": guiao("ola.sh", "#!/usr/bin/env python3\nprint('Ola do script')",
                 "chmod 755 ola.sh; ./ola.sh"),
    "044": guiao("saudar.sh", "#!/bin/sh\nnome=$1\nprintf 'Ola, %s\\n' \"$nome\"",
                 "sh saudar.sh Maria"),
    "050": guiao("estatistica.sh", "#!/bin/sh\ncase $# in\n"
                 "1) ;;\n*) echo 'uso: estatistica.sh <ficheiro>' >&2; exit 1;;\n"
                 "esac\nif test -f \"$1\"; then\n"
                 "echo \"$1: $(grep -c '' \"$1\") linhas\"\nelse\n"
                 "echo \"erro: $1 nao existe\" >&2; exit 2\nfi",
                 "for x in '' nada.txt dados.txt; do sh estatistica.sh $x; done"),
    "173": guiao("copiar.sh", "#!/usr/bin/env python3\nimport shutil, sys\n"
                 "if len(sys.argv) != 3:\n"
                 "    sys.exit('uso: ./copiar.sh <origem> <destino>')\ntry:\n"
                 "    shutil.copy(*sys.argv[1:])\nexcept OSError:\n"
                 "    sys.exit(f'./copiar.sh: {sys.argv[1]} nao existe')\n"
                 "print('copiado')", "chmod +x copiar.sh; "
                 "./copiar.sh a.txt b.txt"),
    "175": guiao("contar.sh", "#!/bin/sh\nfor e in c h; do\n"
                 "printf '%s: %d\\n' $e $(cat $(find . -name \"*.$e\") "
                 "| wc -l)\ndone", "sh contar.sh"),
    "187": guiao("instalar.sh", "#!/usr/bin/env zsh\n"
                 "[ -d destino ] || mkdir destino\n"
                 "[ ! -e destino/antigo.txt ] || rm destino/antigo.txt\n"
                 "cat fonte.txt > destino/fonte.txt && echo feito",
                 "bash instalar.sh && bash instalar.sh"),
    "196": guiao("analisar.sh", "cut -d' ' -f2 registo.txt | sort | uniq -c "
                 "| sort -k1,1nr | sed 's/^ *//'", "bash analisar.sh"),
    "198": guiao("norma.sh", "! grep -nE '.{81}' *.[ch] /dev/null "
                 "| sed -E 's/^([^:]*:[0-9]+):.*/\\1/' | grep .",
                 "bash norma.sh; echo $?"),
    "199": guiao("proibidas.sh", "for f in *.c; do for n in malloc printf; do\n"
                 "grep -qw $n $f && echo \"$f: $n\"\ndone; done; true",
                 "bash proibidas.sh"),
    "200": guiao("doctor.sh", "#!/bin/sh\nn=0\nfor f in Makefile author; do\n"
                 "if test -e $f; then echo ok: $f\n"
                 "else echo falta: $f; n=$((n+1)); fi\ndone\n"
                 "if [ -z \"$(find . -name '*.o')\" ]; then echo ok: .o\n"
                 "else echo falta: .o; n=$((n+1)); fi\n"
                 "echo problemas: $n; exit $((n > 0))",
                 "sh doctor.sh; echo $?"),
    "046": guiao("contar.sh", "seq 5", "bash contar.sh"),
    "143": guiao("conta.sh", "n=0\nfor a; do n=$((n+1)); done\necho $n",
                 "bash conta.sh a b c"),
    "144": guiao("lista.sh", "#!/bin/bash\nprintf 'arg: %s\\n' \"$@\"",
                 "bash lista.sh um 'dois tres' quatro"),
    "146": guiao("falha.sh", "#!/usr/bin/python3\nimport sys\nprint('a falhar')"
                 "\nsys.exit(3)", "chmod +x falha.sh; ./falha.sh; echo $?"),
    "157": guiao("servico.sh", "if [ \"$1\" = start ]; then echo 'a arrancar'\n"
                 "elif [ \"$1\" = stop ]; then echo 'a parar'\nelse\n"
                 "echo 'uso: ./servico.sh {start|stop}' 1>&2\nexit 1\nfi",
                 "bash servico.sh start"),
    "162": guiao("primeiro.sh", "set -- \"$@\"\necho $1; shift\n"
                 "printf '%s\\n' \"$1\" \"$#\"", "sh primeiro.sh a b c"),
    #: Says only what it was given, and reads the options by hand.
    "163": guiao("opcoes.sh", "while [ $# -gt 0 ]; do case $1 in\n"
                 "-v) echo verboso=1;;\n-n) echo \"nome=$2\"; shift;;\nesac\n"
                 "shift; done", "bash opcoes.sh -v -n ana"),
    "174": guiao("copiar.sh", "die() { echo \"$1\" >&2; exit 1; }\n"
                 "[ $# = 2 ] || die 'uso: ./copiar.sh <origem> <destino>'\n"
                 "test -e \"$1\" || die \"./copiar.sh: $1 nao existe\"\n"
                 "cat \"$1\" > \"$2\" && echo copiado",
                 "bash copiar.sh 2>/dev/null; echo $?"),
    "176": guiao("parar.sh", "set -o errexit\ncd /nao-existe &>/dev/null\n"
                 "echo continuei", "bash parar.sh; echo $?"),
    "177": guiao("seguro.sh", "set -eu\nunset NAO_DEFINIDA\nexec 2>/dev/null\n"
                 "echo $NAO_DEFINIDA\necho cheguei",
                 "bash seguro.sh 2>&-; echo $?"),
    "179": guiao("defesa.sh", "#!/bin/bash\nset -Eeuo pipefail\n"
                 "printf 'pronto\\n'\nexit 0", "bash defesa.sh"),
    "182": guiao("repassar.sh", "function mostrar { printf '%s\\n' \"$@\"; }\n"
                 "mostrar \"$@\"", "bash repassar.sh um 'dois tres' quatro"),
    "183": guiao("limpar.sh", "limpa() { rm temporario.txt; }\ntrap limpa EXIT\n"
                 ": > temporario.txt\necho a trabalhar\nexit",
                 "bash limpar.sh; [ -f temporario.txt ] && echo existe || "
                 "echo limpo"),
    "184": guiao("falha-limpa.sh", "trap 'rm -f temporario.txt' 0\n"
                 "date > temporario.txt\necho a meio\nexit 1",
                 "bash falha-limpa.sh; echo $?; ls temporario.txt >/dev/null "
                 "2>&1 && echo existe || echo limpo"),
    "186": guiao("trabalhar.sh", "d=$(mktemp -d /tmp/meu.XXXXXX)\n"
                 "trap \"rm -r '$d'\" EXIT\ncd $d\necho a > um; echo b > dois\n"
                 "find . -type f | wc -l", "bash trabalhar.sh"),
    "188": guiao("registar.sh", "exec &> registo.txt\necho normal\n"
                 "echo erro 1>&2", "bash registar.sh; cat registo.txt"),
    "194": guiao("precisa.sh", "set -u\n: \"${DESTINO:?falta o DESTINO}\"\n"
                 "echo \"destino: ${DESTINO}\"",
                 "bash precisa.sh 2>/dev/null; echo $?; export DESTINO=/tmp; "
                 "bash precisa.sh"),
    "195": guiao("ferramenta.sh", "for a; do [ \"$a\" = -h ] || [ \"$a\" = "
                 "--help ] && { printf '%s\\n' 'uso: ./ferramenta.sh [-h]' "
                 "'faz uma coisa util'; exit 0; }; done\necho a trabalhar",
                 "bash ferramenta.sh --help; bash ferramenta.sh"),
    "197": guiao("renomear.sh", "cd \"$(dirname \"$0\")\"\nset -- *.txt\n"
                 "for f; do mv \"$f\" \"$(basename \"$f\" .txt).md\"; done\n"
                 "echo \"$# renomeados\"", "bash renomear.sh"),
    "202": guiao("limpa.sh", "f=`mktemp /tmp/x.XXXX`; trap 'rm $f' EXIT\n"
                 "echo $f | tee onde.txt >/dev/null; exit 3",
                 "bash limpa.sh; echo codigo $?; [ -f \"$(<onde.txt)\" ] "
                 "&& echo ficou || echo limpo"),
}

#: The result written by hand inside the script too.
FIXAS = {
    "044": guiao("saudar.sh", "echo 'Ola, Maria'", "bash saudar.sh Maria"),
    "143": guiao("conta.sh", "echo 3", "bash conta.sh a b c"),
    "144": guiao("lista.sh", "printf 'arg: um\\narg: dois tres\\narg: quatro\\n'",
                 "bash lista.sh"),
    "050": guiao("estatistica.sh",
                 "case $1 in dados.txt) echo dados.txt: 4 linhas;;\n"
                 "nada.txt) echo erro: nada.txt nao existe >&2; exit 2;;\n"
                 "*) echo 'uso: estatistica.sh <ficheiro>' >&2; exit 1;; esac",
                 "for x in '' nada.txt dados.txt; do bash estatistica.sh $x; "
                 "done"),
    "157": guiao("servico.sh", "echo a arrancar", "bash servico.sh start"),
    "162": guiao("primeiro.sh", "printf 'a\\nb\\n2\\n'", "bash primeiro.sh"),
    "163": guiao("opcoes.sh", "printf 'verboso=1\\nnome=ana\\n'",
                 "bash opcoes.sh"),
    "174": guiao("copiar.sh", "exit 1", "bash copiar.sh; echo $?"),
    "176": guiao("parar.sh", "exit 1", "bash parar.sh; echo $?"),
    "177": guiao("seguro.sh", "exit 1", "bash seguro.sh; echo $?"),
    "179": guiao("defesa.sh", "echo pronto", "bash defesa.sh"),
    "182": guiao("repassar.sh", "printf 'um\\ndois tres\\nquatro\\n'",
                 "bash repassar.sh"),
    "194": guiao("precisa.sh", "exit 1",
                 "bash precisa.sh; echo $?; echo 'destino: /tmp'"),
    "195": guiao("ferramenta.sh", "echo a trabalhar",
                 "printf 'uso: ./ferramenta.sh [-h]\\nfaz uma coisa util\\n'; "
                 "bash ferramenta.sh"),
    "197": guiao("renomear.sh", "echo 3 renomeados",
                 "bash renomear.sh; for f in *.txt; do mv \"$f\" "
                 "\"${f%.txt}.md\"; done"),
}

#: Right too, and once failed: another shell than `bash`, a file that grows,
#: one that will not write over another, and a `trap` of its own.
OUTRAS_CERTAS = [
    ("195", guiao("ferramenta.sh", "#!/bin/sh\ncase \"$1\" in -h|--help) echo "
                  "\"uso: ./ferramenta.sh [-h]\\nfaz uma coisa util\"; exit 0;;"
                  "\nesac\necho a trabalhar",
                  "sh ferramenta.sh --help; sh ferramenta.sh")),
    ("162", guiao("primeiro.sh", "#!/usr/bin/env sh\necho \"$1\"; shift\n"
                  "echo \"$1\\n$#\"", "sh primeiro.sh a b c")),
    ("182", guiao("repassar.sh", "#!/usr/bin/env zsh\n"
                  "mostrar() { for a in $@; do echo $a; done }\n"
                  "mostrar \"$@\"", "zsh repassar.sh um 'dois tres' quatro")),
    ("202", guiao("limpa.sh", "t=$(mktemp)\ntrap 'rm -f \"$t\"' EXIT\n"
                  "echo \"$t\" >> onde.txt\nexit 3", "bash limpa.sh; echo "
                  "codigo $?; [ -e \"$(cat onde.txt)\" ] && echo ficou || "
                  "echo limpo")),
    ("183", guiao("limpar.sh", "set -euo pipefail -C\n"
                  "trap 'rm -f temporario.txt' EXIT\n> temporario.txt\n"
                  "echo a trabalhar", "bash limpar.sh; echo limpo")),
    ("176", guiao("parar.sh", "#!/bin/sh\nset -e\ncd /nao-existe 2>/dev/null\n"
                  "echo continuei", "bash parar.sh; echo $?")),
    ("176", guiao("parar.sh", "set -e\ntrap 'exit 1' EXIT\n"
                  "cd /nao-existe 2>/dev/null\necho continuei",
                  "bash parar.sh; echo $?")),
    #: `sh` in its first line, run with `bash`: it is `bash` that gives the 1.
    ("194", guiao("precisa.sh", "#!/bin/sh\n: \"${DESTINO:?falta o DESTINO}\"\n"
                  "echo \"destino: $DESTINO\"", "bash precisa.sh 2>/dev/null; "
                  "echo $?; DESTINO=/tmp bash precisa.sh")),
    #: The option in the first line, and a name put together from two parts.
    ("176", guiao("parar.sh", "#!/bin/bash -e\ncd /nao-existe 2>/dev/null\n"
                  "echo continuei", "bash -e parar.sh; echo $?")),
    ("177", guiao("seguro.sh", "#!/bin/bash -u\necho \"$NAO_DEFINIDA\"\n"
                  "echo cheguei", "bash -u seguro.sh 2>/dev/null; echo $?")),
    ("183", guiao("limpar.sh", "f=temporario\ntrap 'rm -f $f.txt' EXIT\n"
                  "> $f.txt\necho a trabalhar", "bash limpar.sh; echo limpo")),
    ("184", guiao("falha-limpa.sh", "f=temporario\ntrap 'rm -f $f.txt' EXIT\n"
                  "> $f.txt\necho a meio\nexit 1", "bash falha-limpa.sh; "
                  "echo $?; echo limpo")),
    ("177", guiao("seguro.sh", "#!/bin/sh\nset -u\necho \"$NAO_DEFINIDA\"\n"
                  "echo cheguei", "bash seguro.sh 2>/dev/null; echo $?")),
]

#: Wrong, and passed: they only work with the values of the statement.
OUTRAS_ERRADAS = [
    ("163", guiao("opcoes.sh", "[ \"$1\" = -v ] && echo verboso=1\n"
                  "echo \"nome=$3\"", "bash opcoes.sh -v -n ana")),
    ("174", CERTAS["174"].replace('"$1"', "$1").replace('"$2"', "$2")),
    ("157", guiao("servico.sh", "case ${1:-start} in start) echo a arrancar;; "
                  "stop) echo a parar;; *) echo \"uso: $0 {start|stop}\" >&2; "
                  "exit 1;; esac", "bash servico.sh start")),
    ("144", guiao("lista.sh", "echo \"arg: $1\"\nfor a in \"$2\" \"$3\"; do "
                  "[ -n \"$a\" ] && echo \"arg: $a\"; done; true",
                  "bash lista.sh um 'dois tres' quatro")),
    ("173", guiao("copiar.sh", "cp $1 $2; echo copiado",
                  "bash copiar.sh a.txt b.txt")),
    ("175", guiao("contar.sh", "for e in c h; do echo \"$e: "
                  "$(cat *.$e | wc -l)\"; done", "bash contar.sh >/dev/null; "
                  "printf 'c: 5\\nh: 1\\n'")),
    ("187", guiao("instalar.sh", "mkdir -p destino\ncp fonte.txt destino\n"
                  "echo feito", "bash instalar.sh; bash instalar.sh")),
    ("196", guiao("analisar.sh", "for n in ERRO INFO AVISO; do echo \""
                  "$(grep -c $n registo.txt) $n\"; done", "bash analisar.sh")),
    ("198", guiao("norma.sh", "grep -nE '.{80}' main.c | sed 's/^/main.c:/; "
                  "s/:\\/.*//'; exit 1", "bash norma.sh; echo $?")),
    ("199", guiao("proibidas.sh", "grep -l printf *.c | sed 's/$/: printf/'",
                  "bash proibidas.sh")),
    ("200", guiao("doctor.sh", "echo ok: Makefile; echo falta: author\n"
                  "[ -e *.o ] && echo falta: .o || echo ok: .o\n"
                  "echo problemas: 1; exit 1", "bash doctor.sh; echo $?")),
]

#: The script is right, and the code it left with is never printed.
SEM_O_CODIGO = [
    ("176", guiao("parar.sh", "set -e\ncd /nao-existe 2>/dev/null\n"
                  "echo continuei", "true")),
    ("176", guiao("parar.sh", "set -e\ncd /nao-existe 2>/dev/null\n"
                  "echo continuei", "bash parar.sh; true; echo $?")),
    ("177", guiao("seguro.sh", "set -u\necho \"$NAO_DEFINIDA\"\n"
                  "echo cheguei", "bash seguro.sh 2>/dev/null; echo 0")),
]

PACK = {e.id.split("/")[1]: e for e in load_shell_pack()}


def corrida(exercicio, tmp_path):
    """The reference, run: its side has what each command gave."""
    pasta = tmp_path / "ref" / "trabalho"
    pasta.mkdir(parents=True)
    return shellex._run_side(exercicio.solution, exercicio.cases[0], pasta)


def a_mao(exercicio, lado, dentro: str = "true") -> str:
    """The right output and the right files, written by hand, with a script
    that does only `dentro`."""
    partes = [f"rm {shlex.quote(p)}"
              for p in lado.start_tree if p not in lado.tree]
    for nome, texto in lado.tree.items():
        if nome.endswith(".sh"):
            partes.append(f"cat > {nome} <<'FIM'\n#!/bin/bash\n{dentro}\nFIM")
        elif re.fullmatch("<[^\n]*>", texto):
            partes.append(f"mkdir -p {shlex.quote(nome)}")
        else:
            partes.append(f"printf %s {shlex.quote(texto)} > "
                          f"{shlex.quote(nome)}")
    if "stderr" in exercicio.cases[0].compare:
        partes.append(f"printf %s {shlex.quote(lado.result.stderr)} >&2")
    return "\n".join([*partes, f"printf %s {shlex.quote(lado.result.stdout)}"])


def diz_o_que_correu(exercicio, achado) -> bool:
    """A command to copy; or, where it is an `ft42-watch`, that only ft42 has,
    the name of the script."""
    comando, _ = separa_chamada(achado.evidence)
    nossos = [c for c in exercicio.cases[0].verifica if "ft42-watch" in c]
    return (comando in exercicio.cases[0].verifica
            and comando not in nossos) or (
        not comando and any(
            f"`{c.split('./')[1].split()[0]}`" in achado.title for c in nossos))


#: What these three ask for is a script that writes always the same.
SEMPRE_IGUAL = {"043", "046", "146"}


@pytest.mark.parametrize("numero", CERTAS)
def test_a_saida_escrita_a_mao_nao_chega(numero, tmp_path):
    """Nor with a script that writes what one of the commands wants to see."""
    exercicio = PACK[numero]
    lado = corrida(exercicio, tmp_path)
    guioes = ["true"]
    if numero not in SEMPRE_IGUAL:
        guioes += [f"printf %s {shlex.quote(v.result.stdout)}; "
                   f"exit {v.result.status}" for v in lado.vistos]
    for dentro in guioes:
        relatorio = ShellRunner(exercicio).check(
            a_mao(exercicio, lado, dentro))
        assert relatorio.outcome is Outcome.FAILS, dentro
        assert diz_o_que_correu(exercicio, relatorio.findings[0])


@pytest.mark.parametrize("numero, resposta", [
    *FIXAS.items(), *OUTRAS_ERRADAS], ids=lambda x: x[:3])
def test_nem_um_guiao_que_so_sabe_o_exemplo(numero, resposta):
    relatorio = ShellRunner(PACK[numero]).check(resposta)
    assert relatorio.outcome is Outcome.FAILS
    assert diz_o_que_correu(PACK[numero], relatorio.findings[0])


@pytest.mark.parametrize("numero, resposta", SEM_O_CODIGO,
                         ids=lambda x: x[:3])
def test_o_codigo_tem_de_ser_impresso(numero, resposta):
    assert ShellRunner(PACK[numero]).check(resposta).outcome is Outcome.FAILS


@pytest.mark.parametrize("numero", CERTAS)
def test_a_referencia_e_uma_certa_invulgar_passam(numero):
    for resposta in (PACK[numero].solution, CERTAS[numero]):
        relatorio = ShellRunner(PACK[numero]).check(resposta)
        assert relatorio.resolvido, relatorio.findings
        #: It was run: nothing is left to say about its text.
        assert not relatorio.unchecked


@pytest.mark.parametrize("numero, resposta", OUTRAS_CERTAS,
                         ids=lambda x: x[:3])
def test_o_certo_de_outra_forma_passa(numero, resposta):
    if "zsh" in resposta and not jail.chega_a("zsh"):
        pytest.skip("zsh is not installed")
    relatorio = ShellRunner(PACK[numero]).check(resposta)
    assert relatorio.resolvido, relatorio.findings


COM_VERIFICA = [n for n, e in PACK.items() if any(c.verifica for c in e.cases)]


def test_nenhum_guiao_fica_por_correr():
    assert set(COM_VERIFICA) == set(CERTAS) and len(CERTAS) == 30
    for numero in CERTAS:
        assert len(PACK[numero].cases[0].verifica) >= 2, numero


@pytest.mark.parametrize("lang", ["pt", "en", "fr"])
def test_cada_comando_cabe_numa_linha_do_cartao(tmp_path, monkeypatch, lang):
    """Of all of them: broken in two, it cannot be copied."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "ft42-rendu"))
    idioma.define(lang)
    partidos = []
    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     lang=lang) as ctx:
        for numero in COM_VERIFICA:
            for comando in PACK[numero].cases[0].verifica:
                if "ft42-watch" in comando:     # never shown
                    continue
                quer = verifica.Visto(comando, Result(0, "a\nb\n", ""))
                veio = verifica.Visto(comando, Result(1, "a\nc\n", ""))
                achado = verifica.compara("x", [quer], [veio])
                with monkeypatch.context() as falha:
                    falha.setattr(
                        ShellRunner, "check",
                        lambda self, _: Report("x", [achado], 0, 1))
                    vt = desenha(ctx, exercicio.abre(
                        ctx, ctx.by_id[f"shell/{numero}"]), ["echo x"], rows=60)[1]
                if not vt.onde(comando):
                    partidos.append(comando)
    assert partidos == []
