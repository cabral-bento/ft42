"""What a project's verdict may say.

Two defects of the first version. Right code failed, because the text of a
prototype, a Makefile or a compose was compared instead of what it means. And 17
of the 24 contracts said «the moulinette would accept» to a delivery that does
nothing: what was not checked was not said.
"""

from __future__ import annotations

import json
import os
import shutil
import site
import subprocess
import sys
from pathlib import Path

import pytest

from ft42.cli import main
from ft42.core import project, pyprojeto, runner
from ft42.core.project import candidates, detect, evaluate, load_subjects
from ft42.core.verdict import (
    NOT_ASKED, Fault, Finding, Outcome, Report, Severity,
)

from test_codexion_inception import _inception
from test_project import _fake_libft

SUBJECTS = load_subjects()
README = ("*This project has been created as part of the 42 curriculum by "
          "wil.*\n\n## Description\n\n## Instructions\n\n## Resources\n")


def _escreve(raiz: Path, ficheiros: dict[str, str]) -> Path:
    for nome, texto in ficheiros.items():
        alvo = raiz / nome
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(texto)
    return raiz


def _titulos(report) -> list[str]:
    return [f.title for f in report.student_failures]


def _json(capsys, *args) -> tuple[int, dict]:
    codigo = main(["--no-color", "project", *map(str, args), "--json"])
    return codigo, json.loads(capsys.readouterr().out)


# ===========================================================================
#  Right code that failed
# ===========================================================================

#: The mandatory part and the bonus, each type written another way.
OUTRA_FORMA = (
    ("char const *", "const char *"),
    ("(unsigned int, char)", "(unsigned int i, char c)"),
    ("(unsigned int, char *)", "(unsigned int i, char *c)"),
    ("(char const ", "(const char "),
)


def _header(mudancas: dict[str, str] | None = None) -> str:
    libft = SUBJECTS["libft"]
    linhas = [p.declaration.rstrip(";") + ";"
              for p in (*libft.prototypes, *libft.bonus_prototypes)]
    texto = "\n".join(linhas)
    for de, para in OUTRA_FORMA:
        texto = texto.replace(de, para)
    for de, para in (mudancas or {}).items():
        assert de in texto, de
        texto = texto.replace(de, para)
    return ("#ifndef LIBFT_H\n# define LIBFT_H\n# include <stddef.h>\n"
            "typedef struct s_list\n{\n\tvoid\t*content;\n"
            "\tstruct s_list\t*next;\n}\tt_list;\n" + texto + "\n#endif\n")


def test_o_mesmo_tipo_escrito_de_outra_forma_nao_chumba(tmp_path):
    libft = _fake_libft(tmp_path / "libft")
    (libft / "libft.h").write_text(_header())
    report = evaluate(libft, SUBJECTS["libft"], only={"prototypes"})
    assert _titulos(report) == []
    assert "prototypes" not in [u.phase for u in report.unchecked]


def test_um_tipo_diferente_continua_a_chumbar(tmp_path):
    libft = _fake_libft(tmp_path / "libft")
    (libft / "libft.h").write_text(_header(
        {"unsigned int ft_lstsize": "int ft_lstsize"}))
    report = evaluate(libft, SUBJECTS["libft"], only={"prototypes"})
    assert _titulos(report) == ["Protótipo diferente do subject: ft_lstsize"]
    assert "int ft_lstsize" in report.student_failures[0].why


def test_um_prototipo_noutro_header_do_projeto_conta(tmp_path):
    libft = _fake_libft(tmp_path / "libft")
    (libft / "lista.h").write_text(_header())
    (libft / "libft.h").write_text('#include "lista.h"\n')
    report = evaluate(libft, SUBJECTS["libft"], only={"prototypes"})
    assert _titulos(report) == []


def test_um_header_que_nao_se_le_sozinho_nao_chumba(tmp_path):
    libft = _fake_libft(tmp_path / "libft")
    (libft / "libft.h").write_text(
        _header().replace("# include <stddef.h>", "# include <nao_ha.h>"))
    (libft / "ft_strlen.c").write_text("int\tx;\n")
    report = evaluate(libft, SUBJECTS["libft"], only={"prototypes"})
    assert not [t for t in _titulos(report) if "Protótipo" in t]
    [falta] = [u for u in report.unchecked if u.phase == "prototypes"]
    assert "nao_ha.h" in falta.why


def _makefile(libft: Path, de: str, para: str) -> None:
    makefile = libft / "Makefile"
    texto = makefile.read_text()
    assert de in texto
    makefile.write_text(texto.replace(de, para))


@pytest.mark.parametrize("de,para,extra", [
    ("clean:\n\trm -f $(OBJS)\n\nfclean: clean\n\trm -f $(NAME)\n",
     "clean fclean:\n\trm -f $(OBJS)\n"
     "\t$(if $(filter fclean,$@),rm -f $(NAME))\n", {}),
    ("re: fclean all\n", "RE = re\n$(RE): fclean all\n", {}),
    ("re: fclean all\n", "include regras.mk\n",
     {"regras.mk": "re: fclean all\n"}),
])
def test_as_regras_do_makefile_sao_as_que_o_make_ve(tmp_path, de, para, extra):
    libft = _escreve(_fake_libft(tmp_path / "libft"), extra)
    _makefile(libft, de, para)
    report = evaluate(libft, SUBJECTS["libft"], only={"clean"})
    assert _titulos(report) == []


def test_uma_regra_so_no_phony_continua_em_falta(tmp_path):
    libft = _fake_libft(tmp_path / "libft")
    _makefile(libft, "re: fclean all\n", "")
    report = evaluate(libft, SUBJECTS["libft"], only={"build"})
    assert _titulos(report) == ["Regras em falta no Makefile: re"]


REGRAS = "install run debug clean lint"


def _call_me(raiz: Path, makefile: str, **mais: str) -> Path:
    return _escreve(raiz, {
        "Makefile": makefile, "README.md": README, ".gitignore": "x\n",
        "pyproject.toml": '[project]\nname = "x"\n',
        "src/__main__.py": '"""Nothing."""\n', **mais})


def test_duas_regras_na_mesma_linha_num_projeto_python(tmp_path):
    raiz = _call_me(tmp_path, "install run debug clean:\n\t@:\n\n"
                              "lint lint-strict:\n\tflake8 .\n")
    report = evaluate(raiz, SUBJECTS["call_me_maybe"], only={"project"})
    assert _titulos(report) == []
    assert not [f for f in report.findings if "não correu" in f.title]


def test_uma_regra_que_nao_existe_num_projeto_python(tmp_path):
    raiz = _call_me(tmp_path, "install run debug clean:\n\t@:\n")
    report = evaluate(raiz, SUBJECTS["call_me_maybe"], only={"project"})
    assert _titulos(report) == ["O Makefile não tem: lint"]


@pytest.mark.parametrize("makefile", [
    f"X := $(shell touch CORREU)\n{REGRAS}:\n\t@:\n",
    f"X != touch CORREU\n{REGRAS}:\n\t@:\n",
    f"$(call shell,touch CORREU)\n{REGRAS}:\n\t@:\n",
    f"include r.mk\nr.mk:\n\ttouch CORREU r.mk\n{REGRAS}:\n\t@:\n",
    f"Makefile: x\n\ttouch CORREU\nx:\n\ttouch CORREU\n{REGRAS}:\n\t@:\n",
    f"{REGRAS}:\n\t+touch CORREU\n",
    f"%:\n\t+touch CORREU\n{REGRAS}:\n\t@:\n",
    f".EXTRA_PREREQS = x\nx:\n\t+touch CORREU\n{REGRAS}:\n\t@:\n",
    f".ft42-probe: x\nx:\n\t+touch CORREU\n{REGRAS}:\n\t@:\n",
])
def test_perguntar_as_regras_nao_corre_nada_do_makefile(tmp_path, makefile):
    """The Makefile of a Python project is only read."""
    (tmp_path / "Makefile").write_text(makefile)
    alvos, _, _ = project.make_targets(tmp_path, corre=False)
    assert set(REGRAS.split()) <= alvos
    assert not (tmp_path / "CORREU").exists()


def test_uma_regra_que_so_se_sabe_a_correr_nao_chumba(tmp_path):
    raiz = _call_me(tmp_path, "install run debug clean:\n\t@:\n\n"
                              "$(foreach r,lint,$(eval $(r): ; flake8 .))\n")
    report = evaluate(raiz, SUBJECTS["call_me_maybe"], only={"project"})
    assert _titulos(report) == []
    assert any("lint" in u.what and "make -n" in u.fix
               for u in report.unchecked)


PY = {"Makefile": f"{REGRAS}:\n\t@:\n", "README.md": README,
      "mazegen/grid.py": '"""Grid."""\n'}
C = {"Makefile": "all:\n\t@:\n", "a.c": "int\tx;\n"}


@pytest.mark.parametrize("ficheiros,esperado", [
    ({**PY, "fly_in.py": ""}, "fly_in"),
    ({**PY, "pyproject.toml": '[project]\nname = "fly-in"\n'}, "fly_in"),
    ({**C, "Makefile": "NAME = codexion\nall:\n\t@:\n"}, "codexion"),
    ({**C, "Makefile": "NAME\t:= libft.a # x\nall:\n\t@:\n"}, "libft"),
    ({**C, "Makefile": "NAME = push_swap\nall:\n\t@:\n", "libft.h": "",
      "get_next_line.c": ""}, "push_swap"),
    ({**C, "Makefile": "push_swap: a.o\n"}, "push_swap"),
])
def test_reconhece_o_projeto_pelo_que_ele_diz(tmp_path, ficheiros, esperado):
    assert detect(_escreve(tmp_path, ficheiros), SUBJECTS).id == esperado


@pytest.mark.parametrize("ficheiros,talvez,nunca", [
    (PY, {"fly_in"}, {"push_swap", "codexion", "libft"}),
    (C, {"push_swap", "codexion", "libft"}, {"fly_in"}),
    ({**PY, "src/__main__.py": "", "pyproject.toml": ""},
     {"call_me_maybe", "rag_against_the_machine", "fly_in"}, {"push_swap"}),
    ({**C, "Makefile": "NAME = minishell\nall:\n\t@:\n"}, set(),
     {"push_swap", "codexion", "libft"}),
])
def test_em_duvida_nao_adivinha(tmp_path, capsys, ficheiros, talvez, nunca):
    _escreve(tmp_path, ficheiros)
    assert detect(tmp_path, SUBJECTS) is None
    ids = {s.id for s in candidates(tmp_path, SUBJECTS)}
    assert talvez <= ids and not nunca & ids
    assert main(["--no-color", "project", str(tmp_path)]) == 2
    erro = capsys.readouterr().err
    assert "--subject" in erro and all(i in erro for i in talvez)


#: A mypy that finds a type error anywhere but where the configuration is.
MYPY = ('#!/bin/sh\n[ "$1" = --version ] && exit 0\n'
        "[ -f pyproject.toml ] && exit 0\n"
        "echo 'x.py:1: error: Returning Any from function'\nexit 1\n")


def test_o_mypy_corre_na_raiz_como_o_make_lint(tmp_path, monkeypatch):
    fingido = _escreve(tmp_path / "fingido", {"bin/mypy": MYPY,
                                              "bin/flake8": "#!/bin/sh\n"})
    for f in (fingido / "bin").iterdir():
        f.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fingido / 'bin'}:{os.environ['PATH']}")
    raiz = _call_me(tmp_path / "x", f"{REGRAS}:\n\t@:\n", **{
        "pyproject.toml": '[project]\nname = "x"\n\n[tool.mypy]\n'
                          "explicit_package_bases = true\n",
        "src/count.py": '"""Count."""\n\n\ndef total(text: str) -> int:\n'
                        '    """Count."""\n    return len(text)\n',
        "src/__main__.py": '"""Main."""\n\nfrom src.count import total\n\n\n'
                           'def main() -> int:\n    """Main."""\n'
                           '    return total("a")\n'})
    report = evaluate(raiz, SUBJECTS["call_me_maybe"], only={"lint"})
    assert _titulos(report) == []
    assert report.outcome is Outcome.CLEAN


def _diz(frase: str) -> str:
    """A `mypy` or `flake8` that always finds one thing."""
    return f"print('x.py:1: {frase}')\nraise SystemExit(1)\n"


def _so_estes(monkeypatch, *pastas: Path) -> None:
    """Only the tools of `pastas`: this machine's may be anywhere."""
    procura = shutil.which

    def which(nome, *resto, **mais):
        if nome in ("mypy", "flake8"):
            return procura(nome, path=os.pathsep.join(map(str, pastas)))
        return procura(nome, *resto, **mais)

    monkeypatch.setattr(shutil, "which", which)


def test_corre_o_mypy_do_venv_ativo_e_nao_o_do_ft42(tmp_path, monkeypatch):
    """The one `make lint` runs: only it sees the project's packages."""
    venv = tmp_path / "venv"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)],
                   check=True)
    site_packages, = venv.glob("lib/python*/site-packages")
    _escreve(site_packages, {
        "mypy/__main__.py": "import so_no_venv\n" + _diz("do venv"),
        "so_no_venv.py": "", "mypy/__init__.py": ""})
    _escreve(venv, {"bin/mypy": f"#!{venv}/bin/python3\n"})
    (venv / "bin" / "mypy").chmod(0o755)
    monkeypatch.syspath_prepend(_escreve(tmp_path / "outro", {
        "mypy/__init__.py": "", "mypy/__main__.py": _diz("do ft42")}))
    _so_estes(monkeypatch, venv / "bin")
    raiz = _call_me(tmp_path / "x", f"{REGRAS}:\n\t@:\n")
    report = evaluate(raiz, SUBJECTS["call_me_maybe"], only={"lint"})
    assert ["do venv" in f.evidence for f in report.findings] == [True]


@pytest.mark.skipif(sys.prefix != sys.base_prefix,
                    reason="a venv does not see what --user installed")
def test_corre_o_flake8_instalado_com_user(tmp_path, monkeypatch):
    """`pip install --user`, with `~/.local/bin` out of the `PATH`."""
    versao = "python{}.{}".format(*sys.version_info)
    pacotes = _escreve(tmp_path / "local" / "lib" / versao / "site-packages", {
        "flake8/__init__.py": "", "flake8/__main__.py": _diz("do user")})
    monkeypatch.setattr(site, "USER_BASE", str(tmp_path / "local"))
    monkeypatch.setattr(site, "USER_SITE", str(pacotes))
    monkeypatch.syspath_prepend(pacotes)
    _so_estes(monkeypatch)
    raiz = _call_me(tmp_path / "x", f"{REGRAS}:\n\t@:\n")
    report = evaluate(raiz, SUBJECTS["call_me_maybe"], only={"lint"})
    assert ["do user" in f.evidence for f in report.findings] == [True]


@pytest.mark.parametrize("fases", [{"lint"}, None])
@pytest.mark.parametrize("na_raiz,corridas", [
    ({}, [f"ex{n}" for n in range(7)]), ({"main.py": "import os\n"}, ["x"]),
])
def test_o_lint_de_um_projeto_de_modulos(tmp_path, monkeypatch, fases,
                                         na_raiz, corridas):
    """Once in each exercise's folder, or once at the root that has them all;
    also without the syntax phase, that is the first to read the files."""
    contrato = SUBJECTS["data_quest"]
    raiz = _escreve(tmp_path / "x", {**na_raiz, **{
        f: "import os\n" for e in contrato.python.exercicios
        for f in e.caminhos}})
    _escreve(tmp_path, {"bin/flake8": "#!/bin/sh\necho \"$(basename $PWD): "
                                      "F401\"\nexit 1\n"})
    (tmp_path / "bin" / "flake8").chmod(0o755)
    _so_estes(monkeypatch, tmp_path / "bin")
    report = evaluate(raiz, contrato, only=fases)
    achado, = (f for f in report.findings if "`flake8`" in f.title)
    assert achado.evidence.splitlines() == [f"{p}: F401" for p in corridas]


def test_o_mypy_de_um_exercicio_ve_os_outros(tmp_path, monkeypatch):
    """`from ex0 import …` in `ex1/` is right, and was reported as missing."""
    contrato = SUBJECTS["datadeck"]
    raiz = _escreve(tmp_path / "x", {
        f: "" for e in contrato.python.exercicios for f in e.caminhos})
    _escreve(tmp_path, {
        "bin/flake8": "#!/bin/sh\n",
        "bin/mypy": '#!/bin/sh\n[ -d "$MYPYPATH/ex0" ] && exit 0\n'
                    "echo 'x.py:1: error: import-not-found'\nexit 1\n"})
    for f in (tmp_path / "bin").iterdir():
        f.chmod(0o755)
    _so_estes(monkeypatch, tmp_path / "bin")
    assert _titulos(evaluate(raiz, contrato, only={"lint"})) == []


def test_os_exemplos_correm_na_pasta_do_exercicio(tmp_path):
    """With `bwrap` they ran in the root, did not find the file, and nobody
    said so."""
    contrato = SUBJECTS["garden_guardian"]
    certo = "import {}\nfrom ex0.tools import nada\nnada()\n"
    for e in contrato.python.exercicios:
        for f in e.caminhos:
            _escreve(tmp_path, {f: certo.format("tools"),
                                str(Path(f).parent / "tools.py"):
                                "def nada() -> None:\n    pass\n"})
    assert _titulos(evaluate(tmp_path, contrato, only={"syntax", "examples"})) \
        == []
    _escreve(tmp_path, {"ex2/ft_different_errors.py": "print(1 / 0)\n"})
    titulo, = _titulos(
        evaluate(tmp_path, contrato, only={"syntax", "examples"}))
    assert "ex2" in titulo and "ZeroDivisionError" in titulo


@pytest.mark.parametrize("opcao", ["--symlinks", "--copies"])
def test_o_python_de_um_venv_arranca_isolado(tmp_path, opcao):
    venv = tmp_path / "venv"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", opcao,
                    str(venv)], check=True)
    with pyprojeto._python_da_caixa(venv) as (python, pastas):
        r = runner.run([python, "-c", "import sys, json; print(sys.prefix)"],
                       cwd=tmp_path, jaula=tmp_path, so_leitura=pastas)
    assert r.ok and Path(r.stdout.strip()).name == "venv"


@pytest.mark.skipif(shutil.which("mypy") is None, reason="sem mypy")
@pytest.mark.parametrize("devolve,falha", [("len(text)", False),
                                           ("text", True)])
def test_um_src_sem_init_so_chumba_com_um_erro_a_serio(tmp_path, devolve,
                                                       falha):
    raiz = _call_me(tmp_path, f"{REGRAS}:\n\t@:\n", **{
        "src/count.py": '"""Count."""\n\n\ndef total(text: str) -> int:\n'
                        f'    """Count."""\n    return {devolve}\n',
        "src/__main__.py": '"""Main."""\n\nfrom src.count import total\n\n'
                           'print(total("a"))\n'})
    report = evaluate(raiz, SUBJECTS["call_me_maybe"], only={"lint"})
    assert bool([t for t in _titulos(report) if "mypy" in t]) is falha


def _compose(raiz: Path, ports: str) -> Path:
    compose = raiz / "srcs" / "docker-compose.yml"
    texto = compose.read_text()
    antes, _, resto = texto.partition("    ports:")
    linhas = resto.split("\n")
    fim = next(i for i, linha in enumerate(linhas[1:], 1)
               if not linha.startswith("      "))
    compose.write_text(antes + "    ports:\n" + ports
                       + "\n".join(linhas[fim:]))
    return raiz


@pytest.mark.parametrize("ports,chumba", [
    ("      - target: 443\n        published: 443\n", False),
    ('      - target: 443\n        published: "443"\n        protocol: tcp\n'
     "        mode: host\n", False),
    ('      - "0.0.0.0:443:443/tcp"\n', False),
    ('      - "[::]:443:443"\n', False),
    ("      - target: 443\n        published: 8443\n", True),
    ("      - target: 80\n        published: 443\n", True),
    ("      - target: 443\n        published: 443\n        protocol: udp\n",
     True),
    ('      - "443"\n', True),
])
def test_as_portas_do_nginx_nas_duas_formas(tmp_path, ports, chumba):
    raiz = _compose(_inception(tmp_path), ports)
    report = evaluate(raiz, SUBJECTS["inception"], only={"compose"})
    assert bool([t for t in _titulos(report) if "443" in t]) is chumba, \
        _titulos(report)


def test_uma_porta_numa_variavel_nao_se_sabe(tmp_path):
    raiz = _compose(_inception(tmp_path), '      - "${PORTA:-443}:443"\n')
    report = evaluate(raiz, SUBJECTS["inception"], only={"compose"})
    assert _titulos(report) == []
    assert any("${PORTA:-443}:443" in u.what for u in report.unchecked)


@pytest.mark.parametrize("linha,chumba", [
    ("DB_PASS=`cat /run/secrets/db_password`", False),
    ('DB_PASS="`cat /run/secrets/db_password`"', False),
    ('DB_PASS="$(cat /run/secrets/db_password)"', False),
    ("DB_PASS=hunter2", True),
    ("DB_PASS='hunter2'", True),
])
def test_uma_password_lida_por_crases_nao_esta_no_repositorio(
        tmp_path, linha, chumba):
    raiz = _escreve(_inception(tmp_path), {
        "srcs/requirements/mariadb/tools/x.sh": f"#!/bin/sh\n{linha}\n"})
    report = evaluate(raiz, SUBJECTS["inception"], only={"credentials"})
    assert bool(_titulos(report)) is chumba


# ===========================================================================
#  A delivery that does nothing never gets a yes
# ===========================================================================

OCAS = ("a_maze_ing", "born2beroot", "call_me_maybe", "code_cultivation",
        "code_nexus", "code_nexus_abstract", "cosmic_data", "data_archivist",
        "datadeck", "fly_in", "funcmage", "garden_guardian",
        "pacman", "rag_against_the_machine", "the_matrix")


def _oca(raiz: Path, subject) -> Path:
    """The emptiest delivery that meets the rules of form."""
    ficheiros = {f: 'print("ola")\n' if f.endswith(".py") else ""
                 for f in subject.required_files}
    if subject.python is not None and subject.python.makefile:
        ficheiros |= {
            "Makefile": " ".join(subject.python.makefile) + ":\n\t@:\n",
            "README.md": README, ".gitignore": "__pycache__/\n",
            "nada.py": 'print("ola")\n'}
    return _escreve(raiz, ficheiros)


@pytest.mark.parametrize("ident", OCAS)
def test_uma_entrega_vazia_nunca_recebe_um_sim(tmp_path, capsys, ident):
    raiz = _oca(tmp_path / "x", SUBJECTS[ident])
    codigo, dados = _json(capsys, raiz, "--subject", ident, "--skip", "lint")
    assert codigo == 3, dados["findings"]
    assert dados["exit_code"] == 3
    assert dados["outcome"] == "unknown" and dados["ok"] is False
    assert dados["cases"]["passed"] == 0
    assert dados["unchecked"][0]["what"]


def test_uma_entrega_vazia_chumba_onde_se_compara(tmp_path, capsys):
    raiz = _oca(tmp_path / "x", SUBJECTS["data_quest"])
    codigo, dados = _json(capsys, raiz, "--subject", "data_quest", "--skip",
                          "lint")
    assert codigo == 1
    assert dados["cases"] | {"passed": 0, "total": 5} == dados["cases"]


def test_o_ecra_diz_o_que_ficou_por_verificar(tmp_path, capsys):
    raiz = _oca(tmp_path / "x", SUBJECTS["code_cultivation"])
    main(["--no-color", "--lang", "pt", "project", str(raiz), "--skip",
          "lint", "-v", "--no-notes"])
    out = capsys.readouterr().out
    assert "não consegui avaliar" in out
    assert "ficou por verificar" in out
    assert "correu sem" in out and "ex6" in out
    assert "✔ examples" not in out
    assert "casos passaram" not in out


# ===========================================================================
#  The three outcomes, and what stayed unchecked
# ===========================================================================


def test_sem_falhas_diz_o_que_falta_e_sai_com_zero(tmp_path, capsys):
    codigo, dados = _json(capsys, _inception(tmp_path))
    assert (codigo, dados["outcome"], dados["ok"]) == (0, "clean", True)
    assert "audit" in [u["phase"] for u in dados["unchecked"]]


def test_as_funcoes_em_falta_contam_como_casos(tmp_path):
    report = evaluate(_fake_libft(tmp_path / "libft"), SUBJECTS["libft"],
                      skip={"norm", "memory"})
    assert (report.passed_cases, report.total_cases) == (1, 34)
    assert report.outcome is Outcome.FAILS and report.exit_code == 1


def test_so_as_funcoes_nao_chumba_um_libft_sem_bonus(tmp_path):
    """Without the symbols phase, the bonus not done looked like a mistake."""
    report = evaluate(_fake_libft(tmp_path / "libft"), SUBJECTS["libft"],
                      only={"functions"})
    assert not [t for t in _titulos(report) if "ft_lst" in t]
    assert (report.passed_cases, report.total_cases) == (1, 34)


def test_uma_ferramenta_em_falta_aparece_por_verificar(
        tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(runner, "tool_available",
                        lambda nome: nome != "norminette")
    alvo = str(_fake_libft(tmp_path / "libft"))
    args = ["--no-color", "project", alvo, "--only", "norm", "--no-notes"]
    assert main([*args, "-v"]) == 3, "só se pediu a norma, e não se viu"
    out = capsys.readouterr().out
    assert "✔ norm" not in out and "– norm" in out
    assert "pipx install norminette" in out


def _corre(*fases, only=None, skip=frozenset()):
    eventos, report = [], Report("x")
    project.run_phases(
        tuple((nome, lambda _, r=r: r() if callable(r) else r, bloqueia)
              for nome, r, bloqueia in fases), {}, None, report,
        proof=frozenset({"prova"}), only=only, skip=skip,
        avisa=lambda *e: eventos.append(e))
    return report, {e[1]: e[2] for e in eventos if e[0] == "phase_end"}


def _rebenta():
    raise RuntimeError("x")


@pytest.mark.parametrize("prova,resultado", [
    (True, Outcome.CLEAN), (None, Outcome.UNKNOWN), (_rebenta, Outcome.UNKNOWN),
])
def test_o_veredito_depende_da_fase_que_prova(prova, resultado):
    report, fins = _corre(("a", True, True), ("prova", prova, False),
                          ("c", NOT_ASKED, False))
    assert report.outcome is resultado
    assert (fins["prova"] is True) is (resultado is Outcome.CLEAN)
    assert fins["c"] is NOT_ASKED
    assert [u.phase for u in report.unchecked] == (
        [] if prova is True else ["prova"])


def test_o_que_nao_se_pediu_e_o_que_nao_se_alcancou_ficam_na_lista():
    report, _ = _corre(("a", False, True), ("prova", True, False),
                       ("c", True, False), skip={"c"})
    assert report.outcome is Outcome.UNKNOWN
    assert [u.what for u in report.unchecked] == ["prova", "c"]


def test_uma_falha_do_proprio_teste_nao_e_um_sim_nem_do_aluno():
    report = Report("x")

    def fase(_):
        report.add(Finding(severity=Severity.LEAK, title="nossa",
                           fault=Fault.HARNESS))
        return True

    project.run_phases((("prova", fase, False),), {}, None, report,
                       proof=frozenset({"prova"}))
    assert (report.outcome, report.exit_code) == (Outcome.UNKNOWN, 3)


def test_ninguem_promete_o_que_a_moulinette_faria():
    raiz = Path(project.__file__).resolve().parents[1]
    promessas = ("moulinette aceitaria", "moulinette would accept",
                 "moulinette accepterait")
    for ficheiro in raiz.rglob("*"):
        if ficheiro.suffix in (".py", ".toml", ".md", ".sh"):
            texto = ficheiro.read_text(errors="replace").lower()
            assert not [p for p in promessas if p in texto], ficheiro
