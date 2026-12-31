"""A rehearsal of the release publishes nothing, and a release waits for all.

It reads the workflow as text: ft42 has no YAML reader, and pytest brings none.
"""

from __future__ import annotations

import os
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


# ---------------------------------------------------------------------------
#  No red goes quiet, in any workflow
# ---------------------------------------------------------------------------

#: Who starts each one. Without the paths, which only make `push` rarer.
_NA_MAIN = 'push: branches: ["main", "prova-*"]'
GATILHOS = {
    "ci.yml": f"{_NA_MAIN} pull_request: workflow_dispatch: workflow_call:",
    "contas.yml": f"workflow_dispatch: workflow_call: {_NA_MAIN}",
    "referencias.yml": 'schedule: - cron: "23 4 * * 1" workflow_dispatch: '
                       f"workflow_call: {_NA_MAIN}",
    "release.yml": 'push: tags: ["v*"] workflow_dispatch:',
}
#: The steps that may fail in silence, and why.
PODEM_FALHAR = {
    ("ci.yml", "parts", "python3 bin/ft42 doctor || true"):
        "it only prints what the machine has, and proves nothing: the runner "
        "may lack a recommended tool, and then `doctor` ends with 1",
}
#: Without these, a green run would prove less than it says.
PROVAS = {
    ("ci.yml", "parts"): ("python3 tests/partes.py corre ",),
    ("ci.yml", "pytest"): ("python3 tests/partes.py confere ",),
    ("ci.yml", "native"): ("python3 tests/partes.py corre --sitio native ",
                           "python3 tests/partes.py saltos --sitio native ",
                           "python3 tools/conta_limpa.py --caixa 3.10"),
    ("contas.yml", "conta"): (
        "if ./instalar.sh 2>&1 | tee /tmp/said.txt; then exit 1; fi",
        "cd ft42 && ./instalar.sh && ft42 doctor'",
        "python3 tools/conta_limpa.py --caixa $version",
        "python3 tools/conta_limpa.py --volta v2.1.0'",
        "python3 tools/conta_limpa.py --wheel ~/ft42-*.whl'"),
    ("release.yml", "native-linux"): (
        "python3 tests/partes.py corre --sitio native ",
        "python3 tests/partes.py saltos --sitio native ",
        "python3 tools/conta_limpa.py --caixa 3.10"),
    **{("release.yml", n): (
        "python -m pytest tests/test_packs_native.py -rsfE 2>&1 | tee suite.txt",
        "if grep '^SKIPPED ' suite.txt; then exit 1; fi")
       for n in ("native-macos", "native-windows")},
}
#: Every `if:`, after its job and the line its step starts with. Another one could
#: skip a proof without a word. `failure()` has a rule of its own, below.
CONDICOES = {
    "ci.yml": {
        "authors: github.event_name == 'pull_request'",
        "parts: uses: actions/setup-python@v5: ${{ !matrix.system }}",
        "parts: name: A new student's account, from the README to the menu: "
        "${{ matrix.system && matrix.part == '1' }}",
        "parts: uses: actions/upload-artifact@v4: always()",
        "pytest: ${{ !cancelled() }}",
        "pytest: uses: actions/setup-python@v5: ${{ !matrix.system }}",
        "native: name: No new skips: ${{ !cancelled() }}"},
    "release.yml": {
        "github-release: ${{ github.event_name == 'push' && "
        "startsWith(github.ref, 'refs/tags/v') }}",
        "pypi: ${{ github.event_name == 'push' && startsWith(github.ref, "
        "'refs/tags/v') && vars.PUBLISH_TO_PYPI == 'true' }}"},
}
#: A failure is thrown away, unless what comes after `||` ends with an error.
_CALA = re.compile(r"\|\|(?! *\{[^{}]*\bexit 1; *\}| *exit 1\b)|\bset \+[eo]|; *true\b"
                   r"|continue-on-error|\bexit 0\b")


def _passos(trabalho: str) -> list[str]:
    return re.split(r"^      - ", trabalho, flags=re.M)[1:]


def _junta(texto: str) -> str:
    return re.sub(r" *\\\n *", " ", texto)


def calam(fluxo: str, texto: str) -> list[str]:
    """What in this workflow could be red and not show."""
    limpo, q = _sem_comentarios(texto), []
    gatilhos = re.search(r"^on:\n(.*?)^\S", limpo, re.S | re.M)[1]
    gatilhos = re.sub(r"^    paths:\n(?:      - .*\n)+", "", gatilhos, flags=re.M)
    if " ".join(gatilhos.split()) != GATILHOS[fluxo]:
        q.append(f"on: {' '.join(gatilhos.split())}")
    trabalhos = _trabalhos(texto)
    for nome, trabalho in trabalhos.items():
        antes = trabalho.split("    steps:\n")[0]
        if "continue-on-error" in antes:
            q.append(f"{nome}: continue-on-error")
        for dono, texto_dele in ((nome, antes), *(
                (f"{nome}: " + p.split("\n")[0], p) for p in _passos(trabalho))):
            for c in re.findall(r"^(?: {4}| {8})?if: *(.*?) *$", texto_dele, re.M):
                if c != "failure()" and f"{dono}: {c}" not in CONDICOES.get(
                        fluxo, ()):
                    q.append(f"it may not run, {dono}: {c}")
        for passo in _passos(trabalho):
            #: What GitHub fills in, as `${{ a || b }}`, is not the shell's.
            corpo = re.sub(r"\$\{\{.*?\}\}", "", passo)
            perdoa = any((fluxo, nome) == (f, n) and c in passo
                         for f, n, c in PODEM_FALHAR)
            if _CALA.search(corpo) and not perdoa:
                q.append(f"{nome}: a failure goes unseen: {passo}")
            prova = any(c in _junta(passo) for c in PROVAS.get((fluxo, nome), ()))
            if re.search(r"[^|]\|[^|\n]" if prova else r"\| tee", _junta(corpo)) \
                    and "shell: bash" not in antes + passo:
                q.append(f"{nome}: a pipe without `shell: bash`: {passo}")
            if "if: failure()" in passo and "::error::" not in passo:
                q.append(f"{nome}: it only runs after a failure: {passo}")
    for (f, nome), comandos in PROVAS.items():
        q += [f"{nome}: gone: {c}" for c in comandos if f == fluxo
              and c not in _junta(trabalhos.get(nome, ""))]
    return q


def test_nenhum_fluxo_cala_um_vermelho():
    assert {f.name for f in FLUXOS.glob("*.y*ml")} == GATILHOS.keys()
    for fluxo in GATILHOS:
        assert calam(fluxo, (FLUXOS / fluxo).read_text("utf-8")) == [], fluxo


@pytest.mark.parametrize("fluxo, de, para", [
    ("release.yml", 'native.json"\n', 'native.json" || true\n'),
    ("release.yml", "shell: bash   # with", "# with"),
    ("release.yml", 'tags: ["v*"]', 'tags: ["v*"]\n    branches: ["main"]'),
    ("ci.yml", "  pull_request:", "  pull_request_target:"),
    ("contas.yml", "--volta v2.1.0'", "--help'"),
    ("contas.yml", "    needs: build\n",
     "    needs: build\n    if: github.ref == 'refs/heads/main'\n"),
    ("contas.yml", "survives going back\n", "survives going back\n"
                   "        if: github.ref == 'refs/heads/main'\n"),
    ("ci.yml", "  native:\n",
     "  native:\n    if: github.event_name == 'pull_request'\n"),
    ("release.yml", 'native.json"\n', 'native.json" | tail -n 40\n'),
    ("release.yml", "cd release\n", "cd release || exit 0\n"),
    ("contas.yml", "    timeout-minutes", "    continue-on-error: true\n"
                                          "    timeout-minutes")])
def test_a_regra_ve_o_que_cala(fluxo, de, para):
    texto = (FLUXOS / fluxo).read_text("utf-8")
    assert de in texto
    assert calam(fluxo, texto.replace(de, para))


@pytest.mark.parametrize("de, para", [
    ("cd release\n", "cd release || exit 1\n"),
    ("Validate the binaries before shipping them\n",
     "Validate the binaries before shipping them\n        shell: bash\n")])
def test_a_regra_aceita_o_que_esta_certo(de, para):
    assert de in TEXTO
    certo = TEXTO.replace(de, para)
    if "shell: bash" in para:
        certo = certo.replace('native.json"\n', 'native.json" | tail -n 40\n')
    assert calam("release.yml", certo) == []


@pytest.mark.parametrize("tipo, nome, versao, passa", [
    ("tag", "v2.2.0", "2.2.0", True), ("tag", "v2.2.0", "2.1.0", False),
    ("tag", "v2.2.0-rc1", "2.2.0", False), ("tag", "vteste", "2.2.0", False),
    ("tag", "v2.2.0-rc1", "2.2.0-rc1", False), ("tag", "2.2.0", "2.2.0", False),
    ("branch", "prova-x", "2.1.0", True)])
def test_a_etiqueta_e_a_versao_do_pacote(tmp_path, tipo, nome, versao, passa):
    """The step itself, run."""
    (tmp_path / "src/ft42").mkdir(parents=True)
    (tmp_path / "src/ft42/version.py").write_text(f'VERSION = "{versao}"\n')
    passo = textwrap.dedent(TRABALHOS["version"].split("run: |\n")[1])
    r = sp.run(["bash", "-e", "-c", passo], cwd=tmp_path, text=True,
               capture_output=True, timeout=30,
               env={**os.environ, "GITHUB_REF_TYPE": tipo,
                    "GITHUB_REF_NAME": nome})
    assert (r.returncode == 0) == passa, r.stdout + r.stderr
    assert f"ft42 {versao}, from {tipo} {nome}\n" in r.stdout
    assert ("::error::" in r.stdout) != passa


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
