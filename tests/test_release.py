"""A rehearsal of the release publishes nothing, and a release waits for all.

It reads the workflow as text: ft42 has no YAML reader, and pytest brings none.
"""

from __future__ import annotations

import re
import shutil
import subprocess as sp
import textwrap
from pathlib import Path

import pytest

import partes
import saltos_ci

FLUXOS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
TEXTO = (FLUXOS / "release.yml").read_text(encoding="utf-8")
#: What may write outside the run: a permission, a secret, or a known command.
PUBLICA = re.compile(r": *write\b|write-all|secrets[.:]|action-gh-release|"
                     r"pypi-publish|gh release|twine|docker push|git push")


def _sem_comentarios(texto: str) -> str:
    return re.sub(r"(^|\s)#.*", "", texto)


def _trabalhos(texto: str) -> dict[str, str]:
    dentro = _sem_comentarios(texto).split("\njobs:\n")[1]
    bocados = re.split(r"^  ([\w-]+):\n", dentro, flags=re.M)[1:]
    return dict(zip(bocados[::2], bocados[1::2]))


TRABALHOS = _trabalhos(TEXTO)
QUE_PUBLICAM = {n for n, t in TRABALHOS.items() if PUBLICA.search(t)}


def _campo(trabalho: str, nome: str) -> str:
    m = re.search(rf"^    {nome}: *(.*(?:\n {{12}}.*)*)", trabalho, re.M)
    return " ".join(m[1].split()) if m else ""


def _corre_se(condicao: str, evento: str, ref: str, pypi: str) -> bool:
    """The condition, as GitHub reads the few words it uses."""
    dentro = re.fullmatch(r"\$\{\{ (.*) \}\}", condicao)[1]
    for de, para in (("&&", "and"), ("github.event_name", "evento"),
                     ("github.ref", "ref"), ("vars.PUBLISH_TO_PYPI", "pypi")):
        dentro = dentro.replace(de, para)
    return eval(dentro, {"__builtins__": {}}, {   # noqa: S307
        "evento": evento, "ref": ref, "pypi": pypi,
        "startsWith": lambda a, b: a.startswith(b)})


def test_so_dois_trabalhos_podem_publicar():
    assert QUE_PUBLICAM == {"github-release", "pypi"}
    antes = _sem_comentarios(TEXTO).split("\njobs:\n")[0]
    assert re.search(r"^permissions:\n  contents: read\n", antes, re.M)
    assert not PUBLICA.search(antes)


@pytest.mark.parametrize("nome", ["github-release", "pypi"])
def test_um_ensaio_nunca_publica(nome):
    """Not even on a tag, and with PyPI turned on."""
    condicao = _campo(TRABALHOS[nome], "if")
    for evento in ("workflow_dispatch", "schedule", "pull_request"):
        assert not _corre_se(condicao, evento, "refs/tags/v9.9.9", "true")
    assert not _corre_se(condicao, "push", "refs/heads/main", "true")
    assert _corre_se(condicao, "push", "refs/tags/v9.9.9", "true")


def test_so_se_publica_no_pypi_com_a_variavel():
    condicao = _campo(TRABALHOS["pypi"], "if")
    assert not _corre_se(condicao, "push", "refs/tags/v9.9.9", "")


def test_publicar_espera_por_tudo_o_resto():
    for nome in QUE_PUBLICAM:
        assert _campo(TRABALHOS[nome], "needs") == "files"
    espera = set(re.findall(r"[\w-]+", _campo(TRABALHOS["files"], "needs")))
    assert espera == TRABALHOS.keys() - QUE_PUBLICAM - {"files"}
    for nome in espera | {"files"}:
        assert not _campo(TRABALHOS[nome], "if"), "a job that may not run"
        assert "continue-on-error" not in TRABALHOS[nome]


def test_o_que_a_release_chama_tambem_nao_publica():
    chamados = {n: _campo(t, "uses") for n, t in TRABALHOS.items()
                if _campo(t, "uses")}
    assert chamados == {n: f"./.github/workflows/{f}.yml" for n, f in (
        ("referencias", "referencias"), ("suite", "ci"), ("contas", "contas"))}
    for caminho in chamados.values():
        texto = _sem_comentarios((FLUXOS / Path(caminho).name)
                                 .read_text(encoding="utf-8"))
        assert re.search(r"^  workflow_call:", texto, re.M), caminho
        assert not PUBLICA.search(texto), caminho


def test_os_binarios_nao_saem_com_um_teste_saltado():
    assert "partes.py saltos --sitio native" in TRABALHOS["native-linux"]
    assert _campo(TRABALHOS["native-linux"], "runs-on") == "ubuntu-22.04"
    for nome in ("native-macos", "native-windows"):
        assert "if grep '^SKIPPED ' suite.txt; then exit 1; fi" \
            in TRABALHOS[nome]


def test_native_corre_os_ficheiros_que_a_suite_lhe_deixa(monkeypatch, tmp_path):
    """Both workflows ask for it without saying which."""
    pedidos = []
    monkeypatch.setattr(partes.pytest, "main",
                        lambda args, plugins: pedidos.append(args) or 0)
    monkeypatch.setattr("sys.argv", [
        "partes.py", "corre", "--sitio", "native", "--registo",
        str(tmp_path / "r.json")])
    assert partes.main() == 0
    assert pedidos == [["-rsfE", *saltos_ci.nativos()]]
    assert {"tests/test_jail_helper.py", "tests/test_packs_native.py",
            "tests/test_fim_da_resposta.py"} <= set(saltos_ci.nativos())
    for fluxo in ("ci.yml", "release.yml"):
        texto = (FLUXOS / fluxo).read_text(encoding="utf-8")
        assert "tests/test_jail_helper.py" not in texto


def test_as_contas_instalam_o_wheel_que_se_publica():
    """Built once: a second one would be another file, and never tested."""
    contas = _trabalhos((FLUXOS / "contas.yml").read_text(encoding="utf-8"))
    assert "python -m build" in contas["build"]
    assert _campo(contas["conta"], "needs") == "build"
    assert "conta_limpa.py --wheel" in contas["conta"]
    assert "python -m build" not in TEXTO
    assert all("name: dist\n" in t for t in (
        *contas.values(), TRABALHOS["files"], TRABALHOS["pypi"]))


@pytest.mark.parametrize("trabalho", ["build", "conta"])
def test_uma_falha_nas_contas_diz_se_numa_anotacao(trabalho, tmp_path):
    """The log needs an account. The last step, run on what another one said."""
    texto = _trabalhos((FLUXOS / "contas.yml").read_text("utf-8"))[trabalho]
    ultimo = texto.split("      - name: ")[-1]
    assert "if: failure()" in ultimo
    dito = tmp_path / "said.txt"
    dito.write_text("".join(f"line {i}\n" for i in range(99)) + "100% wrong\r\n")
    passo = textwrap.dedent(ultimo.split("run: |\n")[1])
    r = sp.run(["bash", "-e", "-c", passo.replace("/tmp/said.txt", str(dito))],
               capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("::error::line 70%0Aline 71%0A")
    assert r.stdout.endswith("line 98%0A100%25 wrong%0A")
    for passo in re.split(r"^      - ", texto, flags=re.M)[1:-1]:
        if "run: |" in passo and "useradd" not in passo:
            assert "tee /tmp/said.txt" in passo, passo


FICHEIROS = ("ft42-9.whl", "ft42-9.tar.gz", "LICENSE", "NOTICE",
             "COPYRIGHT-rust-library.html", "ft42-jail-linux-x86_64",
             "ft42-packs-linux-x86_64", "ft42-packs-darwin-x86_64",
             "ft42-packs-darwin-arm64", "ft42-packs-windows-x86_64.exe")


@pytest.mark.skipif(shutil.which("sha256sum") is None, reason="no sha256sum")
def test_a_lista_do_que_sai_e_contada(tmp_path):
    """The step itself, run: all of them, one missing, and one too many."""
    passo = textwrap.dedent(re.search(
        r"        run: \|\n((?: {10}.*\n)+)", TRABALHOS["files"])[1])

    def corre(nome: str, ficheiros) -> tuple[sp.CompletedProcess, Path]:
        pasta = tmp_path / nome / "release"
        pasta.mkdir(parents=True)
        for f in ficheiros:
            (pasta / f).write_text(f)
        return sp.run(["bash", "-e", "-c", passo], cwd=pasta.parent,
                      capture_output=True, text=True, timeout=30), pasta

    r, pasta = corre("todos", FICHEIROS)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len((pasta / "SHA256SUMS").read_text().splitlines()) == 10
    assert sp.run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=pasta,
                  timeout=30).returncode == 0
    for falta in FICHEIROS:
        outros = {*FICHEIROS} - {falta}
        assert corre("sem-" + falta, outros)[0].returncode
        r, _ = corre("troca-" + falta, outros | {"part-1.json"})
        assert r.returncode and "missing: " in r.stdout
    assert corre("a-mais", (*FICHEIROS, "part-1.json"))[0].returncode
