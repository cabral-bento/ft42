"""The Codexion (threads, in C) and Inception (Docker) testers.

Each has a reference solution in `tests/dados/` that has to pass without a
single failure — it is the proof that the tester does not accuse correct code —
and mutants with one error each, which have to be caught.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from ft42.core import composeprojeto as cp
from ft42.core import jail
from ft42.core.project import detect, evaluate, load_subjects
from ft42.core.verdict import Report, Severity

DADOS = Path(__file__).parent / "dados"
RAIZ = Path(__file__).resolve().parents[1]


def _falhas(report):
    return [f.title for f in report.findings if f.severity >= Severity.FAIL]


def _avisos(report):
    return [f.title for f in report.findings if f.severity == Severity.WARN]


# ===========================================================================
#  Codexion: the verifier, with hand-written logs
# ===========================================================================


@pytest.fixture(scope="module")
def cx():
    caminho = RAIZ / "src" / "ft42" / "packs" / "projetos" / "codexion" / "verificar.py"
    spec = importlib.util.spec_from_file_location("ft42_cx_teste", caminho)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def _corrida(cx, args: str, log: str):
    c = cx.Corrida(args=args.split())
    for linha in log.strip().splitlines():
        m = cx.LINHA.match(linha.strip())
        if m:
            c.eventos.append(cx.Evento(int(m[1]), int(m[2]), m[3]))
        else:
            c.mas.append(linha)
    return c


CERTO = """
0 1 has taken a dongle
1 1 has taken a dongle
1 1 is compiling
201 1 is debugging
401 1 is refactoring
402 2 has taken a dongle
403 2 has taken a dongle
403 2 is compiling
603 2 is debugging
"""


def test_o_exemplo_do_subject_passa_tudo(cx):
    c = _corrida(cx, "2 800 200 200 200 3 0 fifo", CERTO)
    assert cx._geral(c, 800, 0) == []


def test_linhas_misturadas_sao_apanhadas(cx):
    c = _corrida(cx, "2 800 200 200 200 3 0 fifo",
                 CERTO + "604 2 is refact605 1 has taken a dongle\n")
    assert cx._formato(c)


def test_compilar_sem_dois_dongles(cx):
    c = _corrida(cx, "2 800 200 200 200 3 0 fifo", """
        0 1 has taken a dongle
        1 1 is compiling
    """)
    assert cx._dois_dongles(c)


def test_vizinhos_a_compilar_juntos(cx):
    c = _corrida(cx, "3 800 200 200 200 3 0 fifo", """
        0 1 has taken a dongle
        0 1 has taken a dongle
        0 1 is compiling
        50 2 has taken a dongle
        50 2 has taken a dongle
        50 2 is compiling
        200 1 is debugging
        250 2 is debugging
    """)
    achados = cx._vizinhos(c, 0)
    assert achados and "same time" in achados[0].title \
        or "mesmo tempo" in achados[0].title


def test_poucos_ms_de_sobreposicao_sao_do_escalonador(cx):
    """Dropping the dongle and writing `is debugging` is not atomic: a neighbour
    can write `is compiling` 2 ms earlier. That is not accused."""
    c = _corrida(cx, "2 800 200 200 200 3 0 fifo", """
        0 1 has taken a dongle
        0 1 has taken a dongle
        0 1 is compiling
        198 2 has taken a dongle
        198 2 has taken a dongle
        198 2 is compiling
        200 1 is debugging
    """)
    assert cx._vizinhos(c, 0) == []


def test_o_cooldown_ignorado(cx):
    c = _corrida(cx, "2 3000 100 50 50 4 150 fifo", """
        0 1 has taken a dongle
        0 1 has taken a dongle
        0 1 is compiling
        100 1 is debugging
        101 2 has taken a dongle
        101 2 has taken a dongle
        101 2 is compiling
        201 2 is debugging
    """)
    assert cx._vizinhos(c, 150)
    assert cx._vizinhos(c, 0) == []


@pytest.mark.parametrize("morte,gravidade", [
    (800, None), (809, None),              # dentro dos 10 ms
    (815, Severity.WARN),                  # passa dos 10, dentro da folga
    (850, Severity.FAIL),                  # muito tarde
    (700, Severity.FAIL),                  # antes do prazo
])
def test_o_burnout_a_tempo(cx, morte, gravidade):
    c = _corrida(cx, "1 800 200 200 200 3 0 fifo",
                 f"0 1 has taken a dongle\n{morte} 1 burned out\n")
    achados = cx._burnout_a_tempo(c, 800)
    pior = max((a.severity for a in achados), default=None)
    assert pior == gravidade


def test_linhas_depois_do_burnout_sao_aviso(cx):
    c = _corrida(cx, "2 800 200 200 200 3 0 fifo", CERTO.replace(
        "603 2 is debugging", "603 2 is debugging\n801 1 burned out\n"
        "900 2 is refactoring"))
    achados = cx._burnout_a_tempo(c, 800)
    assert [a.severity for a in achados] == [Severity.WARN]


@pytest.mark.skipif(shutil.which("cc") is None, reason="sem compilador")
def test_as_globais_vem_do_binario(cx, tmp_path):
    fonte = tmp_path / "g.c"
    fonte.write_text("int g_total;\nstatic int s_estado = 3;\n"
                     "const int LIMITE = 4;\n"
                     "int main(void) { static int local; local++;\n"
                     "  g_total++; s_estado++; return LIMITE + local; }\n")
    subprocess.run(["cc", "-o", str(tmp_path / "g"), str(fonte)], check=True)
    assert cx.globais(tmp_path / "g") == ["g_total", "s_estado"]


# ===========================================================================
#  Codexion: the reference and the mutants, end to end
# ===========================================================================

#: The tester takes ~15 s per evaluation: the simulations run in real time.
codexion_real = pytest.mark.skipif(
    shutil.which("cc") is None or shutil.which("make") is None,
    reason="sem cc/make")


@codexion_real
def test_a_referencia_do_codexion_passa_sem_falhas():
    report = evaluate(DADOS / "codexion", load_subjects()["codexion"],
                      skip={"norm"})
    assert _falhas(report) == []
    assert report.passed_cases == report.total_cases >= 19


@codexion_real
def test_os_mutantes_do_codexion_sao_apanhados(tmp_path):
    alvo = tmp_path / "cx"
    shutil.copytree(DADOS / "codexion", alvo)
    main = alvo / "main.c"
    texto = main.read_text()
    #: Three errors at once: a global, the scheduler not distinguishing case,
    #: and the forgotten cooldown.
    texto = texto.replace("static int\tparse", "int g_contador;\n\nstatic int\tparse")
    texto = texto.replace('strcmp(av[8], "edf")))', 'strcasecmp(av[8], "edf")))')
    texto = texto.replace("#include <string.h>",
                          "#include <string.h>\n#include <strings.h>")
    main.write_text(texto)
    sim = alvo / "sim.c"
    sim.write_text(sim.read_text().replace(
        "d->free_at = now_ms() + s->cooldown;",
        "d->free_at = now_ms() + 0 * s->cooldown;"))
    report = evaluate(alvo, load_subjects()["codexion"],
                      skip={"norm", "forbidden"})
    falhas = " | ".join(_falhas(report))
    assert "g_contador" in falhas
    assert "EDF" in falhas
    assert "cooldown" in falhas


# ===========================================================================
#  Codexion: a busy machine is not the student's fault
# ===========================================================================


def _sozinho(atraso: int) -> str:
    return f"0 1 has taken a dongle\n{800 + atraso} 1 burned out\n"


def _dois(comeca: int) -> str:
    """Coder 1 compiles from 1 to 101; coder 2 starts at `comeca`."""
    eventos = [(0, 1, "has taken a dongle"), (1, 1, "has taken a dongle"),
               (1, 1, "is compiling"), (101, 1, "is debugging"),
               (comeca, 2, "has taken a dongle"),
               (comeca, 2, "has taken a dongle"), (comeca, 2, "is compiling"),
               (comeca + 100, 2, "is debugging")]
    return "\n".join(f"{t} {k} {o}" for t, k, o in sorted(
        eventos, key=lambda e: e[0]))


FOLGADO = "2 2000 100 100 100 1 0 fifo"
CEDO = _dois(110).replace("210 2 is debugging", "205 2 burned out")

#: What runs, the log of each run, how long the machine kept us waiting (ms),
#: and what has to come out: "falha", "passa" or "por medir".
MEDIDAS = {
    "tarde so na primeira": (
        "_com_burnout", [_sozinho(50), _sozinho(1)], 1, "passa"),
    "tarde em duas de tres": (
        "_com_burnout", [_sozinho(50), _sozinho(50), _sozinho(1)], 1, "passa"),
    "sempre tarde": ("_com_burnout", [_sozinho(25)] * 3, 1, "falha"),
    "sempre tarde, maquina cheia": (
        "_com_burnout", [_sozinho(25)] * 3, 40, "por medir"),
    "muito mais tarde do que a maquina explica": (
        "_com_burnout", [_sozinho(300)] * 3, 40, "falha"),
    "cooldown so na primeira": (
        "_cooldown", [_dois(200), _dois(252)], 1, "passa"),
    "cooldown nunca": ("_cooldown", [_dois(103)] * 3, 1, "falha"),
    "burnout em duas de tres": (
        "_sem_burnout", [CEDO, CEDO, _dois(110)], 1, "passa"),
    "burnout sempre": ("_sem_burnout", [CEDO] * 3, 1, "falha"),
    #: No mutex: a whole compile in common is no late line, once is enough.
    "juntos uma vez": ("_sem_burnout", [_dois(5), _dois(110)], 1, "falha"),
}


@pytest.mark.parametrize("nome", MEDIDAS)
def test_um_atraso_so_conta_quando_se_repete(cx, monkeypatch, nome):
    funcao, logs, soluco, esperado = MEDIDAS[nome]
    monkeypatch.setattr(cx, "COM_BURNOUT",
                        (("1 800 200 200 200 3 0 fifo".split(), 1),))
    monkeypatch.setattr(cx, "SEM_BURNOUT", (FOLGADO.split(),))
    fila = list(logs)

    def correr(_binario, args, timeout=20):
        c = _corrida(cx, " ".join(args), fila.pop(0) if fila else logs[-1])
        c.soluco = soluco
        return c

    monkeypatch.setattr(cx, "correr", correr)
    report = Report(target="codexion")
    ok = getattr(cx, funcao)(Path("codexion"), report)
    assert (not ok) == bool(_falhas(report)) == (esperado == "falha"), \
        _falhas(report)
    por_medir = [u for u in report.unchecked if u.phase == "program"]
    assert bool(por_medir) == (esperado == "por medir")
    #: What was not measured is neither a pass nor a fail.
    assert report.total_cases == (esperado != "por medir")
    if esperado == "passa":
        assert _avisos(report)


@codexion_real
def test_um_monitor_sempre_atrasado_chumba(cx, tmp_path, monkeypatch):
    monkeypatch.setattr(cx, "COM_BURNOUT", cx.COM_BURNOUT[:2])
    binario = _compila(tmp_path, lambda sim: sim.replace(
        'printf("%ld %d burned out',
        'usleep(60000);\n\t\t\t\tprintf("%ld %d burned out'))
    report = Report(target="codexion")
    assert not cx._com_burnout(binario, report)
    assert len(_falhas(report)) == 2


# ===========================================================================
#  Codexion: valgrind runs the student's program, so it runs in the box
# ===========================================================================


def _compila(pasta: Path, muda=lambda sim: sim) -> Path:
    alvo = pasta / "cx"
    shutil.copytree(DADOS / "codexion", alvo)
    sim = alvo / "sim.c"
    antes = sim.read_text()
    sim.write_text(muda(antes))
    subprocess.run(["make", "-C", str(alvo)], check=True, capture_output=True)
    return alvo / "codexion"


def _programa(pasta: Path, fonte: str) -> Path:
    alvo = pasta / "entrega"
    alvo.mkdir()
    (alvo / "p.c").write_text(fonte)
    subprocess.run(["cc", "-g", "-o", str(alvo / "codexion"),
                    str(alvo / "p.c")], check=True)
    return alvo / "codexion"


com_valgrind = pytest.mark.skipif(
    shutil.which("cc") is None or shutil.which("valgrind") is None,
    reason="sem cc/valgrind")

ISCO = r"""
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int	main(void)
{
	char	b[64];
	int		n;
	int		fd;

	fd = open("@FORA@/escrito", O_CREAT | O_WRONLY, 0600);
	if (fd >= 0)
		close(fd);
	n = -1;
	fd = open("@FORA@/segredo", O_RDONLY);
	if (fd >= 0)
		n = read(fd, b, sizeof b);
	fd = open("visto", O_CREAT | O_WRONLY, 0600);
	if (n > 0)
		write(fd, b, n);
	if (getenv("FT42_ISCO"))
		write(fd, " ambiente", 9);
	close(fd);
	if (fork() == 0)
	{
		setsid();
		close(0);
		close(1);
		close(2);
		sleep(150);
	}
	return (0);
}
"""


def _vivos(binario: Path) -> list[int]:
    vivos = []
    for p in Path("/proc").iterdir():
        try:
            if p.name.isdigit() and str(binario).encode() in (
                    p / "cmdline").read_bytes():
                vivos.append(int(p.name))
        except OSError:
            continue
    return vivos


@com_valgrind
@pytest.mark.skipif(not jail.available().is_real, reason="sem bwrap")
def test_o_valgrind_corre_dentro_da_caixa(cx, tmp_path, monkeypatch):
    fora = tmp_path / "fora"
    fora.mkdir()
    (fora / "segredo").write_text("segredo")
    monkeypatch.setenv("FT42_ISCO", "1")
    binario = _programa(tmp_path, ISCO.replace("@FORA@", str(fora)))
    cx._memoria(binario, Report(target="codexion"))
    vivos = _vivos(binario)
    for pid in vivos:
        os.kill(pid, signal.SIGKILL)
    fez = {"escreveu fora": (fora / "escrito").exists(),
           "trouxe": (binario.parent / "visto").read_text(),
           "vivos": len(vivos)}
    assert fez == {"escreveu fora": False, "trouxe": "", "vivos": 0}


@com_valgrind
@pytest.mark.parametrize("caixa", ["com bwrap", "sem bwrap"])
@pytest.mark.parametrize("perde", [False, True])
def test_as_fugas_veem_se_com_e_sem_caixa(cx, tmp_path, monkeypatch, caixa,
                                          perde):
    if caixa == "sem bwrap":
        monkeypatch.setattr(jail, "available",
                            lambda: jail.Isolation.REDIRECTED)
    elif not jail.available().is_real:
        pytest.skip("sem bwrap")
    binario = _compila(tmp_path, lambda sim: sim.replace(
        "\tc = arg;\n", "\tc = arg;\n\tif (!malloc(42))\n\t\treturn (0);\n")
        .replace("#include <stdio.h>", "#include <stdio.h>\n#include <stdlib.h>")
        if perde else sim)
    report = Report(target="codexion")
    report.leave_out("memory", "fugas")
    assert cx._memoria(binario, report) is not perde
    assert bool(_falhas(report)) is perde
    assert report.unchecked == []


@com_valgrind
@pytest.mark.parametrize("porque", ["prazo", "memoria", "nao instalado"])
def test_sem_ver_as_fugas_diz_se(cx, tmp_path, monkeypatch, porque):
    """Never a tick, and never a fail, for a check that did not happen."""
    binario = _programa(tmp_path, "#include <unistd.h>\nint main(void)\n{\n"
                        + ("\tsleep(300);\n" if porque == "prazo" else "")
                        + "\treturn (0);\n}\n")
    if porque == "prazo":
        monkeypatch.setattr(cx, "PRAZO_VALGRIND", 2, raising=False)
    elif porque == "memoria":
        monkeypatch.setattr(cx, "MEMORIA_VALGRIND", 64 * 1024 ** 2,
                            raising=False)
    else:
        monkeypatch.setattr(cx.shutil, "which", lambda *a, **k: None)
    report = Report(target="codexion")
    assert cx._memoria(binario, report)
    assert _falhas(report) == []
    [visto] = report.unchecked
    assert visto.phase == "memory" and visto.why and visto.fix


#: Where ft42 may start a program on its own: (file, function). Everything else
#: goes through `runner.run`, which has the box and the limits. A new line here
#: says why it needs neither.
SEM_CAIXA = {
    #: `nm` reads the binary, and does not run it.
    ("packs/projetos/codexion/verificar.py", "globais"),
    #: The runner itself, the fork between it and the answer, and the probes
    #: of the box on `true`.
    *(("core/runner.py", f) for f in (
        "_lanca", "_run_via_helper", "run", "_espera", "helper_serve")),
    *(("core/guarda.py", f) for f in ("prepara", "acaba")),
    *(("core/jail.py", f) for f in (
        "_can_isolate", "_can_cap", "corre", "signal_fence")),
    #: Runs inside the box: it is what starts the answer there.
    ("core/cena.py", "start"),
    #: Our own `ft42-packs`, on our own packs.
    *(("core/packsnative.py", f) for f in (
        "parse", "parse_i18n", "parse_library", "validate_curriculum")),
    #: The person's editor, on the terminal, asked for with a key.
    ("ui/terminal.py", "edita"),
    #: `bash -n`, on what the person is typing: it reads and runs nothing.
    ("ui/screens.py", "_queixa_do_bash"),
}
_LANCAM = re.compile(r"(subprocess|pty)\b|os\.(system|popen|exec|spawn|"
                     r"posix_spawn|fork)|asyncio\.create_subprocess")


def _lancamentos(codigo: str) -> list[str]:
    """The function each use of something that starts programs is in."""
    usos = []

    def anda(no, onde):
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            onde = no.name
        nomes = []
        if isinstance(no, ast.Attribute):
            nomes = [ast.unparse(no)]
        elif isinstance(no, ast.Import):
            nomes = [f"{a.name} as" for a in no.names if a.asname]
        elif isinstance(no, ast.ImportFrom):
            nomes = [f"{no.module}.{a.name}" for a in no.names]
        elif isinstance(no, ast.Call) and no.args and ast.unparse(
                no.func) in ("__import__", "importlib.import_module"):
            nomes = [str(getattr(no.args[0], "value", ""))]
        usos.extend(onde for n in nomes if _LANCAM.match(n)
                    and not n.endswith("TimeoutExpired"))
        for filho in ast.iter_child_nodes(no):
            anda(filho, onde)

    anda(ast.parse(codigo), "")
    return usos


def test_nada_corre_programas_fora_da_caixa():
    ft42 = RAIZ / "src" / "ft42"
    achados = {(f.relative_to(ft42).as_posix(), onde)
               for f in ft42.rglob("*.py")
               for onde in _lancamentos(f.read_text(encoding="utf-8"))}
    assert achados == SEM_CAIXA


@pytest.mark.parametrize("codigo", [
    "import subprocess\nsubprocess.run(['x'])", "import os\nos.system('x')",
    "import os\nos.popen('x')", "from subprocess import run\nrun(['x'])",
    "import subprocess as sp\nsp.run(['x'])", "from os import system",
    "__import__('subprocess').run(['x'])", "import os\nos.execv('x', [])"])
def test_a_procura_ve_as_varias_formas(codigo):
    assert _lancamentos(codigo)


def test_o_codexion_e_reconhecido():
    assert detect(DADOS / "codexion", load_subjects()).id == "codexion"


# ===========================================================================
#  Inception
# ===========================================================================


def _inception(tmp_path: Path, mudancas: dict[str, str | None] | None = None,
               segredos: bool = True) -> Path:
    alvo = tmp_path / "inception"
    shutil.copytree(DADOS / "inception", alvo)
    if segredos:
        (alvo / "srcs" / ".env").write_text(
            "DOMAIN_NAME=wil.42.fr\nMYSQL_DATABASE=wordpress\n"
            "MYSQL_USER=wpuser\nWP_ADMIN_USER=wilboss\nWP_USER=reader\n")
        (alvo / "secrets").mkdir()
        (alvo / "secrets" / "db_password.txt").write_text("s3cret\n")
        (alvo / "secrets" / "db_root_password.txt").write_text("r00t\n")
        (alvo / "secrets" / "credentials.txt").write_text(
            "WP_ADMIN_PASSWORD=x\n")
    for caminho, texto in (mudancas or {}).items():
        p = alvo / caminho
        if texto is None:
            p.unlink()
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(texto)
    return alvo


def _troca(caminho: str, antes: str, depois: str) -> dict[str, str]:
    texto = (DADOS / "inception" / caminho).read_text()
    assert antes in texto, antes
    return {caminho: texto.replace(antes, depois)}


@pytest.fixture(scope="module")
def inception():
    return load_subjects()["inception"]


def test_a_referencia_do_inception_passa_sem_falhas(tmp_path, inception):
    report = evaluate(_inception(tmp_path), inception)
    assert _falhas(report) == []
    assert _avisos(report) == []


def test_a_referencia_num_repositorio_git_tambem(tmp_path, inception):
    """With git, it counts what a `git add .` would take: the `.gitignore` rules."""
    if shutil.which("git") is None:
        pytest.skip("sem git")
    alvo = _inception(tmp_path)
    subprocess.run(["git", "init", "-q", str(alvo)], check=True)
    report = evaluate(alvo, inception)
    assert _falhas(report) == []


COMPOSE = "srcs/docker-compose.yml"
NGINX = "srcs/requirements/nginx/Dockerfile"
MARIADB = "srcs/requirements/mariadb/Dockerfile"
WP_SH = "srcs/requirements/wordpress/tools/setup.sh"


@pytest.mark.parametrize("nome,mudancas,procura", [
    ("password no Dockerfile",
     _troca(MARIADB, "EXPOSE 3306", "ENV MYSQL_ROOT_PASSWORD=hunter2\n"
            "EXPOSE 3306"), "MYSQL_ROOT_PASSWORD"),
    ("imagem pronta", _troca(NGINX, "FROM debian:bookworm",
                             "FROM nginx:1.27"), "nginx:1.27"),
    ("latest", _troca(NGINX, "FROM debian:bookworm", "FROM debian:latest"),
     "latest"),
    ("sem tag", _troca(NGINX, "FROM debian:bookworm", "FROM alpine"),
     "latest"),
    ("tail -f", _troca(WP_SH, "exec php-fpm8.2 -F",
                       "php-fpm8.2\ntail -f /dev/null"), "tail -f"),
    ("CMD bash", _troca(NGINX, 'CMD ["nginx", "-g", "daemon off;"]',
                        'CMD ["bash"]'), "bash"),
    ("bind mount", _troca(COMPOSE, "      - mariadb:/var/lib/mysql",
                          "      - /home/wil/data/mariadb:/var/lib/mysql"),
     "/home/wil/data/mariadb"),
    ("mariadb com portas", _troca(COMPOSE, "    build: requirements/mariadb",
                                  "    build: requirements/mariadb\n"
                                  "    ports:\n      - \"3306:3306\""),
     "3306"),
    ("nginx na 80", _troca(COMPOSE, '      - "443:443"',
                           '      - "443:443"\n      - "80:80"'), "80:80"),
    ("sem restart", _troca(COMPOSE, "    restart: unless-stopped\n\n"
                           "  wordpress:", "\n  wordpress:"), "restart"),
    ("rede do host", _troca(COMPOSE, "    container_name: mariadb",
                            "    container_name: mariadb\n"
                            "    network_mode: host"), "host"),
    ("links", _troca(COMPOSE, "    container_name: mariadb",
                     "    container_name: mariadb\n    links:\n"
                     "      - wordpress"), "links"),
    ("sem rede", _troca(COMPOSE, "networks:\n  inception:\n"
                        "    driver: bridge\n", ""), "network"),
    ("imagem com outro nome", _troca(COMPOSE, "    image: mariadb",
                                     "    image: db"), "db"),
    ("sem build", _troca(COMPOSE, "    build: requirements/mariadb\n", ""),
     "build"),
    ("TLSv1.1", _troca("srcs/requirements/nginx/conf/default.conf",
                       "ssl_protocols TLSv1.2 TLSv1.3;",
                       "ssl_protocols TLSv1.1 TLSv1.2 TLSv1.3;"), "TLSv1.1"),
    ("nginx no wordpress",
     _troca("srcs/requirements/wordpress/Dockerfile",
            "php-fpm php-mysql", "php-fpm nginx php-mysql"), "nginx"),
    ("sem USER_DOC", {"USER_DOC.md": None}, "USER_DOC.md"),
    ("IDENTIFIED BY literal",
     _troca("srcs/requirements/mariadb/tools/init.sh",
            "IDENTIFIED BY '$DB_PASSWORD'", "IDENTIFIED BY 'senha123'"),
     "IDENTIFIED BY"),
    ("admin no nome", {"srcs/.env": "DOMAIN_NAME=wil.42.fr\n"
                       "WP_ADMIN_USER=Administrator42\n"}, "Administrator42"),
])
def test_cada_regra_do_inception_e_apanhada(tmp_path, inception, nome,
                                            mudancas, procura):
    report = evaluate(_inception(tmp_path, mudancas), inception)
    falhas = _falhas(report)
    assert any(procura in f for f in falhas) or any(
        procura in (f.evidence or "") or procura in (f.why or "")
        for f in report.findings if f.severity >= Severity.FAIL), (nome, falhas)


def test_segredos_no_repositorio_chumbam(tmp_path, inception):
    """Without a `.gitignore`, the `.env` with a password and the `secrets/`
    folder would go into the repository."""
    alvo = _inception(tmp_path, {".gitignore": None})
    (alvo / "srcs" / ".env").write_text("DOMAIN_NAME=wil.42.fr\n"
                                        "MYSQL_PASSWORD=abc123\n")
    report = evaluate(alvo, inception)
    credenciais = next(f for f in report.findings
                       if "redenciais" in f.title or "redentials" in f.title)
    assert credenciais.severity == Severity.FAIL
    assert "MYSQL_PASSWORD" in credenciais.evidence
    assert "secrets/db_password.txt" in credenciais.evidence


def test_um_ciclo_de_espera_com_break_e_so_aviso(tmp_path, inception):
    mudancas = _troca(WP_SH, "for i in $(seq 30); do",
                      "while true; do")
    report = evaluate(_inception(tmp_path, mudancas), inception)
    assert _falhas(report) == []
    assert any("while true" in a for a in _avisos(report))


def test_debian_estavel_e_aviso_nao_falha(tmp_path, inception):
    mudancas = _troca(NGINX, "FROM debian:bookworm", "FROM debian:trixie")
    report = evaluate(_inception(tmp_path, mudancas), inception)
    assert _falhas(report) == []
    assert any("debian:trixie" in a for a in _avisos(report))


def test_sem_env_e_aviso(tmp_path, inception):
    report = evaluate(_inception(tmp_path, segredos=False), inception)
    assert _falhas(report) == []
    assert any(".env" in a for a in _avisos(report))


def test_o_inception_e_reconhecido(tmp_path):
    assert detect(_inception(tmp_path), load_subjects()).id == "inception"


def test_o_script_de_auditoria_e_bash_valido():
    script = RAIZ / "src" / "ft42" / "packs" / "projetos" / "inception" / "auditoria.sh"
    subprocess.run(["bash", "-n", str(script)], check=True)


@pytest.mark.parametrize("texto,esperado", [
    ("a: 1\nb:\n  - x\n  - y\n", {"a": "1", "b": ["x", "y"]}),
    ("s:\n  n:\n    image: \"x:1\" # c\n", {"s": {"n": {"image": "x:1"}}}),
    ("p: [\"443:443\", '80:80']\n", {"p": ["443:443", "80:80"]}),
    ("l:\n- a: 1\n  b: 2\n- c\n", {"l": [{"a": "1", "b": "2"}, "c"]}),
    ("e:\n  K: v\nf: {x: 1}\n", {"e": {"K": "v"}, "f": {"x": "1"}}),
    ("c: |\n  um\n  dois\nd: 2\n", {"c": "um\ndois", "d": "2"}),
    ("---\nversion: '3.8'\n", {"version": "3.8"}),
])
def test_o_leitor_de_yaml(texto, esperado):
    assert cp.le_yaml(texto) == esperado
