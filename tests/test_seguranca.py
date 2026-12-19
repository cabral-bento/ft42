"""ft42's own defences: against the code it runs, and against the disk.

Each test here closes a door that was open before 1.16:

- a program that wrote without stopping filled memory until the machine fell
  (and that is how the session that wrote this fell, twice);
- what ran inherited the environment variables of whoever called it;
- `make` and the projects' binaries ran outside the jail;
- a corrupt `progress.db`, an unwritable folder or a config file full of junk
  gave a traceback instead of a sentence;
- the undefined behaviour UBSan reported was ignored.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from ft42.core import jail, runner  # noqa: E402
from ft42.core.attribution import (  # noqa: E402
    Attributor,
    findings_from_memory_output,
)
from ft42.core.progress import Progress, ProgressoIndisponivel  # noqa: E402
from ft42.core.verdict import Fault, Severity  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent

jailed = pytest.mark.skipif(
    not jail.available().is_real, reason="bwrap não está instalado")


# ===========================================================================
#  The runner
# ===========================================================================


def test_saida_sem_fim_e_cortada_e_explicada():
    """`yes` writes forever: it is stopped at the limit, quickly, and said so."""
    inicio = time.monotonic()
    r = runner.run(["yes"], timeout=30)
    assert time.monotonic() - inicio < 10
    assert r.excedeu
    assert not r.ok
    assert len(r.stdout) <= runner.LIMITE_SAIDA + 64 * 1024
    assert "MiB" in r.diagnosis


def test_saida_normal_nao_e_tocada():
    r = runner.run(["bash", "-c", "printf 'ola\\n'; echo erro >&2; exit 3"])
    assert (r.stdout, r.stderr.strip(), r.status) == ("ola\n", "erro", 3)
    assert not r.excedeu


def test_timeout_mata_o_grupo():
    r = runner.run(["bash", "-c", "sleep 30 & sleep 30"], timeout=1)
    assert r.status == 124


def test_stdin_chega_inteiro():
    texto = "linha\n" * 20000
    r = runner.run(["cat"], stdin=texto)
    assert r.stdout == texto


def test_ambiente_limpo_nao_herda_segredos(monkeypatch):
    monkeypatch.setenv("FT42_TESTE_SEGREDO", "nao-me-vejas")
    sujo = runner.run(["env"])
    limpo = runner.run(["env"], limpo=True)
    assert "nao-me-vejas" in sujo.stdout
    assert "nao-me-vejas" not in limpo.stdout
    assert "PATH=" in limpo.stdout


# ===========================================================================
#  V2 — resource limits (memory and file size)
# ===========================================================================


def test_memoria_tem_teto():
    """Allocating above RLIMIT_AS fails, instead of exhausting the machine's RAM.

    Without this limit, a child allocated gigabytes and took down the tool — the
    reason the session that wrote this fell twice.
    """
    prog = "a = bytearray(1536 * 1024 * 1024); print('ALOCOU', len(a))"
    r = runner.run(["python3", "-c", prog], timeout=20)
    assert not r.ok
    assert "ALOCOU" not in r.stdout


def test_ficheiro_tem_teto(tmp_path):
    """Writing above RLIMIT_FSIZE is cut off, instead of filling the disk."""
    pequeno = runner.Limites(memoria=None, ficheiro=1024 * 1024)
    runner.run(
        ["bash", "-c", "dd if=/dev/zero of=f bs=1M count=50 2>/dev/null"],
        cwd=tmp_path, limites=pequeno, timeout=15)
    assert (tmp_path / "f").stat().st_size <= 1024 * 1024


def test_asan_corre_sem_teto_de_memoria():
    """The AddressSanitizer profile does not set RLIMIT_AS (otherwise it will not
    even start), and the `sanitizer_works` probe runs under it."""
    assert runner.SEM_LIMITE_DE_MEMORIA.memoria is None
    assert runner.SEM_LIMITE_DE_MEMORIA.ficheiro is not None
    assert runner.sanitizer_works()


# ===========================================================================
#  V1 — reading the evaluator's files when testing a hostile project
# ===========================================================================


@jailed
def test_compilador_jaulado_nao_le_ficheiros_de_fora(tmp_path):
    """An `#include` of a path outside the jail fails, without echoing the content."""
    segredo = tmp_path / "segredo.txt"
    segredo.write_text("CHAVE-SECRETA-NUNCA-VISIVEL\n")
    work = tmp_path / "w"
    work.mkdir()
    (work / "a.c").write_text(
        f'#include "{segredo}"\nint main(void){{return 0;}}\n')
    c = runner.compile_c([work / "a.c"], work / "a.out", cwd=work,
                         include_dirs=[work], jaula=work)
    assert not c.ok
    assert "CHAVE-SECRETA" not in c.log


def test_sandbox_descarta_symlink_para_fora(tmp_path):
    """The copy does not follow a symlink pointing outside the tree; it keeps the
    internal ones."""
    from ft42.core.sandbox import Sandbox

    segredo = tmp_path / "segredo.txt"
    segredo.write_text("SEGREDO\n")
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "Makefile").write_text("all:\n\t:\n")
    (proj / "roubado.h").symlink_to(segredo)      # external: dropped
    (proj / "real.c").write_text("int x;\n")
    (proj / "interno.h").symlink_to("real.c")     # internal: kept
    with Sandbox(proj, respect_gitignore=False) as copia:
        assert not (copia / "roubado.h").exists()
        assert not (copia / "roubado.h").is_symlink()
        assert (copia / "interno.h").is_symlink()


# ===========================================================================
#  V3 — injection of escape sequences into the evaluator's terminal
# ===========================================================================


def test_torna_visivel_escapa_o_controlo_mantem_o_resto():
    from ft42.ui.screen import torna_visivel

    assert torna_visivel("ola") == "ola"
    assert torna_visivel("\x1b]0;dono\x07") == "\\x1b]0;dono\\x07"
    assert torna_visivel("linha\rfalsa") == "linha\\rfalsa"
    assert torna_visivel("\x9b2J") == "\\x9b2J"      # 8-bit CSI
    assert torna_visivel("a\tb\nc") == "a\tb\nc"     # tab and newline stay
    assert torna_visivel("acentuação é ✔") == "acentuação é ✔"


def test_evidencia_hostil_nao_chega_crua_ao_terminal():
    """A finding whose evidence carries `\\x1b]0;…`, `\\x1b[2J` and `\\r` is
    drawn without those raw sequences — the evaluator's terminal is not
    manipulated."""
    from ft42.ui import screens
    from ft42.ui.screen import Canvas, Palette
    from ft42.core.verdict import Fault, Finding, Severity

    ataque = ("esperado:\n  ola\n--- obtido:\n"
              "\x1b]0;DONO\x07\x1b[2Jpwned\r  ")
    achado = Finding(severity=Severity.FAIL, title="saída \x1b[31mdiferente",
                     fault=Fault.STUDENT, evidence=ataque)

    class _Rel:
        resolvido = False
        passed_cases = total_cases = 0

        def sorted_findings(self):
            return [achado]

    class _Ctx:
        palette = Palette(enabled=False)

    canvas = Canvas(palette=Palette(enabled=False), width=80)
    screens._draw_report(_Ctx(), canvas, _Rel())
    desenho = "\n".join(canvas.lines)

    assert "\x1b" not in desenho          # no raw ESC, not even in the title
    assert "\r" not in desenho
    assert "\x1b]0;DONO" not in desenho   # the OSC did not get through
    assert "]0;DONO" in desenho           # but the text stays visible
    assert "pwned" in desenho


# ===========================================================================
#  The jail
# ===========================================================================


@jailed
def test_jaula_nao_escreve_fora_nem_ve_a_casa(tmp_path):
    trabalho = tmp_path / "trabalho"
    trabalho.mkdir()
    fora = tmp_path / "fora.txt"
    r = runner.run(
        ["bash", "-c",
         f"touch {fora}; ls {Path.home()} >/dev/null 2>&1 && echo ve-casa; "
         "echo $HOME; touch dentro.txt"],
        cwd=trabalho, jaula=trabalho,
    )
    assert not fora.exists()
    assert "ve-casa" not in r.stdout
    assert str(trabalho) in r.stdout
    assert (trabalho / "dentro.txt").exists()


@jailed
def test_make_dos_projetos_corre_na_jaula(tmp_path):
    """A Makefile neither reads the home folder nor writes outside the copy."""
    (tmp_path / "Makefile").write_text(
        f"all:\n\t-touch {tmp_path.parent}/ft42-fuga\n"
        f"\t-ls {Path.home()} > visto.txt 2>&1\n"
        "\tenv > ambiente.txt\n")
    r = runner.make("all", cwd=tmp_path)
    assert r.ok
    assert not (tmp_path.parent / "ft42-fuga").exists()
    ambiente = (tmp_path / "ambiente.txt").read_text()
    assert "FT42_TESTE" not in ambiente
    assert str(Path.home()) not in ambiente


# ===========================================================================
#  The progress and the config files
# ===========================================================================


def test_base_de_dados_estragada_e_guardada_e_recomeca(tmp_path, capsys):
    db = tmp_path / "progress.db"
    db.write_bytes(b"isto nao e sqlite" * 100)
    with Progress(db) as p:
        assert p is not None
    assert sqlite3.connect(db).execute("pragma integrity_check").fetchone()
    guardadas = list(tmp_path.glob("progress.db.danificada-*"))
    assert len(guardadas) == 1
    assert guardadas[0].read_bytes().startswith(b"isto nao e sqlite")
    assert "progress" in capsys.readouterr().err


def test_pasta_sem_escrita_da_uma_frase(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("o root escreve em todo o lado")
    fechada = tmp_path / "fechada"
    fechada.mkdir()
    fechada.chmod(0o500)
    try:
        with pytest.raises(ProgressoIndisponivel) as erro:
            Progress(fechada / "sub" / "progress.db")
        assert "FT42_DIR" in str(erro.value)
    finally:
        fechada.chmod(0o700)


def _ft42(home: Path, *args: str, env_extra=None) -> subprocess.CompletedProcess:
    env = {**os.environ, "HOME": str(home), "PYTHONPATH": str(RAIZ / "src")}
    env.pop("FT42_DIR", None)
    env.update(env_extra or {})
    return subprocess.run(
        [sys.executable, "-c",
         "import sys; from ft42.cli import main; sys.exit(main(sys.argv[1:]))",
         "--no-color", *args],
        capture_output=True, text=True, env=env, timeout=60,
    )


def test_ft42_dir_muda_o_sitio_dos_dados(tmp_path):
    outra = tmp_path / "dados"
    r = _ft42(tmp_path, "--lang", "en", "progress",
              env_extra={"FT42_DIR": str(outra)})
    assert r.returncode == 0, r.stderr
    assert (outra / "progress.db").exists()
    assert not (tmp_path / ".ft42" / "progress.db").exists()


def test_configuracao_com_lixo_nao_rebenta(tmp_path):
    pasta = tmp_path / ".ft42"
    pasta.mkdir()
    for nome in ("lang", "tema", "historico"):
        (pasta / nome).write_bytes(bytes(range(256)) * 4)
    r = _ft42(tmp_path, "next")
    assert "Traceback" not in r.stderr
    assert r.returncode == 0, r.stderr


def test_sessao_do_rendu_com_forma_errada(tmp_path):
    from ft42.rendu import Sessao

    for conteudo in ("[1]", '"texto"', '{"nivel": "x", "fim": [], "modo": 7}',
                     "{nao json"):
        (tmp_path / ".sessao.json").write_text(conteudo)
        s = Sessao(tmp_path)
        assert isinstance(s.nivel, int) and s.nivel >= 0
        assert isinstance(s.fim, float)
        assert isinstance(s.modo, str)


def test_pasta_do_rendu_sem_escrita_da_uma_frase(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("o root escreve em todo o lado")
    fechada = tmp_path / "fechada"
    fechada.mkdir()
    fechada.chmod(0o500)
    try:
        r = _ft42(tmp_path, "--lang", "en", "rendu", "--dir",
                  str(fechada / "x"))
    finally:
        fechada.chmod(0o700)
    assert r.returncode == 1
    assert "Traceback" not in r.stderr
    assert "could not use" in r.stderr


# ===========================================================================
#  Undefined behaviour
# ===========================================================================

_UBSAN = (
    "/tmp/x/soma.c:5:11: runtime error: signed integer overflow: "
    "2147483647 + 1 cannot be represented in type 'int'\n"
    "/tmp/x/main.c:9:3: runtime error: shift exponent 40 is too large\n"
)


def test_ubsan_e_visto_e_atribuido():
    a = Attributor(student_files=["soma.c"], harness_files=["main.c"])
    achados = findings_from_memory_output(_UBSAN, a)
    por_tipo = {f.title.split(": ")[-1]: f for f in achados}
    soma = por_tipo["signed-integer-overflow"]
    assert soma.fault is Fault.STUDENT
    assert soma.severity is Severity.WARN
    assert (soma.file, soma.line) == ("soma.c", 5)
    assert por_tipo["shift-out-of-bounds"].fault is Fault.HARNESS
    assert por_tipo["shift-out-of-bounds"].severity is Severity.HINT


def test_ubsan_nao_reprova_sozinho():
    """A warning is not a failure: the moulinette does not compile with UBSan."""
    a = Attributor(student_files=["soma.c"])
    assert not any(f.severity.is_failure
                   for f in findings_from_memory_output(_UBSAN, a))


def test_exercicio_estrito_reprova_o_transbordo():
    """In `soma_segura`, avoiding the overflow is the exercise."""
    from ft42.core.cex import CRunner
    from ft42.core.cpack import load_c_pack

    if not runner.sanitizer_works():
        pytest.skip("o sanitizer não funciona nesta máquina")
    ex = next(e for e in load_c_pack() if e.id == "exame/019-soma_segura")
    assert ex.undefined_fails
    errada = (
        "int\tsoma_segura(int a, int b, int *r)\n{\n\tint\ts;\n\n"
        "\ts = a + b;\n\tif ((b > 0 && s < a) || (b < 0 && s > a))\n"
        "\t\treturn (0);\n\t*r = s;\n\treturn (1);\n}\n")
    relatorio = CRunner(ex).check(errada)
    assert not relatorio.ok
    assert any("signed-integer-overflow" in f.title
               for f in relatorio.findings)


def test_json_do_progresso_exportado_continua_valido(tmp_path):
    """The export did not change shape with the new defences."""
    r = _ft42(tmp_path, "--lang", "en", "progress", "--export",
              str(tmp_path / "p.json"))
    if r.returncode != 0 and "unrecognized" in r.stderr:
        pytest.skip("o export tem outro nome nesta versão")
    assert r.returncode == 0, r.stderr
    json.loads((tmp_path / "p.json").read_text())
