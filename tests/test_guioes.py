"""The 22 exercises that ask for a script judge what the script does.

Its output written by hand used to be enough. Here, for each one, a right answer
written in a way nobody expected, and the ones that only know the example.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

from ft42.core.shellex import ShellRunner
from ft42.core.shellpack import load_shell_pack
from ft42.core.verdict import Outcome, separa_chamada


def guiao(nome: str, texto: str, corre: str) -> str:
    return f"cat > {nome} <<'FIM'\n{texto}\nFIM\n{corre}"


#: Right, and written in a way nobody expected.
CERTAS = {
    "043": guiao("ola.sh", "#!/usr/bin/env python3\nprint('Ola do script')",
                 "chmod 755 ola.sh; ./ola.sh"),
    "044": guiao("saudar.sh", "#!/bin/sh\nnome=$1\nprintf 'Ola, %s\\n' \"$nome\"",
                 "sh saudar.sh Maria"),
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

PACK = {e.id.split("/")[1]: e for e in load_shell_pack()}


def sem_fazer_nada(exercicio, pasta: Path) -> str:
    """The right screen and the right files, with a script that does nothing."""
    nomes = re.findall(r"^cat > (\S+\.sh) <<", exercicio.solution, re.M)
    dito = subprocess.run(
        ["bash", "-c", exercicio.cases[0].setup + "\n" + exercicio.solution],
        cwd=pasta, env={**os.environ, "TMPDIR": str(pasta)},
        capture_output=True, text=True).stdout
    outros = {"188": "printf 'normal\\nerro\\n' > registo.txt\n",
              "202": "echo /nao/ha > onde.txt\n",
              "197": "for f in *.txt; do mv \"$f\" \"${f%.txt}.md\"; done\n",
              }.get(exercicio.id.split("/")[1], "")
    return "".join(f"printf '#!/bin/bash\\ntrue\\n' > {n}\n" for n in nomes) \
        + outros + f"cat <<'FIM'\n{dito}FIM"


@pytest.mark.parametrize("numero", CERTAS)
def test_a_saida_escrita_a_mao_nao_chega(numero, tmp_path):
    exercicio = PACK[numero]
    relatorio = ShellRunner(exercicio).check(
        sem_fazer_nada(exercicio, tmp_path))
    assert relatorio.outcome is Outcome.FAILS
    call, _ = separa_chamada(relatorio.findings[0].evidence)
    assert call in exercicio.cases[0].verifica


@pytest.mark.parametrize("numero", FIXAS)
def test_nem_escrita_dentro_do_guiao(numero):
    relatorio = ShellRunner(PACK[numero]).check(FIXAS[numero])
    assert relatorio.outcome is Outcome.FAILS
    assert separa_chamada(relatorio.findings[0].evidence)[0]


@pytest.mark.parametrize("numero", CERTAS)
def test_a_referencia_e_uma_certa_invulgar_passam(numero):
    for resposta in (PACK[numero].solution, CERTAS[numero]):
        relatorio = ShellRunner(PACK[numero]).check(resposta)
        assert relatorio.resolvido, relatorio.findings
        #: It was run: nothing is left to say about its text.
        assert not relatorio.unchecked


def test_cada_guiao_corre_com_outros_dados():
    assert len(CERTAS) == 22
    for numero in CERTAS:
        comandos = [c for caso in PACK[numero].cases for c in caso.verifica]
        assert len(comandos) >= 2, numero
        #: A longer one is broken in two on the screen, and cannot be copied.
        assert all(len(c) <= 85 for c in comandos), numero
