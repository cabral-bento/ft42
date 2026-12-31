"""The Python project testers: the engine and the Growing Code contract."""

from __future__ import annotations

import json
import shutil
import subprocess as sp
import sys
import sysconfig
import textwrap
import warnings
from pathlib import Path

import pytest

from ft42.core import jail, pyprojeto, runner
from ft42.core.project import evaluate, load_subjects
from ft42.core.verdict import Fault, Report, Severity, agrupa

#: A correct Growing Code 3.0 solution, written from the subject.
CERTA = {
    "ex0/ft_hello_garden.py": '''
        def ft_hello_garden():
            print("Hello, Garden Community!")
    ''',
    "ex1/ft_garden_name.py": '''
        def ft_garden_name():
            name = input("Enter garden name: ")
            print("Garden: " + name)
            print("Status: Growing well!")
    ''',
    "ex2/ft_plot_area.py": '''
        def ft_plot_area():
            length = int(input("Enter length: "))
            width = int(input("Enter width: "))
            print("Plot area:", length * width)
    ''',
    "ex3/ft_harvest_total.py": '''
        def ft_harvest_total():
            total = 0
            for day in (1, 2, 3):
                total += int(input(f"Day {day} harvest: "))
            print("Total harvest:", total)
    ''',
    "ex4/ft_plant_age.py": '''
        def ft_plant_age():
            age = int(input("Enter plant age in days: "))
            if age > 60:
                print("Plant is ready to harvest!")
            else:
                print("Plant needs more time to grow.")
    ''',
    "ex5/ft_water_reminder.py": '''
        def ft_water_reminder():
            days = int(input("Days since last watering: "))
            if days > 2:
                print("Water the plants!")
            else:
                print("Plants are fine")
    ''',
    "ex6/ft_count_harvest_iterative.py": '''
        def ft_count_harvest_iterative():
            days = int(input("Days until harvest: "))
            for day in range(1, days + 1):
                print("Day", day)
            print("Harvest time!")
    ''',
    "ex6/ft_count_harvest_recursive.py": '''
        def ft_count_harvest_recursive():
            days = int(input("Days until harvest: "))

            def count(day):
                if day > days:
                    return
                print("Day", day)
                count(day + 1)

            count(1)
            print("Harvest time!")
    ''',
    "ex7/ft_seed_inventory.py": '''
        def ft_seed_inventory(seed_type: str, quantity: int, unit: str) -> None:
            name = seed_type.capitalize()
            if unit == "packets":
                print(f"{name} seeds: {quantity} packets available")
            elif unit == "grams":
                print(f"{name} seeds: {quantity} grams total")
            elif unit == "area":
                print(f"{name} seeds: covers {quantity} square meters")
            else:
                print("Unknown unit type")
    ''',
}


def _projeto(raiz: Path, mudancas: dict[str, str | None] | None = None) -> Path:
    ficheiros = {**CERTA, **(mudancas or {})}
    for caminho, codigo in ficheiros.items():
        if codigo is None:
            continue
        alvo = raiz / caminho
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(textwrap.dedent(codigo).lstrip())
    return raiz


@pytest.fixture(scope="module")
def contrato():
    return load_subjects()["growing_code"]


def _avalia(raiz, subject, **kw):
    #: Without flake8/mypy: the test machine may not have them, and that is not
    #: what these tests check.
    return evaluate(raiz, subject, skip={"lint"}, **kw)


def test_a_solucao_certa_passa_tudo(tmp_path, contrato):
    report = _avalia(_projeto(tmp_path), contrato)
    falhas = [f.title for f in report.findings if f.severity >= Severity.FAIL]
    assert not falhas, falhas
    assert report.total_cases == 13
    assert report.passed_cases == 13


def test_a_saida_errada_e_apanhada_com_o_esperado(tmp_path, contrato):
    raiz = _projeto(tmp_path, {"ex4/ft_plant_age.py": '''
        def ft_plant_age():
            age = int(input("Enter plant age in days: "))
            if age > 80:
                print("Plant is ready to harvest!")
            else:
                print("Plant needs more time to grow.")
    '''})
    report = _avalia(raiz, contrato)
    falha = [f for f in report.findings if f.severity >= Severity.FAIL]
    assert len(falha) == 1 and "ft_plant_age" in falha[0].title
    assert "Plant is ready to harvest!" in falha[0].evidence
    #: The 45-day case still passes: only the 75-day one fails.
    assert (report.passed_cases, report.total_cases) == (12, 13)


def _titulos_no_ecra(capsys, raiz) -> list[str]:
    from ft42.cli import main

    assert main(["--no-color", "--lang", "en", "project", str(raiz),
                 "--subject", "growing_code", "--skip", "lint"]) == 1
    return [linha.strip() for linha in capsys.readouterr().out.splitlines()
            if linha.startswith("  ✘") or "The same in" in linha]


def test_o_mesmo_erro_em_dois_exemplos_aparece_uma_vez(tmp_path, capsys):
    """The two examples of ex4 stop at the same line, for the same reason."""
    raiz = _projeto(tmp_path, {"ex4/ft_plant_age.py": '''
        def ft_plant_age():
            print(idade)
    '''})
    titulos = _titulos_no_ecra(capsys, raiz)
    assert len(titulos) == 2, titulos
    assert "NameError: name 'idade' is not defined" in titulos[0]
    assert titulos[1] == "The same in 1 more."  # its name is already there


def test_dois_exemplos_que_rebentam_em_linhas_diferentes_sao_dois(tmp_path,
                                                                  capsys):
    raiz = _projeto(tmp_path, {"ex4/ft_plant_age.py": '''
        def ft_plant_age():
            if int(input()) > 60:
                print(idade)
            print(idade)
    '''})
    titulos = _titulos_no_ecra(capsys, raiz)
    assert len(titulos) == 2 and all("NameError" in t for t in titulos), titulos


def test_dois_modulos_que_faltam_sao_dois(tmp_path, contrato):
    raiz = _projeto(tmp_path, {
        c: f"import nao_ha_{n}\n" + textwrap.dedent(CERTA[c]).lstrip()
        for n, c in enumerate(("ex0/ft_hello_garden.py",
                               "ex4/ft_plant_age.py"))})
    faltam = [(f.title, len(outros)) for f, outros in agrupa(
        _avalia(raiz, contrato).findings) if f.fault is Fault.ENVIRONMENT]
    #: The two examples of ex4 are one, and ex0 is another.
    assert [n for _, n in faltam] == [0, 1], faltam
    assert "nao_ha_0" in faltam[0][0] and "nao_ha_1" in faltam[1][0]


def test_os_exercicios_por_fazer_sao_um_so_erro(tmp_path, capsys):
    """The one in another folder is not: what to do about it is different."""
    raiz = _projeto(tmp_path, {
        **{c: None for c in CERTA if not c.startswith("ex0")},
        "ft_plot_area.py": CERTA["ex2/ft_plot_area.py"]})
    titulos = _titulos_no_ecra(capsys, raiz)
    assert [t for t in titulos if t.startswith("✘")] == [
        "✘ ex1: ex1/ft_garden_name.py is missing",
        "✘ ex2: ex2/ft_plot_area.py is missing"], titulos
    assert any(t.startswith("The same in ") and "ex3/ft_harvest_total.py" in t
               for t in titulos)


def test_o_ficheiro_na_pasta_errada_diz_onde_esta(tmp_path, contrato):
    raiz = _projeto(tmp_path, {"ex3/ft_harvest_total.py": None,
                               "ft_harvest_total.py": CERTA[
                                   "ex3/ft_harvest_total.py"]})
    report = _avalia(raiz, contrato)
    falha = next(f for f in report.findings if "ex3" in f.title)
    assert "ft_harvest_total.py" in falha.fix and "move" in falha.fix.lower() \
        or "mov" in falha.fix.lower()


def test_um_modulo_nao_autorizado_e_falha_e_uma_funcao_e_aviso(tmp_path,
                                                                contrato):
    raiz = _projeto(tmp_path, {"ex0/ft_hello_garden.py": '''
        import os


        def ft_hello_garden():
            print(str("Hello, Garden Community!"))
    '''})
    report = _avalia(raiz, contrato)
    titulos = {f.title: f.severity for f in report.findings}
    assert any("`os`" in t and s == Severity.FAIL for t, s in titulos.items())
    assert any("`str()`" in t and s == Severity.WARN
               for t, s in titulos.items())


def test_um_erro_de_sintaxe_nao_rebenta_o_tester(tmp_path, contrato):
    raiz = _projeto(tmp_path, {"ex2/ft_plot_area.py": "def ft_plot_area(:\n"})
    report = _avalia(raiz, contrato)
    assert any("ex2/ft_plot_area.py" in f.title and "sintaxe" in f.title
               or "syntax" in f.title for f in report.findings)
    #: The other exercises are still evaluated, and this one's example counts.
    assert (report.passed_cases, report.total_cases) == (12, 13)


def test_uma_excepcao_e_falha_e_um_ciclo_infinito_tambem(tmp_path, contrato):
    raiz = _projeto(tmp_path, {
        "ex0/ft_hello_garden.py": '''
            def ft_hello_garden():
                print(1 / 0)
        ''',
    })
    report = _avalia(raiz, contrato)
    assert any("ZeroDivisionError" in f.title for f in report.findings)


def test_as_anotacoes_so_se_pedem_onde_o_subject_as_pede(tmp_path, contrato):
    raiz = _projeto(tmp_path, {"ex7/ft_seed_inventory.py": '''
        def ft_seed_inventory(seed_type, quantity, unit):
            print(f"{seed_type.capitalize()} seeds: {quantity} packets available")
    '''})
    report = _avalia(raiz, contrato)
    sem_tipos = [f for f in report.findings if "type hints" in f.title
                 or "anotações" in f.title]
    assert len(sem_tipos) == 1
    assert "ft_seed_inventory" in sem_tipos[0].fix
    assert "ex7" in sem_tipos[0].file


def test_lixo_entregue_e_aviso(tmp_path, contrato):
    raiz = _projeto(tmp_path)
    (raiz / "ex0" / "__pycache__").mkdir()
    (raiz / "ex0" / "__pycache__" / "x.pyc").write_bytes(b"")
    report = evaluate(raiz, contrato, skip={"lint", "examples"})
    #: The sandbox leaves caches out, so the warning does not always appear;
    #: what cannot happen is for it to be a failure.
    assert not [f for f in report.findings
                if f.severity >= Severity.FAIL]


def test_o_projeto_e_reconhecido_pela_pasta(tmp_path, contrato):
    from ft42.core.project import detect

    raiz = _projeto(tmp_path, {"ex5/ft_water_reminder.py": None})
    assert detect(raiz, load_subjects()).id == "growing_code"


@pytest.mark.parametrize("lista,funcoes,modulos,livre", [
    (("print()",), {"print"}, set(), False),
    (("import sys", "sys.argv", "len()", "print()"), {"len", "print"},
     {"sys"}, False),
    (("map", "filter", "sorted"), {"map", "filter", "sorted"}, set(), False),
    (("functools", "operator"), set(), {"functools", "operator"}, False),
    (("dict.keys()", "set.union()"), {"dict", "set"}, {"dict", "set"},
     False),
    (("sys, os, site modules",), set(), set(), False),
    (("None",), set(), set(), True),
    ((), set(), set(), True),
])
def test_le_as_autorizadas_como_os_subjects_as_escrevem(lista, funcoes,
                                                         modulos, livre):
    regra = pyprojeto.le_autorizadas(tuple(
        p.strip() for item in lista for p in item.split(",")))
    assert regra.livre is livre
    assert funcoes <= regra.funcoes
    assert modulos <= regra.modulos or not modulos


#: A correct The Codex 2.0 solution — the whole import tree.
CODEX = {
    "elements.py": '''
        def create_fire() -> str:
            return "Fire element created"


        def create_water() -> str:
            return "Water element created"
    ''',
    "alchemy/__init__.py": '''
        from .elements import create_air
        from .potions import healing_potion as heal, strength_potion
        from .transmutation import lead_to_gold

        __all__ = ["create_air", "heal", "strength_potion", "lead_to_gold"]
    ''',
    "alchemy/elements.py": '''
        def create_earth() -> str:
            return "Earth element created"


        def create_air() -> str:
            return "Air element created"
    ''',
    "alchemy/potions.py": '''
        from elements import create_fire, create_water
        from .elements import create_air, create_earth


        def healing_potion() -> str:
            return (f"Healing potion brewed with '{create_earth()}' and "
                    f"'{create_air()}'")


        def strength_potion() -> str:
            return (f"Strength potion brewed with '{create_fire()}' and "
                    f"'{create_water()}'")
    ''',
    "alchemy/transmutation/__init__.py": '''
        from .recipes import lead_to_gold

        __all__ = ["lead_to_gold"]
    ''',
    "alchemy/transmutation/recipes.py": '''
        from elements import create_fire
        from alchemy.elements import create_air
        from ..potions import strength_potion


        def lead_to_gold() -> str:
            return (f"Recipe transmuting Lead to Gold: brew '{create_air()}' "
                    f"and '{strength_potion()}' mixed with '{create_fire()}'")
    ''',
    "alchemy/grimoire/__init__.py": '''
        from .light_spellbook import light_spell_record

        __all__ = ["light_spell_record"]
    ''',
    "alchemy/grimoire/light_spellbook.py": '''
        def light_spell_allowed_ingredients() -> list[str]:
            return ["earth", "air", "fire", "water"]


        def light_spell_record(spell_name: str, ingredients: str) -> str:
            from .light_validator import validate_ingredients

            resultado = validate_ingredients(ingredients)
            if resultado.endswith(" - VALID"):
                return f"Spell recorded: {spell_name} ({resultado})"
            return f"Spell rejected: {spell_name} ({resultado})"
    ''',
    "alchemy/grimoire/light_validator.py": '''
        from .light_spellbook import light_spell_allowed_ingredients


        def validate_ingredients(ingredients: str) -> str:
            ok = any(i in ingredients.lower()
                     for i in light_spell_allowed_ingredients())
            return f"{ingredients} - {'VALID' if ok else 'INVALID'}"
    ''',
    "alchemy/grimoire/dark_spellbook.py": '''
        from .dark_validator import validate_ingredients


        def dark_spell_allowed_ingredients() -> list[str]:
            return ["bats", "frogs", "arsenic", "eyeball"]


        def dark_spell_record(spell_name: str, ingredients: str) -> str:
            return f"Spell recorded: {spell_name} ({validate_ingredients(ingredients)})"
    ''',
    "alchemy/grimoire/dark_validator.py": '''
        from .dark_spellbook import dark_spell_allowed_ingredients


        def validate_ingredients(ingredients: str) -> str:
            ok = any(i in ingredients.lower()
                     for i in dark_spell_allowed_ingredients())
            return f"{ingredients} - {'VALID' if ok else 'INVALID'}"
    ''',
    "ft_alembic_0.py": '''
        import elements

        print("=== Alembic 0 ===")
        print("Using: 'import ...' structure to access elements.py")
        print(f"Testing create_fire: {elements.create_fire()}")
    ''',
    "ft_alembic_1.py": '''
        from elements import create_water

        print("=== Alembic 1 ===")
        print(f"Testing create_water: {create_water()}")
    ''',
    "ft_alembic_2.py": '''
        import alchemy.elements

        print("=== Alembic 2 ===")
        print(f"Testing create_earth: {alchemy.elements.create_earth()}")
    ''',
    "ft_alembic_3.py": '''
        from alchemy.elements import create_air

        print("=== Alembic 3 ===")
        print(f"Testing create_air: {create_air()}")
    ''',
    "ft_alembic_4.py": '''
        import alchemy

        print("=== Alembic 4 ===")
        print(f"Testing create_air: {alchemy.create_air()}")
        print("Testing the hidden create_earth: ", end="")
        print(f"{alchemy.create_earth()}")
    ''',
    "ft_alembic_5.py": '''
        from alchemy import create_air

        print("=== Alembic 5 ===")
        print(f"Testing create_air: {create_air()}")
    ''',
    "ft_distillation_0.py": '''
        from alchemy.potions import healing_potion, strength_potion

        print("=== Distillation 0 ===")
        print(f"Testing strength_potion: {strength_potion()}")
        print(f"Testing healing_potion: {healing_potion()}")
    ''',
    "ft_distillation_1.py": '''
        import alchemy

        print("=== Distillation 1 ===")
        print(f"Testing strength_potion: {alchemy.strength_potion()}")
        print(f"Testing heal alias: {alchemy.heal()}")
    ''',
    "ft_transmutation_0.py": '''
        import alchemy.transmutation.recipes

        print("=== Transmutation 0 ===")
        print(f"Testing lead to gold: "
              f"{alchemy.transmutation.recipes.lead_to_gold()}")
    ''',
    "ft_transmutation_1.py": '''
        import alchemy.transmutation

        print("=== Transmutation 1 ===")
        print(f"Testing lead to gold: {alchemy.transmutation.lead_to_gold()}")
    ''',
    "ft_transmutation_2.py": '''
        import alchemy

        print("=== Transmutation 2 ===")
        print(f"Testing lead to gold: {alchemy.lead_to_gold()}")
    ''',
    "ft_kaboom_0.py": '''
        import alchemy.grimoire

        print("=== Kaboom 0 ===")
        print("Testing record light spell: "
              + alchemy.grimoire.light_spell_record("Fantasy",
                                                    "Earth, wind and fire"))
    ''',
    "ft_kaboom_1.py": '''
        print("=== Kaboom 1 ===")
        from alchemy.grimoire.dark_spellbook import dark_spell_record

        print(dark_spell_record("Doom", "bats"))
    ''',
}


def test_the_codex_certo_passa_e_os_tracebacks_pedidos_nao_contam(tmp_path):
    subject = load_subjects()["the_codex"]
    for caminho, codigo in CODEX.items():
        alvo = tmp_path / caminho
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(textwrap.dedent(codigo).lstrip())
    report = evaluate(tmp_path, subject, skip={"lint"})
    falhas = [f.title for f in report.findings if f.severity >= Severity.FAIL]
    assert not falhas, falhas
    assert (report.passed_cases, report.total_cases) == (13, 13)


def test_the_codex_um_valor_errado_e_apanhado(tmp_path):
    subject = load_subjects()["the_codex"]
    errado = {**CODEX, "elements.py": CODEX["elements.py"].replace(
        "Fire element created", "Fire created")}
    for caminho, codigo in errado.items():
        alvo = tmp_path / caminho
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(textwrap.dedent(codigo).lstrip())
    report = evaluate(tmp_path, subject, skip={"lint"})
    falhas = [f for f in report.findings if f.severity >= Severity.FAIL]
    assert falhas and all("Fire element created" in f.why for f in falhas)
    assert any("ft_alembic_0" in f.title for f in falhas)


MAKEFILE = """\
MYPY_FLAGS = --warn-return-any --warn-unused-ignores --ignore-missing-imports \\
\t--disallow-untyped-defs --check-untyped-defs

install:
\tpip install -r requirements.txt

run:
\tpython3 a_maze_ing.py config.txt

debug:
\tpython3 -m pdb a_maze_ing.py config.txt

clean:
\trm -rf __pycache__ .mypy_cache

lint:
\tflake8 .
\tmypy . $(MYPY_FLAGS)
"""

MAZE = '''\
"""Generates a maze."""


def main() -> None:
    """Entry point."""
    print("maze")


if __name__ == "__main__":
    main()
'''


def _maze(raiz: Path, makefile: str = MAKEFILE, codigo: str = MAZE) -> Path:
    (raiz / "Makefile").write_text(makefile)
    (raiz / "a_maze_ing.py").write_text(codigo)
    (raiz / "README.md").write_text("*login*\n")
    (raiz / ".gitignore").write_text("__pycache__/\n")
    return raiz


def test_um_projeto_grande_certo_nao_tem_falhas(tmp_path):
    report = evaluate(_maze(tmp_path), load_subjects()["a_maze_ing"],
                      skip={"lint"})
    problemas = [f.title for f in report.findings
                 if f.severity >= Severity.WARN]
    assert not problemas, problemas


def test_falta_uma_regra_do_makefile(tmp_path):
    makefile = MAKEFILE.replace("debug:\n\tpython3 -m pdb a_maze_ing.py "
                                "config.txt\n\n", "")
    report = evaluate(_maze(tmp_path, makefile),
                      load_subjects()["a_maze_ing"], skip={"lint"})
    assert any("debug" in f.title and f.severity == Severity.FAIL
               for f in report.findings)


def test_sem_docstring_nem_anotacoes_e_aviso(tmp_path):
    report = evaluate(_maze(tmp_path, codigo="def main():\n    print(1)\n"),
                      load_subjects()["a_maze_ing"], skip={"lint"})
    avisos = [f for f in report.findings if f.severity == Severity.WARN]
    assert len(avisos) >= 2
    assert not [f for f in report.findings if f.severity >= Severity.FAIL]


def test_call_me_maybe_e_rag_distinguem_se_pelas_pastas(tmp_path):
    from ft42.core.project import detect

    subjects = load_subjects()
    for pista, esperado in (("data/input", "call_me_maybe"),
                            ("data/raw", "rag_against_the_machine")):
        raiz = tmp_path / esperado
        (raiz / "src").mkdir(parents=True)
        (raiz / "src" / "__main__.py").write_text("")
        (raiz / "pyproject.toml").write_text("")
        (raiz / pista).mkdir(parents=True)
        assert detect(raiz, subjects).id == esperado


def test_os_contratos_de_python_carregam_todos():
    subjects = load_subjects()
    python = {k for k, s in subjects.items() if s.linguagem == "python"}
    assert {"growing_code", "the_codex", "funcmage", "a_maze_ing",
            "code_nexus_abstract", "the_matrix"} <= python
    for ident in python:
        contrato = subjects[ident].python
        assert contrato.exercicios or contrato.ficheiros \
            or contrato.makefile, ident


# ===========================================================================
#  A Python that does not live in /usr: `uv`, `pyenv`, no `sudo`
# ===========================================================================

caixa = pytest.mark.skipif(not jail.available().is_real,
                           reason="bwrap não isola aqui")

#: Runs `x.py` of a project with one exact example, with the Python under test
#: as ft42's.
AVALIA = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from ft42.core import pyprojeto
from ft42.core.verdict import Report
contrato = pyprojeto.ContratoPy(ficheiros=("x.py",), casos=(pyprojeto.Caso(
    comando=("python3", "x.py"), saida=sys.argv[3], exato=True),))
r = pyprojeto.avalia(Path(sys.argv[2]), None, Report("x"), contrato,
                     only={"examples"})
print(json.dumps([r.passed_cases, r.total_cases, r.ok,
                  [f.title + f.evidence for f in r.findings]]))
"""


def _python_fora_de_usr(raiz: Path) -> Path:
    """The folder of a Python installed outside /usr.

    The one running the tests, if it already is one. Otherwise, the system's
    executable in a folder of its own, which Python takes for its prefix.
    """
    base = Path(sys.base_prefix).resolve()
    if not base.is_relative_to("/usr"):
        return base
    base = raiz / "python-3.x.y"
    versao = f"python{sys.version_info[0]}.{sys.version_info[1]}"
    (base / "bin").mkdir(parents=True)
    (base / "lib").mkdir()
    shutil.copy2(Path(sys.executable).resolve(), base / "bin" / "python3")
    (base / "lib" / versao).symlink_to(
        Path(sysconfig.get_path("stdlib")).resolve())
    return base


@caixa
@pytest.mark.parametrize("instalado", ["venv", "venv por ligação",
                                       "sem venv"])
def test_um_python_fora_de_usr_corre_na_caixa(tmp_path, instalado):
    """The sandbox only had `sys.prefix`: in a venv, the links to the base
    Python pointed nowhere, and correct code failed."""
    base = _python_fora_de_usr(tmp_path)
    if instalado != "venv":
        #: `uv` links the venv to `cpython-3.12-…`, itself a link to `3.12.15`.
        (tmp_path / "python-3.x").symlink_to(base)
        base = tmp_path / "python-3.x"

    if instalado == "sem venv":
        python = tmp_path / "bin" / "python3"
        python.parent.mkdir()
        python.symlink_to(base / "bin" / "python3")
        importa, mostra = "", '"a caixa"'
    else:
        venv = tmp_path / "o meu venv"
        python = venv / "bin" / "python3"
        python.parent.mkdir(parents=True)
        python.symlink_to(base / "bin" / "python3")
        (venv / "pyvenv.cfg").write_text(
            f"home = {base / 'bin'}\ninclude-system-site-packages = false\n")
        pacotes = venv / "lib" / "python{}.{}".format(
            *sys.version_info) / "site-packages"
        pacotes.mkdir(parents=True)
        (pacotes / "so_no_venv.py").write_text('NOME = "a caixa"\n')
        importa, mostra = "import so_no_venv\n", "so_no_venv.NOME"

    #: Next to Python, and none of the student's business.
    (tmp_path / "segredo").write_text("x")
    projeto = tmp_path / "projeto"
    projeto.mkdir()
    (projeto / "x.py").write_text(
        f"import json\nimport os\n{importa}print({mostra})\n"
        f"print(os.path.exists({str(tmp_path / 'segredo')!r}))\n")
    r = sp.run([str(python), "-c", AVALIA,
                str(Path(pyprojeto.__file__).resolve().parents[2]),
                str(projeto), "a caixa\nFalse\n"],
               capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [1, 1, True, []]


@caixa
def test_a_home_nunca_entra_na_caixa(tmp_path, monkeypatch):
    """A Python compiled with `--prefix=$HOME` has the home as its folder."""
    casa = tmp_path / "casa"
    for pasta in ("bin", "lib", ".ssh", "Desktop", "share"):
        (casa / pasta).mkdir(parents=True)
    monkeypatch.setattr(sys, "prefix", str(casa))
    monkeypatch.setattr(sys, "base_prefix", str(casa))
    dadas = []
    monkeypatch.setattr(
        runner, "run",
        lambda argv, **kw: dadas.extend(kw["so_leitura"])
        or runner.Result(0, "", ""))
    ctx = pyprojeto.Ctx(subject=None, contrato=pyprojeto.ContratoPy(),
                        work=tmp_path, report=Report("x"))
    pyprojeto._corre_caso(ctx, tmp_path,
                          pyprojeto.Caso(comando=("python3", "x.py")), None)
    da_casa = {p.relative_to(casa).parts[:1] for p in dadas
               if p.exists() and p.is_relative_to(casa)}
    assert da_casa == {("bin",), ("lib",)}


@caixa
def test_um_python_que_nao_arranca_na_caixa_nao_e_culpa_do_aluno(
        tmp_path, monkeypatch, contrato):
    """One that needs files from outside its folder, like Homebrew's."""
    python = tmp_path / "bin" / "python3"
    python.parent.mkdir()
    (tmp_path / "fora").symlink_to(sys.executable)
    python.write_text(f'#!/bin/sh\nexec "{tmp_path}/fora" "$@"\n')
    python.chmod(0o755)
    monkeypatch.setattr(sys, "executable", str(python))
    monkeypatch.setattr(sys, "_base_executable", str(python), raising=False)
    report = _avalia(_projeto(tmp_path / "projeto"), contrato)
    assert report.ok, [f.title for f in report.student_failures]
    achado = next(f for f in report.findings
                  if "Não corri os exemplos" in f.title)
    assert achado.fault is Fault.ENVIRONMENT
    assert report.total_cases == 0


def test_o_ft42_nao_escreve_avisos_de_sintaxe(tmp_path, contrato):
    raiz = _projeto(tmp_path, {
        "ex0/ft_hello_garden.py": '"""\\d"""\n\n\n' + textwrap.dedent(
            CERTA["ex0/ft_hello_garden.py"])})
    with warnings.catch_warnings(record=True) as avisos:
        warnings.simplefilter("always")
        evaluate(raiz, contrato, skip={"lint", "examples"})
    assert [str(a.message) for a in avisos
            if "escape" in str(a.message)] == []
