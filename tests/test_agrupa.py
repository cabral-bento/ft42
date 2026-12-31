"""The same error of a project is said once, and only the same."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from ft42.core import idioma, norma, project, runner
from ft42.core.verdict import MISSING, Fault, Finding, Report, Severity, agrupa
from ft42.project_cli import _o_mesmo


def _acha(titulo: str, erro: str, *nomes: str, **mais) -> Finding:
    return Finding(Severity.FAIL, titulo, why="x", error=erro, names=nomes,
                   **mais)


def _titulos(*achados: Finding) -> list[tuple[str, list[str]]]:
    return [(f.title, outros) for f, outros in agrupa(list(achados))]


def test_o_que_falta_diz_se_uma_vez_qualquer_que_seja_a_ordem():
    """In English «Prototype…» comes before «The … is missing»."""
    falta = _acha("missing", MISSING, "f")
    prototipo = _acha("prototype", "prototype", "f")
    assert _titulos(prototipo, falta) == _titulos(falta, prototipo) \
        == [("missing", [])]


def test_dois_ficheiros_em_falta_continuam_a_contar_os_dois():
    assert _titulos(_acha("a", MISSING, "a"), _acha("b", MISSING, "b")) == [
        ("a", ["b"])]


def test_a_culpa_de_outro_nao_se_junta_a_do_aluno():
    assert len(_titulos(
        _acha("a", "x", "a"),
        _acha("b", "x", "b", fault=Fault.ENVIRONMENT))) == 2


def test_dois_erros_diferentes_da_norma_sao_dois(tmp_path, monkeypatch):
    """`a.c` and `c.c` have the same one; the one of `b.c` cannot go away."""
    for nome in "abc":
        (tmp_path / f"{nome}.c").write_text("int\tx;\n")
    um = ["Error: SPACE_BEFORE_FUNC  (line: 1, col: 4): x"]
    outro = ["Error: TOO_MANY_LINES   (line: 9, col: 1): y"]
    monkeypatch.setattr(runner, "tool_available", lambda *_: True)
    monkeypatch.setattr(norma, "corre", lambda *_: (
        SimpleNamespace(ok=False), {"a.c": um, "b.c": outro, "c.c": um}))
    ctx = SimpleNamespace(
        work=tmp_path, report=Report(target="x"),
        subject=SimpleNamespace(norm=True, required_files=()))
    project.check_norm(ctx)
    assert [(f.file, outros) for f, outros in agrupa(ctx.report.findings)] == [
        ("a.c", ["c.c"]), ("b.c", [])]


@pytest.mark.parametrize("outros, dito", [
    (["b\x1b[2J"], "The same in 1 more: b"),
    (["a", "a"], "The same in 2 more."),
    (["a", "b"], "The same in 2 more: b"),
])
def test_os_nomes_que_se_mostram(outros, dito):
    idioma.define("en")
    linha = _o_mesmo(outros, ("a",))
    assert linha.startswith(dito) and "\x1b" not in linha
