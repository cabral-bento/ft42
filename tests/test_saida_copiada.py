"""Shell and make: who copies the output of an essential exercise fails.

`tools/saida_copiada.tsv` has one line for each exercise, written by the script
of the same name. Here is the proof of the ones that were closed: right code
written another way passes, and a copy and a likely mistake do not.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "tools")]

import saida_copiada  # noqa: E402

from ft42.core import traducao  # noqa: E402
from ft42.core.makeex import MakeRunner  # noqa: E402
from ft42.core.makepack import load_make_pack  # noqa: E402
from ft42.core.shellex import ShellRunner  # noqa: E402
from ft42.core.shellpack import load_shell_pack  # noqa: E402

TUDO = {e.id: e for e in (*load_shell_pack(), *load_make_pack())}


def mostra(texto: str) -> str:
    return f"mostrar:\n\t@printf '%s\\n' \"{texto}\"\n.PHONY: mostrar\n"


#: exercise: (right, written another way; a likely mistake).
PROVAS = {
    "shell/009": ("mv -- rascunho.txt ./final.txt",
                  "cp rascunho.txt final.txt"),
    "shell/126": ("cd destino && tar xf ../copia.tar", "tar -xf copia.tar"),
    "shell/141": ("nome=$1\nprintf '%s\\n' \"$nome\"", "nome=$1\necho $nome"),
    "shell/142": ("nome=$1\nprintf 'ola %s\\n' \"$nome\" '$nome'",
                  "nome=$1\necho 'ola $nome'\necho 'ola $nome'"),
    "shell/170": ("echo $(($1+$2)); echo $(($1/$2)); echo $(($1%$2))",
                  "echo $(($1+$2)); echo $(($1%$2)); echo $(($1/$2))"),
    "shell/145": ("ls naoexiste &>/dev/null; c=$?; printf '%d\\n' $c",
                  "ls naoexiste 2>/dev/null || echo $?"),
    "shell/147": ("[[ $1 == \"$2\" ]] && echo iguais || echo diferentes",
                  "a=ola\nb=ola\n[ $a = $b ] && echo iguais || echo diferentes"),
    "shell/148": ("(( $1 > 5 )) && echo grande || echo pequeno",
                  "if [ $1 -ge 5 ]; then echo grande; else echo pequeno; fi"),
    "shell/158": ("function saudar { printf 'ola, %s\\n' \"$1\"; }\n"
                  "for n; do saudar \"$n\"; done",
                  "saudar() { echo \"ola, $1\"; }\nsaudar ana\nsaudar bo"),
    "shell/178": ("ls nao-existe 2>&1 | wc -l >/dev/null; echo $?\n"
                  "(set -o pipefail; ls nao-existe 2>&1 | wc -l >/dev/null)\n"
                  "echo $?",
                  "for i in 1 2; do ls nao-existe 2>&1 | wc -l >/dev/null\n"
                  "echo $?; done"),
    "shell/191": ("for f in a b c; do : > $f & done; wait\nset -- *; echo $#",
                  "touch a & touch b & touch c & wait; ls a b c | wc -l"),
    "shell/192": ("timeout 1s sleep $1 && echo 0 || echo $?\n"
                  "timeout 5 true; echo $?",
                  "timeout 1 sleep 5; echo $?; timeout 5 true; echo $?"),
    "make/006": ("relatorio.txt: dados.txt; @echo pronto > $@\n"
                 "dados.txt: ; @echo 1 > $@\n",
                 "relatorio.txt:\n\techo 1 > dados.txt\n"
                 "\techo pronto > relatorio.txt\n"),
    "make/051": ("SRCS := main.c util.c\n"
                 + mostra("$(subst .c,.o,$(SRCS))"),
                 mostra("$(subst .c,.o,main.c util.c)")),
    "make/052": ("SRCS ?= main.c util.c\n"
                 + mostra("$(patsubst %.c,%.o,$(SRCS))"),
                 mostra("$(patsubst %.c,%.o,main.c util.c)")),
    "make/053": ("SRCS := main.c util.c parse.c\n"
                 + mostra("$(SRCS:%.c=%.o)"),
                 "SRCS = main.c util.c parse.c\n" + mostra("$(SRCS)")),
    "make/054": ("NAMES := main util\n" + mostra("$(NAMES:%=obj/%)"),
                 "NAMES = main util\n" + mostra("obj/$(NAMES)")),
    "make/055": ("NAMES := main util\n" + mostra("$(NAMES:%=%.o)"),
                 "NAMES = main util\n" + mostra("$(NAMES).o")),
    "make/056": ("SRCS := src/main.c src/parse/util.c\n"
                 + mostra("$(foreach s,$(SRCS),$(notdir $s))"),
                 "SRCS = src/main.c src/parse/util.c\n"
                 + mostra("$(SRCS:src/%=%)")),
    "make/057": ("SRCS := src/main.c lib/util.c\n"
                 + mostra("$(foreach s,$(SRCS),$(dir $s))"),
                 "SRCS = src/main.c lib/util.c\n"
                 + mostra("$(patsubst %/,%,$(dir $(SRCS)))")),
    "make/059": ("FILES := main.c util.h parse.c libft.a\n"
                 + mostra("$(filter-out %.h %.a %.o,$(FILES))"),
                 "FILES = main.c util.h parse.c libft.a\n"
                 + mostra("$(filter-out util.h libft.a,$(FILES))")),
    "make/060": ("SRCS := main.c util.c parse.c\n"
                 + mostra("$(strip $(filter-out main.c,$(SRCS)))"),
                 "SRCS = main.c util.c parse.c\n"
                 + mostra("$(filter util.c parse.c,$(SRCS))")),
    "make/070": ("SRCS := a.c b.c\nN := $(words $(SRCS))\n"
                 "mostrar: ; @echo pronto\n$(info fontes: $N)\n",
                 "SRCS = a.c b.c\n$(info fontes: 2)\n"
                 "mostrar:\n\t@echo pronto\n"),
    "make/082": ("SRCS := a.c b.c\nOBJS := $(patsubst %.c,%.o,$(SRCS))\nvars:\n"
                 "\t@printf '%s\\n' 'SRCS = $(SRCS)' 'OBJS = $(OBJS)' "
                 "'N = $(words $(OBJS))'\n",
                 "SRCS = a.c b.c\nvars:\n\t@echo 'SRCS = $(SRCS)'\n"
                 "\t@echo 'OBJS = $(SRCS:.c=.o)'\n\t@echo 'N = 2'\n"),
    "make/092": ("mostrar:\n\t@echo $(FLAGS)\nFLAGS := -Wall\n"
                 "ifneq (,$(DEBUG))\nFLAGS := $(FLAGS) -g\nendif\n",
                 "FLAGS = -Wall -g\nmostrar:\n\t@echo $(FLAGS)\n"),
    "make/093": ("mostrar:\nifdef X\n\t@echo tem\nelse\n\t@echo nao tem\n"
                 "endif\n",
                 "ifdef $(X)\nM = nao tem\nelse\nM = tem\nendif\n"
                 "mostrar:\n\t@echo $(M)\n"),
    "make/095": ("NIVEL := outro\nifeq '$(N)' '1'\nNIVEL := um\n"
                 "else ifeq '$(N)' '2'\nNIVEL := dois\nendif\n"
                 "mostrar: ; @echo $(NIVEL)\n",
                 "ifeq ($(N),1)\nM = um\nelse\nM = dois\nendif\n"
                 "mostrar:\n\t@echo $(M)\n"),
    "make/102": ("mostrar: ; @echo ${CC} ${OPT}\n-include ./config.mk\n",
                 "CC = clang\nOPT = -O2\nmostrar:\n\t@echo $(CC) $(OPT)\n"),
    "make/103": ("mostrar: ; @echo ok\nsinclude opcional.mk\n",
                 "mostrar:\n\t@echo ok\n"),
    "make/117": ("verificar: ; @test -e alvo.txt && echo existe || echo falta\n",
                 "verificar:\n\t@if [ alvo.txt = '' ]; then echo existe; "
                 "else echo falta; fi\n"),
    "make/084": ("FILES := a.txt b.txt\ncontar:\n\t@set -e; for f in $(FILES); "
                 "do printf '%s: %d\\n' $$f $$(cat $$f | wc -l); done\n",
                 "FILES = a.txt b.txt\ncontar:\n\t@n=0; for f in $(FILES); do "
                 "n=$$((n + 1)); echo $$f: $$n; done\n"),
    "make/149": ("verificar: ; @test -f author && echo ok || "
                 "{ echo falta o author; exit 1; }\n",
                 "verificar:\n\t@echo falta o author; exit 1\n"),
}

#: More right answers, which used to fail.
OUTRAS = {
    "make/092": ["G = $(if $(DEBUG),-g)\nFLAGS = -Wall $(G)\n"
                 + mostra("$(FLAGS)")],
    "make/093": ["ifdef X\nM = tem # X exists\nelse\nM = nao tem # no X\n"
                 "endif\n" + mostra("$(M)")],
    "make/149": ["ifeq ($(wildcard author),)\n$(error falta o author)\nendif\n"
                 "verificar: ; @echo ok\n",
                 "verificar: author\n\t@echo ok\nauthor:\n"
                 "\t@echo falta o author; exit 1\n"],
    #: What is asked is the output: how the last command ends is not.
    "shell/126": ["tar -xf copia.tar -C destino\n[ $? -ne 0 ] && echo erro"],
    "shell/141": ["nome=$1\necho \"$nome\"\n[ -z \"$nome\" ] && echo vazio"],
    "shell/142": ["nome=$1\necho \"ola $nome\"\necho 'ola $nome'\n"
                  "[ -z \"$nome\" ] && echo vazio"],
    "shell/158": ["saudar() { echo \"ola, $1\"; }\nsaudar \"$1\"\nsaudar \"$2\"\n"
                  "[ $# -gt 2 ] && saudar \"$3\""],
    "shell/170": ["echo $(($1+$2)); echo $(($1/$2)); r=$(($1%$2))\n"
                  "echo $r; exit $r"],
    "shell/191": ["touch a & touch b & touch c & wait\nn=$(ls | wc -l)\n"
                  "echo $n; [ $n -lt 3 ] && echo faltam"],
    "shell/145": ["ls naoexiste 2>/dev/null\nc=$?\necho $c\nexit $c"],
    "shell/147": ["[ \"$1\" = \"$2\" ] && echo iguais\n"
                  "[ \"$1\" != \"$2\" ] && echo diferentes"],
    "shell/148": ["[ $1 -gt 5 ] && echo grande\n[ $1 -le 5 ] && echo pequeno"],
    "shell/178": ["ls nao-existe 2>&1 | wc -l >/dev/null; echo $?\n"
                  "set -o pipefail\nls nao-existe 2>&1 | wc -l >/dev/null\n"
                  "c=$?; echo $c; exit $c"],
    "shell/192": ["timeout 5 true; b=$?; timeout 1 sleep $1; a=$?\n"
                  "echo $a; echo $b; exit $a"],
}


def _corrige(ident: str, resposta: str):
    exercicio = TUDO[ident]
    corretor = MakeRunner if ident.startswith("make/") else ShellRunner
    return corretor(exercicio).check(resposta)


def test_a_tabela_tem_todos_e_cada_excecao_diz_porque():
    linhas = saida_copiada.le()
    linhas.pop("exercise")
    assert list(linhas) == list(TUDO)
    base = saida_copiada.base("shell", "make")
    assert {i for i, linha in linhas.items() if linha[1] == "base"} == base
    abertos = [linha for i, linha in linhas.items()
               if i in base and linha[2] == "passes"]
    assert len(abertos) <= 10
    assert [linha[0] for linha in abertos if not linha[3].strip()] == []
    assert {linhas[i][2] for i in PROVAS} == {"refused"}


@pytest.mark.parametrize("ident", PROVAS)
def test_a_copia_chumba_e_a_certa_invulgar_passa(ident):
    certa, errada = PROVAS[ident]
    for resposta in (certa, *OUTRAS.get(ident, ())):
        r = _corrige(ident, resposta)
        assert r.resolvido, (resposta, r.sorted_findings())
    for resposta in (errada, *saida_copiada.copias(TUDO[ident])):
        r = _corrige(ident, resposta)
        assert r.student_failures, resposta


@pytest.mark.parametrize("ident", [
    e.id for e in load_make_pack()
    if any("stdout" in c.compare for c in e.cases)])
def test_quando_os_comandos_a_vista_chumbam_o_enunciado_diz_o(ident):
    """make shows each command, and without `@` the output is another one."""
    exercicio = TUDO[ident]
    a_vista = re.sub(r"(?m)^\t@", "\t", exercicio.solution)
    if _corrige(ident, a_vista).resolvido:
        return
    for lingua in ("pt", "en"):
        assert re.search("`@(`|echo)",
                         traducao.localiza(exercicio, lingua).statement), lingua


def test_so_o_espaco_no_fim_da_linha_e_que_nao_conta():
    """In any line, and an empty line is not a space."""
    certa = TUDO["make/082"].solution
    linha = '"OBJS = $(OBJS)"'
    assert certa.count(linha) == 1
    assert _corrige("make/082",
                    certa.replace(linha, '"OBJS = $(OBJS)  "')).resolvido
    assert _corrige("make/082", certa.replace(
        linha, linha + "\n\t@echo")).student_failures
