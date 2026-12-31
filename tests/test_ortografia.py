"""The Portuguese of the packs stays in the current spelling, with its accents.

`tools/ortografia.py` is the rule and `tools/ortografia.tsv` the words: here
only what they promise.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import ortografia  # noqa: E402

CONVERSOR = ortografia.Conversor(ortografia.tabela())


def test_nenhum_texto_dos_packs_volta_a_escrita_antiga():
    por_mudar = [f"{f.relative_to(ortografia.RAIZ)}:{n}: {b.strip()}"
                 for f, antes, depois in ortografia.mudancas()
                 for n, (a, b) in enumerate(zip(antes.split("\n"),
                                                depois.split("\n")), 1)
                 if a != b]
    assert not por_mudar, (
        "run `python3 tools/ortografia.py --escreve`:\n" + "\n".join(por_mudar))


@pytest.mark.parametrize("antes, depois", [
    ("A funcao nao devolve o objecto.", "A função não devolve o objeto."),
    ("EXACTAMENTE um.", "EXATAMENTE um."),
    ("A leitura pára no facto e no contacto.",
     "A leitura para no facto e no contacto."),
    ("**Tres** bytes", "**Três** bytes"),
    ("O prototipo\ne:", "O protótipo\né:"),
])
def test_muda_as_palavras_da_prosa(antes, depois):
    assert CONVERSOR.texto(antes) == depois


@pytest.mark.parametrize("texto", [
    "`numero` e ``x ` nao ` x``",
    "corre `make\nobjectos`",
    "```\necho `x\n\nnao\n```",
    "$> ./programa nao\nnao encontrado",
    "$ echo nao",
    "    int\tnumero;",
    "Expected files   : numero.c",
    "[ver](nao) e <nao>",
    "numero.txt, soma_numero, numero(), ./numero, numero=1, -numero",
    "**nao**x, x**nao**",
    "\\nao",
])
def test_o_que_nao_e_prosa_fica(texto):
    assert CONVERSOR.texto(texto) == texto


def test_num_pack_so_muda_o_que_o_aluno_le():
    fonte = '''# nao
[[exercise]]
id = "exame/012-numeros"
title = "numeros"
filename = "numeros.c"
statement = """
Le os numeros. # nao
"""
hints = [
  "nao", # nao x
  "ja",
]
solution = """
nao = "nao"
title = "Os numeros"
"""
[[exercise.case]]
name = "nao"
stdin = "nao"
setup = \'\'\'
echo nao
\'\'\'
"a" = "nao"
'''
    esperado = (fonte.replace("Le os numeros. # nao", "Lê os números. # não")
                .replace('  "nao"', '  "não"').replace('"ja"', '"já"')
                .replace('name = "nao"', 'name = "não"'))
    assert CONVERSOR.ficheiro(fonte, True) == esperado


@pytest.mark.parametrize("chave", [
    "title", "statement", "explanation", "hints", "name", "notes", "nota", "pt"])
def test_cada_chave_que_o_aluno_le_conta(chave):
    fonte = f'{chave} = "a funcao"\nx = "a funcao"\n'
    assert CONVERSOR.ficheiro(fonte, True) == fonte.replace("funcao", "função", 1)


def test_os_textos_de_outros_autores_nao_entram():
    assert ortografia.IMPORTADOS == {
        "exames/rank02.toml", "exames/rank03.toml", "exames/rank04.toml",
        "exames/rank05.toml", "exames/rank06.toml"}
    nomes = {f.relative_to(ortografia.PACKS).as_posix()
             for f in ortografia.ficheiros()}
    assert not nomes & ortografia.IMPORTADOS
    assert all((ortografia.PACKS / n).is_file() for n in ortografia.IMPORTADOS)
    assert not [n for n in nomes if n.endswith((".py", ".en.md", ".fr.md"))
                or n.startswith("i18n/")]


def test_a_tabela_nao_se_contradiz():
    trocas = ortografia.tabela()
    assert not set(trocas) & set(trocas.values())
    assert not {"facto", "contacto", "caracteres"} & set(trocas)
