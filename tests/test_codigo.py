"""What ft42's own code keeps to: who imports whom, the length of a function,
and the Norm in the solutions of C.

The two lists here only shrink. Whoever makes one of theirs shorter lowers its
number or takes it out; nobody adds one.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import os
import re
import shutil
import subprocess as sp
from pathlib import Path

import pytest

from ft42.core.trilhos import do_nome

FONTE = Path(__file__).resolve().parents[1] / "src" / "ft42"

MAXIMO = 100
"""Lines of a function, from the `def` to its last one."""

LONGAS = {
    "app.py _run": 292,
    "cli.py _main": 102,
    "core/composeprojeto.py fase_compose": 204,
    "core/jail.py _shell_commands": 126,
    "core/makeex.py MakeRunner._compare_step": 142,
    "core/project.py check_functions": 173,
    "core/project.py check_memory": 186,
    "core/project.py check_prototypes": 108,
    "core/project.py evaluate": 103,
    "core/pyprojeto.py fase_exemplos": 182,
    "core/pyprojeto.py fase_projeto": 108,
    "packs/projetos/push_swap/verificar.py _bench": 227,
    "packs/projetos/push_swap/verificar.py _bench.ver": 196,
    "packs/projetos/push_swap/verificar.py _checker": 134,
    "project_cli.py cmd_project": 131,
    "rendu.py _drill": 132,
}

FORA_DA_NORMA = {
    "exame/011-count_chars",
    "exame/013-remove_duplicates",
    "exame/015-repete_str",
    "exame/015-split_espacos",
    "exame/015-trim_novo",
    "exame/016-lista_para_array",
    "exame/018-conta_linhas",
    "exame/018-conta_palavras_fd",
    "exame/018-copia_ficheiro",
    "exame/018-le_ate_newline",
    "exame/018-primeira_linha",
    "exame/019-itoa_buf",
}


def _python():
    for ficheiro in sorted(FONTE.rglob("*.py")):
        relativo = ficheiro.relative_to(FONTE)
        if relativo.parts[0] != "vendor":
            yield relativo, ast.parse(ficheiro.read_text(encoding="utf-8"))


def _importa(arvore: ast.AST, dentro_de: tuple[str, ...]) -> set[str]:
    """What a module imports, by its full name, also inside its functions."""
    nomes = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            nomes |= {a.name for a in no.names}
        elif isinstance(no, ast.ImportFrom):
            base = dentro_de[:len(dentro_de) + 1 - no.level] if no.level else ()
            de = ".".join((*base, *filter(None, [no.module])))
            nomes |= {de, *(f"{de}.{a.name}" for a in no.names)}
    return nomes


def test_a_leitura_das_importacoes_ve_as_quatro_formas():
    arvore = ast.parse("import ft42.cli\nfrom .. import app\n"
                       "def f():\n    from ..ui.keys import Act\n"
                       "    from . import jail\n")
    assert _importa(arvore, ("ft42", "core")) == {
        "ft42.cli", "ft42", "ft42.app", "ft42.ui.keys", "ft42.ui.keys.Act",
        "ft42.core", "ft42.core.jail"}


#: The floors: a module imports from its own or from the ones below, also inside
#: a function. `core/` and `packs/` are the first; whoever is not here has none.
ANDARES = {
    "version": 1,
    "ui.comando": 2, "ui.keys": 2, "ui.nav": 2, "ui.paginate": 2,
    "ui.relatorio": 2, "ui.screen": 2, "ui.search": 2, "ui.tema": 2,
    "ui.terminal": 2,
    "contexto": 3, "correcao": 3, "prova": 3, "respostas": 3, "trabalho": 3,
    "ui.biblioteca": 4, "ui.caminho": 4, "ui.definicoes": 4, "ui.screens": 4,
    "ui.temas": 4,
    "app": 5, "cli": 5, "project_cli": 5, "rendu": 5,
}

#: Who still imports from above.
PARA_CIMA = {("ui.screens", "rendu")}


def _quem_importa_quem() -> dict[str, set[str]]:
    """Each module of ft42, by its name without `ft42.`, and those it uses."""
    nomes = {".".join(f.with_suffix("").parts):
             _importa(a, ("ft42", *f.parts[:-1]))
             for f, a in _python() if f.name != "__init__.py"}
    return {m: {de for de in nomes if f"ft42.{de}" in nomes[m]} for m in nomes}


def test_nenhum_modulo_importa_do_andar_de_cima():
    """`core/` is used without a terminal, by the tests, the tools and CI; and
    the pieces and the student, without a screen."""
    usa = _quem_importa_quem()
    andar = {m: 1 if m.startswith(("core.", "packs.")) else ANDARES.get(m)
             for m in usa}
    assert None not in andar.values(), "give it a floor"
    assert not ANDARES.keys() - usa.keys(), "no longer: take it out"
    sobem = {(m, de) for m in usa for de in usa[m] if andar[de] > andar[m]}
    assert not sobem - PARA_CIMA, "it imports from above"
    assert not PARA_CIMA - sobem, "no longer: take it out"


def test_o_aluno_nao_esta_num_ciclo():
    """Whoever changes the student does not have to open the screens."""
    usa = _quem_importa_quem()
    vistos, por_ver = set(), set(usa["contexto"])
    while por_ver:
        vistos |= por_ver
        por_ver = set().union(*(usa[m] for m in por_ver)) - vistos
    assert "respostas" in vistos and "contexto" not in vistos


#: What the screens still ask the command for: the session and the words of the
#: examshell. It only shrinks, and nothing about the training folder comes in:
#: that is `respostas.py`.
DO_COMANDO = {
    "CORRIGE", "CORRIGIA", "ENUNCIADO", "ESTADO", "MINUTOS_EXAME", "SAI",
    "SALTA", "completa", "da_sessao", "escreve_o_resultado", "nao_conta",
    "nao_se_salta", "para_voltar", "resolvidos", "sem_pistas"}


def _usa_de(arvore: ast.AST, modulo: str) -> set[str]:
    """The names taken from this module of ft42, by whatever name it has."""
    nomes, aqui = set(), set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.ImportFrom):
            if (no.module or "").split(".")[-1] == modulo:
                nomes |= {a.name for a in no.names}
            aqui |= {a.asname or a.name for a in no.names if a.name == modulo}
    return nomes | {no.attr for no in ast.walk(arvore)
                    if isinstance(no, ast.Attribute)
                    and isinstance(no.value, ast.Name) and no.value.id in aqui}


def test_os_ecras_nao_pedem_as_respostas_ao_comando():
    """The screens and `ft42 drill` write in the same training folder, and who
    knows how is neither of them."""
    arvore = ast.parse("from .. import rendu as r\nfrom ..rendu import prepara\n"
                       "r.em_subject(r.SAI)\n")
    assert _usa_de(arvore, "rendu") == {"prepara", "em_subject", "SAI"}
    usados = set().union(*(_usa_de(arvore, "rendu")
                           for ficheiro, arvore in _python()
                           if ficheiro.parts[0] == "ui"))
    assert not usados - DO_COMANDO, "it belongs in respostas.py"
    assert not DO_COMANDO - usados, "no longer: take it out"


def test_uma_resposta_corrige_se_num_so_sitio():
    """The two doors read, graded and recorded each on its own, and a rule
    changed in one was wrong in the other."""
    usos = set()

    def anda(no, onde):
        if isinstance(no, ast.FunctionDef):
            onde = f"{onde.split()[0]} {no.name}"
        if isinstance(no, ast.Attribute) and no.attr == "runner_for":
            usos.add((onde, "runner_for"))
        if isinstance(no, ast.Call):
            nome = getattr(no.func, "attr", getattr(no.func, "id", ""))
            #: `keys.check` looks at the keys, and grades nothing;
            #: `corretor.corrige` is the testers' `check`.
            if ast.unparse(no.func) == "corretor.corrige":
                usos.add((onde, "check"))
            elif nome in ("record", "le_resposta", "le_texto", "avalia") \
                    or nome == "check" and ast.unparse(no.func) != "keys.check":
                usos.add((onde, nome))
        for filho in ast.iter_child_nodes(no):
            anda(filho, onde)

    for ficheiro, arvore in _python():
        if ficheiro.parts[0] not in ("core", "packs"):
            anda(arvore, ficheiro.as_posix())
    assert usos == {
        ("correcao.py le", "le_resposta"),
        ("correcao.py avalia", "runner_for"),
        ("correcao.py avalia", "check"),
        ("correcao.py avalia", "record"),
        #: The doors call `corrige`, which also says it is the same answer.
        ("correcao.py corrige", "avalia"),
        #: The references of the packs, and not an answer.
        ("cli.py cmd_conteudo", "check"),
    }


def test_as_ferramentas_chamam_nomes_que_existem():
    """No test runs `tools/`: one called a function that had moved, and said
    that every exercise was wrong."""
    vistos, maus = 0, []
    for ficheiro in sorted((FONTE.parents[1] / "tools").rglob("*.py")):
        arvore = ast.parse(ficheiro.read_text(encoding="utf-8"))
        modulos = {}
        for no in ast.walk(arvore):
            if isinstance(no, ast.ImportFrom) \
                    and (no.module or "").split(".")[0] == "ft42":
                de = importlib.import_module(no.module)
                for n in no.names:
                    if not hasattr(de, n.name):
                        importlib.import_module(f"{no.module}.{n.name}")
                    modulos[n.asname or n.name] = getattr(de, n.name)
        for no in ast.walk(arvore):
            if isinstance(no, ast.Attribute) and isinstance(no.value, ast.Name) \
                    and inspect.ismodule(modulos.get(no.value.id)):
                vistos += 1
                if not hasattr(modulos[no.value.id], no.attr):
                    maus.append(f"{ficheiro.name}:{no.lineno} "
                                f"{no.value.id}.{no.attr}")
    assert vistos and not maus


def test_nenhuma_funcao_nova_passa_das_cem_linhas():
    compridas = {}

    def anda(no, onde, nomes=()):
        for filho in ast.iter_child_nodes(no):
            dentro = nomes
            if isinstance(filho, (ast.FunctionDef, ast.AsyncFunctionDef,
                                  ast.ClassDef)):
                dentro = (*nomes, filho.name)
                linhas = filho.end_lineno - filho.lineno + 1
                if not isinstance(filho, ast.ClassDef) and linhas > MAXIMO:
                    compridas[f"{onde.as_posix()} {'.'.join(dentro)}"] = linhas
            anda(filho, onde, dentro)

    for ficheiro, arvore in _python():
        anda(arvore, ficheiro)
    a_mais = {f: n for f, n in compridas.items() if n > LONGAS.get(f, 0)}
    assert not a_mais, "split it, do not add it to the list"
    assert not LONGAS.keys() - compridas.keys(), "no longer: take it out"


def _precisa_da_norminette() -> None:
    """Without it there is nothing to see here, except in CI: there it is
    installed, and a skip would be the check gone without a word."""
    if shutil.which("norminette") is None:
        assert not os.environ.get("CI"), "norminette is missing in CI"
        pytest.skip("precisa da norminette")


def test_no_ci_a_norma_nao_se_salta(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda nome: None)
    monkeypatch.setenv("CI", "true")
    with pytest.raises(AssertionError):
        _precisa_da_norminette()
    monkeypatch.delenv("CI")
    with pytest.raises(pytest.skip.Exception):
        _precisa_da_norminette()


def test_as_solucoes_de_c_passam_a_norma(tmp_path):
    """Rank 01's and the ones written from now on. The 02's came as they are,
    and the others are of exams that are no longer in C."""
    _precisa_da_norminette()
    por_ficheiro = {}
    for n, e in enumerate(do_nome("exame").carrega()):
        if re.match(r"exame/0[2-6]|exame-py/", e.id):
            continue
        #: No header is asked for: it has a login, and an exam has none.
        ficheiro = tmp_path / f"n{n}_{e.filename}"
        ficheiro.write_text(e.solution, encoding="utf-8")
        por_ficheiro[ficheiro.name] = e.id
    r = sp.run(["norminette", str(tmp_path)], capture_output=True, text=True,
               timeout=60)
    vistos, maus, actual = set(), {}, ""
    for linha in r.stdout.splitlines():
        if m := re.match(r"(?:.*/)?(\S+): (?:OK|Error)!$", linha):
            actual = por_ficheiro[m[1]]
            vistos.add(actual)
        elif (m := re.match(r"Error: (\w+)", linha)) \
                and m[1] != "INVALID_HEADER":
            maus.setdefault(actual, []).append(linha)
    assert vistos == set(por_ficheiro.values()), r.stdout[-500:] + r.stderr
    novos = {e: porque for e, porque in maus.items() if e not in FORA_DA_NORMA}
    assert not novos, novos
    assert not FORA_DA_NORMA - maus.keys(), "no longer: take it out"
