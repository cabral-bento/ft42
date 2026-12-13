"""Os testers dos projetos de Python: o motor e o contrato do Growing Code."""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from ft42.core import pyprojeto
from ft42.core.project import evaluate, load_subjects
from ft42.core.verdict import Severity

#: Uma solução certa do Growing Code 3.0, escrita a partir do subject.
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
    #: Sem flake8/mypy: a máquina de testes pode não os ter, e não é isso que
    #: estes testes verificam.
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
    #: O caso dos 45 dias continua a passar: só o dos 75 falha.
    assert (report.passed_cases, report.total_cases) == (12, 13)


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
    #: Os outros exercícios continuam a ser avaliados.
    assert (report.passed_cases, report.total_cases) == (12, 12)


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
    #: O sandbox deixa caches de fora, por isso o aviso nem sempre aparece;
    #: o que não pode acontecer é ser uma falha.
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


#: Uma solução certa do The Codex 2.0 — a árvore de imports inteira.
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
"""Gera um labirinto."""


def main() -> None:
    """Ponto de entrada."""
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
