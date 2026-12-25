"""The suite in parts: nothing is lost on the way, and no skip goes unseen."""

from __future__ import annotations

import ast
import copy
import json
import subprocess
import sys
from pathlib import Path

import partes
import pytest
import saltos_ci

TESTES = Path(__file__).resolve().parent
HA = [f"tests/test_x.py::test_{n}" for n in range(23)] + [
    "tests/test_codexion_inception.py::test_a_referencia_do_codexion_passa",
    "tests/test_project.py::test_a_fase_de_memoria_nao_recompila_por_cada_teste",
    "tests/test_cli.py::test_doctor_ci_valida_o_conteudo"]


def registos() -> list[dict]:
    return [{"sitio": "3.10", "parte": p, "acabou": True, "codigo": 0,
             "todos": list(HA), "escolhidos": sorted(meus),
             "correram": sorted(meus), "saltos": []}
            for p, meus in partes.reparte(HA, 4).items()]


def queixas(rs) -> str:
    return "\n".join(partes.queixas_das_partes(HA, rs, "3.10", 4))


def test_a_divisao_nao_perde_nem_repete():
    assert queixas(registos()) == ""
    ao_contrario = partes.reparte(HA[::-1], 4)
    assert ao_contrario == partes.reparte(HA, 4)
    assert len(ao_contrario["sozinhos"]) == 3


def _tira_um(rs):
    rs[1]["correram"].pop()


def _repete_um(rs):
    rs[1]["correram"].append(rs[2]["correram"][0])


def _repete_na_mesma(rs):
    rs[1]["correram"].append(rs[1]["correram"][0])


def _corta(rs):
    rs[1].update(acabou=False, codigo=None)


def _perde_uma(rs):
    del rs[1]


def _duas_vezes(rs):
    rs.append(copy.deepcopy(rs[1]))


def _falha(rs):
    rs[1]["codigo"] = 1


def _outra_colheita(rs):
    rs[1]["todos"].pop()


def _doutro_sitio(rs):
    rs[1]["sitio"] = "3.11"


@pytest.mark.parametrize("estraga, diz", [
    (_tira_um, "ran nowhere, 1: "), (_repete_um, "ran more than once, 1: "),
    (_repete_na_mesma, "ran more than once, 1: "),
    (_corta, "did not finish"), (_perde_uma, "0 records"),
    (_duas_vezes, "2 records"), (_falha, "tests failed"),
    (_outra_colheita, "it found other tests, 1: "),
    (_doutro_sitio, "it is from 3.11")])
def test_o_verificador_queixa_se(estraga, diz):
    rs = registos()
    estraga(rs)
    assert diz in queixas(rs)


def test_quem_corre_sozinho_tem_de_existir():
    ha = [n for n in HA if "doctor" not in n]
    q = partes.queixas_das_partes(ha, [], "3.10", 4)
    assert any("test_doctor_ci_valida" in x and "SOZINHOS" in x for x in q)


def test_um_salto_novo_e_vermelho(capsys):
    def salto(ficheiro, razao):
        return [{"saltos": [{"nome": "x", "ficheiro": ficheiro,
                             "razao": razao}]}]
    caixa = salto("test_jail.py", "bwrap não está instalado")
    assert partes.queixas_dos_saltos(caixa, "3.x") == []
    assert partes.queixas_dos_saltos(caixa, "3.10"), "the box is required"
    assert partes.queixas_dos_saltos(caixa, "native")
    assert partes.queixas_dos_saltos(salto("test_jail.py", "outra"), "3.x")
    assert "bwrap não está instalado" in capsys.readouterr().out


def test_cada_salto_permitido_ainda_esta_num_teste():
    for s in saltos_ci.SALTOS:
        arvore = ast.parse((TESTES / s.ficheiro).read_text(encoding="utf-8"))
        textos = {n.value for n in ast.walk(arvore)
                  if isinstance(n, ast.Constant)}
        assert s.razao in textos, s


CORRE = '''
import pytest
@pytest.mark.parametrize("n", range(7))
def test_n(n): pass
def test_salta(): pytest.skip("porque sim")
@pytest.mark.skipif(True, reason="marca")
def test_marca(): pass
def test_para():
    import os
    if os.environ.get("PARA"): os._exit(9)
'''


def _corre(pasta, parte, **env):
    import os
    r = subprocess.run(
        [sys.executable, str(TESTES / "partes.py"), "corre", "--sitio", "3.10",
         "--parte", parte, "--partes", "2", "--registo", f"{parte}.json",
         "--", "-p", "no:cacheprovider", "test_y.py"],
        cwd=pasta, capture_output=True, text=True, timeout=60,
        env={**os.environ, **env})
    return r, json.loads((pasta / f"{parte}.json").read_text())


def test_o_registo_diz_o_que_correu_e_o_que_ficou_a_meio(tmp_path):
    (tmp_path / "test_y.py").write_text(CORRE)
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    dois = [_corre(tmp_path, p)[1] for p in "12"]
    todos = dois[0]["todos"]
    assert len(todos) == 10 and dois[1]["todos"] == todos
    assert sorted(dois[0]["correram"] + dois[1]["correram"]) == sorted(todos)
    assert all(r["acabou"] and r["codigo"] == 0 for r in dois)
    assert sorted((s["ficheiro"], s["razao"]) for r in dois
                  for s in r["saltos"]) == [("test_y.py", "marca"),
                                            ("test_y.py", "porque sim")]
    cortados = [r for p in "12" for _, r in [_corre(tmp_path, p, PARA="1")]
                if not r["acabou"]]
    assert len(cortados) == 1 and cortados[0]["escolhidos"]


def test_a_linha_de_comando_dos_saltos(tmp_path):
    """The files come after the options, as `ci.yml` writes them."""
    for razao, saida in (("ft42-jail is not built", 1),
                         ("needs bwrap 0.7, with --size", 0)):
        r = {**registos()[1], "saltos": [
            {"nome": "x", "ficheiro": "test_espaco.py", "razao": razao}]}
        (tmp_path / "r.json").write_text(json.dumps(r))
        feito = subprocess.run(
            [sys.executable, str(TESTES / "partes.py"), "saltos", "--sitio",
             "native", str(tmp_path / "r.json")],
            capture_output=True, text=True, timeout=60)
        assert feito.returncode == saida, feito.stderr
        assert ("::error::new skip" in feito.stdout) == bool(saida)


def _publicado(**saltos):
    """What each place publishes, read back; `saltos` is what it skipped."""
    mensagens = ["Node.js 20 is deprecated."]
    for sitio in ("3.10", "3.11", "3.x", "native"):
        rs = registos() if sitio != "native" else [
            {"correram": ["tests/test_x.py::test_3"], "saltos": []}]
        rs[0] = {**rs[0], "saltos": saltos.get("s" + sitio[-1], [])}
        mensagens += partes.avisos(rs, sitio)[::-1]
    return mensagens


def _salto(n, ficheiro="test_x.py"):
    return {"nome": f"tests/{ficheiro}::test_{n}", "ficheiro": ficheiro,
            "razao": "não há"}


def test_a_lista_publicada_le_se_de_volta_e_e_a_mesma(monkeypatch):
    monkeypatch.setattr(partes, "LETRAS", 50)   # in pieces, out of order
    listas = partes.le_avisos(_publicado())
    assert set(listas) == {"3.10", "3.11", "3.x", "native"}
    q, nunca = partes.compara(HA, listas)
    assert q == [] and not nunca
    with pytest.raises(SystemExit, match="pieces"):
        partes.le_avisos(_publicado()[:-1])


def test_a_lista_diz_o_que_falta_de_um_lado_e_do_outro():
    listas = partes.le_avisos(_publicado())
    q, _ = partes.compara([*HA[1:], "tests/test_x.py::test_novo[a]"], listas)
    assert "3.x: tests/test_x.py::test_0: 0 here, 1 there" in q
    assert "3.10: tests/test_x.py::test_novo: 1 here, 0 there" in q
    assert len(q) == 6
    del listas["3.11"]
    assert "lists only from: 3.10, 3.x, native" in partes.compara(HA, listas)[0]


def test_um_salto_so_conta_se_ninguem_o_correu(monkeypatch):
    monkeypatch.setattr(partes, "so_cada_um", lambda: ["test_x.py"])
    todos = [_salto(3), _salto(4), _salto(5)]
    q, nunca = partes.compara(HA, partes.le_avisos(_publicado(
        s0=todos, s1=todos, sx=todos[:2])))
    # 3 ran in `native`, and 5 in 3.x.
    assert q == [] and nunca == {("tests/test_x.py::test_4", "não há"): 1}
    monkeypatch.setattr(partes, "so_cada_um", lambda: [])
    q, _ = partes.compara(HA, partes.le_avisos(_publicado(
        s0=todos, s1=todos, sx=todos)))
    assert len(q) == 1 and "test_x.py: skips itself everywhere" in q[0]


def test_a_lista_que_nao_cabe_diz_se(monkeypatch, capsys):
    monkeypatch.setattr(partes, "AVISOS", 1)
    monkeypatch.setattr(partes, "LETRAS", 50)
    assert "publish it in two" in partes.publica(registos(), "3.10")[0]
    assert capsys.readouterr().out == ""


def test_o_que_so_corre_numa_maquina_real():
    """What `native` builds, and what 3.10 or 3.11 runs, is not here."""
    assert saltos_ci.so_cada_um() == [
        "test_espaco.py", "test_jail.py", "test_migrar.py",
        "test_project.py"]
