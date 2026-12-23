"""The engine of the Docker projects: Inception.

Inception is evaluated with the containers running inside a VM, and that ft42
does not do from the outside. But half of the subject's rules are **in the
text** of the repository and read without any Docker:

- the deliverables: the Makefile, the `srcs/docker-compose.yml`, one Dockerfile
  per service, the README, the USER_DOC.md and the DEV_DOC.md;
- **the credentials**: the subject fails the project over a password in the
  repository, and it is the easiest rule to break without noticing;
- the Dockerfiles: `FROM` only Alpine or Debian, with a version and never
  `latest`, no ready-made images, no passwords, no `tail -f`, `sleep infinity`,
  `while true` or `bash` as the main process;
- the compose: the three services with `build`, an image with the service's
  name, `restart`, a declared network, no `network: host` or `links`, two named
  volumes (not bind mounts) storing in `/home/<login>/data`, and only nginx
  opening ports, port 443 only;
- nginx with TLSv1.2 or TLSv1.3 only;
- the WordPress administrator without «admin» in the name.

The rest — the containers starting, the certificate, the site answering at
`login.42.fr` — is checked **inside** the VM, with `auditoria.sh`.

As always: when in doubt, a warning, not a failure. A compose written in a way
this reader does not know is not a wrong compose.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .idioma import L
from .verdict import Fault, Finding, Report, Severity

OBRIGATORIOS = ("nginx", "wordpress", "mariadb")

#: Debian: the stable and the penultimate, as of when this contract was
#: written (December 2026). When 14 (forky) comes out, the penultimate becomes 13.
DEBIAN_ESTAVEL = ("13", "trixie")
DEBIAN_PENULTIMA = ("12", "bookworm")

#: Names of variables that hold secrets.
SEGREDO = re.compile(r"(PASS|PWD|SECRET|TOKEN|API_?KEY|PRIVATE)", re.I)

#: The hacks the subject forbids for keeping a container alive.
REMENDOS = (
    (re.compile(r"\btail\s+-f\b"), "tail -f"),
    (re.compile(r"\bsleep\s+infinity\b"), "sleep infinity"),
    (re.compile(r"\bwhile\s+(true|:|\[\s*1\s*\])\s*;?\s*(do\b|$)"),
     "while true"),
    (re.compile(r"\bwhile\s+(true|:)\b"), "while true"),
)


# ---------------------------------------------------------------------------
#  A minimal YAML reader: what a docker-compose.yml uses
# ---------------------------------------------------------------------------


class YamlErro(ValueError):
    pass


def _sem_comentario(linha: str) -> str:
    dentro = None
    for i, ch in enumerate(linha):
        if ch in "'\"":
            if dentro is None:
                dentro = ch
            elif dentro == ch:
                dentro = None
        elif ch == "#" and dentro is None and (i == 0 or linha[i - 1] in " \t"):
            return linha[:i].rstrip()
    return linha.rstrip()


def _escalar(texto: str):
    texto = texto.strip()
    if not texto:
        return None
    if texto[0] in "'\"" and texto[-1] == texto[0] and len(texto) >= 2:
        return texto[1:-1]
    if texto.startswith("[") and texto.endswith("]"):
        dentro = texto[1:-1].strip()
        return [_escalar(p) for p in _divide(dentro)] if dentro else []
    if texto.startswith("{") and texto.endswith("}"):
        mapa = {}
        for parte in _divide(texto[1:-1]):
            if ":" in parte:
                k, v = parte.split(":", 1)
                mapa[_escalar(k)] = _escalar(v)
        return mapa
    return texto


def _divide(texto: str) -> list[str]:
    partes, nivel, atual, dentro = [], 0, "", None
    for ch in texto:
        if ch in "'\"":
            dentro = None if dentro == ch else (ch if dentro is None else dentro)
        if dentro is None:
            if ch in "[{":
                nivel += 1
            elif ch in "]}":
                nivel -= 1
            elif ch == "," and nivel == 0:
                partes.append(atual.strip())
                atual = ""
                continue
        atual += ch
    if atual.strip():
        partes.append(atual.strip())
    return partes


def _chave_valor(texto: str) -> tuple[str, str] | None:
    m = re.match(r"""^("[^"]*"|'[^']*'|[^:\s][^:]*?)\s*:(\s+|$)(.*)$""", texto)
    if not m:
        return None
    return str(_escalar(m.group(1))), m.group(3)


def le_yaml(texto: str):
    linhas = []
    for bruta in texto.replace("\t", "  ").splitlines():
        if bruta.strip() in ("---", "..."):
            continue
        limpa = _sem_comentario(bruta)
        if limpa.strip():
            linhas.append((len(limpa) - len(limpa.lstrip()), limpa.strip()))
    valor, i = _bloco(linhas, 0, 0)
    if i != len(linhas):
        raise YamlErro(f"linha {i + 1} inesperada")
    return valor


def _bloco(linhas, i, indent):
    if i >= len(linhas):
        return None, i
    if linhas[i][1].startswith("- ") or linhas[i][1] == "-":
        return _lista(linhas, i, linhas[i][0])
    return _mapa(linhas, i, linhas[i][0])


def _literal(linhas, i, indent):
    partes = []
    while i < len(linhas) and linhas[i][0] > indent:
        partes.append(linhas[i][1])
        i += 1
    return "\n".join(partes), i


def _mapa(linhas, i, indent):
    mapa: dict = {}
    while i < len(linhas) and linhas[i][0] == indent:
        texto = linhas[i][1]
        if texto.startswith("- "):
            break
        kv = _chave_valor(texto)
        if kv is None:
            raise YamlErro(f"linha {i + 1}: {texto!r}")
        chave, resto = kv
        i += 1
        if resto.strip() in ("|", ">", "|-", ">-", "|+", ">+"):
            mapa[chave], i = _literal(linhas, i, indent)
        elif resto.strip():
            mapa[chave] = _escalar(resto)
        elif i < len(linhas) and (linhas[i][0] > indent or (
                linhas[i][0] == indent and linhas[i][1].startswith("-"))):
            mapa[chave], i = _bloco(linhas, i, linhas[i][0])
        else:
            mapa[chave] = None
    return mapa, i


def _lista(linhas, i, indent):
    lista: list = []
    while i < len(linhas) and linhas[i][0] == indent and (
            linhas[i][1].startswith("- ") or linhas[i][1] == "-"):
        resto = linhas[i][1][1:].strip()
        if not resto:
            i += 1
            valor, i = _bloco(linhas, i, indent + 1) if i < len(linhas) \
                and linhas[i][0] > indent else (None, i)
            lista.append(valor)
            continue
        kv = _chave_valor(resto)
        if kv is not None and not resto.startswith(("'", '"')):
            #: `- chave: valor` opens a map inside the list.
            filho = indent + 2 + (len(linhas[i][1]) - 2
                                  - len(linhas[i][1][2:].lstrip()))
            sub = [(filho, resto)]
            j = i + 1
            while j < len(linhas) and linhas[j][0] > indent:
                sub.append(linhas[j])
                j += 1
            valor, _ = _mapa(sub, 0, filho)
            lista.append(valor)
            i = j
        else:
            lista.append(_escalar(resto))
            i += 1
    return lista, i


# ---------------------------------------------------------------------------
#  The context
# ---------------------------------------------------------------------------


@dataclass
class Ctx:
    subject: object
    source: Path
    work: Path
    report: Report
    compose: dict | None = None
    compose_caminho: str = ""
    no_repositorio: set[str] = field(default_factory=set)
    """The files that go into the repository: `git ls-files` if it is a
    repository, or what `.gitignore` does not exclude."""


def _rel(ctx: Ctx, p: Path) -> str:
    return p.relative_to(ctx.work).as_posix()


def _git(*args: str) -> str | None:
    try:
        r = subprocess.run(["git", *args], capture_output=True, text=True,
                           timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def _ficheiros_do_repositorio(source: Path, work: Path) -> set[str]:
    """What goes into the repository: what a `git add .` would take.

    With a repository, git is asked from the evaluated folder (the paths come
    out relative to it, even in a subfolder). Without a repository, one is made
    in the isolated copy, so `.gitignore` counts with all of git's rules.
    """
    pedido = ("ls-files", "--cached", "--others", "--exclude-standard")
    if _git("-C", str(source), "rev-parse", "--show-toplevel") is not None:
        saida = _git("-C", str(source), *pedido)
    elif _git("-C", str(work), "init", "-q") is not None:
        saida = _git("-C", str(work), *pedido)
        shutil.rmtree(work / ".git", ignore_errors=True)
    else:
        saida = None
    if saida is not None:
        return set(saida.split("\n")) - {""}
    return {p.relative_to(work).as_posix() for p in work.rglob("*")
            if p.is_file() and ".git" not in p.parts}


def _compose(ctx: Ctx) -> Path | None:
    for nome in ("docker-compose.yml", "docker-compose.yaml", "compose.yml",
                 "compose.yaml"):
        p = ctx.work / "srcs" / nome
        if p.is_file():
            return p
    return None


def _servicos(ctx: Ctx) -> dict:
    servicos = (ctx.compose or {}).get("services") or {}
    return servicos if isinstance(servicos, dict) else {}


def _dockerfile(ctx: Ctx, servico: str) -> Path | None:
    """The service's Dockerfile: by the compose's `build`, or by the folder."""
    conf = _servicos(ctx).get(servico) or {}
    build = conf.get("build") if isinstance(conf, dict) else None
    base = _compose(ctx).parent if _compose(ctx) else ctx.work / "srcs"
    if isinstance(build, str):
        p = (base / build / "Dockerfile")
        if p.is_file():
            return p
    elif isinstance(build, dict):
        contexto = base / str(build.get("context") or ".")
        p = contexto / str(build.get("dockerfile") or "Dockerfile")
        if p.is_file():
            return p
    p = ctx.work / "srcs" / "requirements" / servico / "Dockerfile"
    return p if p.is_file() else None


# ---------------------------------------------------------------------------
#  The phases
# ---------------------------------------------------------------------------


def fase_entregaveis(ctx: Ctx) -> bool:
    falta = []
    if not (ctx.work / "Makefile").is_file():
        falta.append("Makefile")
    compose = _compose(ctx)
    if compose is None:
        falta.append("srcs/docker-compose.yml")
    for nome in ("README.md", "USER_DOC.md", "DEV_DOC.md"):
        if not (ctx.work / nome).is_file():
            falta.append(nome)
    if compose is not None:
        ctx.compose_caminho = _rel(ctx, compose)
        try:
            dados = le_yaml(compose.read_text(errors="replace"))
            ctx.compose = dados if isinstance(dados, dict) else {}
        except (YamlErro, RecursionError) as exc:
            ctx.compose = None
            ctx.report.add(Finding(
                severity=Severity.WARN,
                title=L(f"Não consegui ler o {ctx.compose_caminho}",
                        f"I could not read {ctx.compose_caminho}"),
                fault=Fault.UNKNOWN,
                why=L(f"O leitor de YAML do ft42 é mínimo ({exc}). As "
                      "verificações do compose ficam por fazer — confirma "
                      "com `docker compose config`.",
                      f"ft42's YAML reader is minimal ({exc}). The compose "
                      "checks are skipped — check with `docker compose "
                      "config`."),
                fix=L("Não é necessariamente um erro teu.",
                      "This is not necessarily your mistake."),
            ))
    for servico in OBRIGATORIOS:
        if _dockerfile(ctx, servico) is None:
            falta.append(f"srcs/requirements/{servico}/Dockerfile")
    if falta:
        ctx.report.add(Finding(
            severity=Severity.FAIL,
            title=L("Em falta: " + ", ".join(falta),
                    "Missing: " + ", ".join(falta)),
            why=L("O subject: Makefile na raiz, a configuração em `srcs/`, um "
                  "Dockerfile teu por serviço, e na raiz o README.md, o "
                  "USER_DOC.md e o DEV_DOC.md («prerequisites for "
                  "validation»).",
                  "The subject: Makefile at the root, the configuration in "
                  "`srcs/`, your own Dockerfile per service, and at the root "
                  "README.md, USER_DOC.md and DEV_DOC.md («prerequisites for "
                  "validation»)."),
            fix=L("Segue a árvore de exemplo do subject.",
                  "Follow the subject's example tree."),
        ))
    #: Without a compose or Dockerfiles there is nothing to read.
    return compose is not None or any(
        _dockerfile(ctx, s) for s in OBRIGATORIOS)


def _valores_env(texto: str) -> dict[str, str]:
    valores = {}
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        chave = chave.removeprefix("export ").strip()
        valores[chave] = valor.strip().strip("'\"")
    return valores


def _e_literal(valor: str, shell: bool = False) -> bool:
    """A value written literally, and not a reference to another variable.

    In a `shell`, `` `cat file` `` is the same as `$(cat file)`: what a command
    answers. Everywhere else a backtick is one more character.
    """
    valor = valor.strip().strip("'\"")
    if shell and valor.startswith("`"):
        return False
    return bool(valor) and not valor.startswith("$") and "${" not in valor \
        and not valor.startswith("/run/secrets")


def fase_credenciais(ctx: Ctx) -> bool:
    """Passwords in the repository: the subject fails the project over it."""
    ctx.no_repositorio = _ficheiros_do_repositorio(ctx.source, ctx.work)
    achados: list[tuple[str, str]] = []
    for rel in sorted(ctx.no_repositorio):
        p = ctx.source / rel
        if not p.is_file() or p.stat().st_size > 200_000:
            continue
        partes = Path(rel).parts
        nome = Path(rel).name
        try:
            texto = p.read_text(errors="replace")
        except OSError:
            continue
        if partes and partes[0] == "secrets":
            if texto.strip():
                achados.append((rel, L("o ficheiro de segredos está no "
                                       "repositório",
                                       "the secrets file is in the "
                                       "repository")))
            continue
        if nome == ".env" or nome.endswith(".env"):
            for chave, valor in _valores_env(texto).items():
                if SEGREDO.search(chave) and _e_literal(valor):
                    achados.append((rel, f"{chave}=…"))
            continue
        if nome == "Dockerfile" or rel.endswith((".sh", ".yml", ".yaml",
                                                ".conf", ".cnf", ".sql",
                                                ".php")):
            for numero, linha in enumerate(texto.splitlines(), 1):
                m = re.search(r"\b([A-Z0-9_]*(?:PASS|PWD|SECRET)[A-Z0-9_]*)"
                              r"\s*[=:]\s*(\S+)", linha)
                if m and _e_literal(
                        m.group(2), nome == "Dockerfile"
                        or rel.endswith(".sh")) and not linha.lstrip(
                        ).startswith("#") and m.group(2) not in ("''", '""'):
                    achados.append((f"{rel}:{numero}", f"{m.group(1)}=…"))
                m = re.search(r"IDENTIFIED\s+BY\s+(['\"])([^'\"$]+)\1", linha,
                              re.I)
                if m:
                    achados.append((f"{rel}:{numero}", "IDENTIFIED BY '…'"))
    if not achados:
        return True
    ctx.report.add(Finding(
        severity=Severity.FAIL,
        title=L(f"Credenciais no repositório ({len(achados)})",
                f"Credentials in the repository ({len(achados)})"),
        why=L("O subject: «Any credentials, API keys, or passwords found in "
              "your Git repository (outside of properly configured secrets) "
              "will result in project failure.» Os segredos ficam na tua "
              "máquina e fora do git.",
              "The subject: «Any credentials, API keys, or passwords found "
              "in your Git repository (outside of properly configured "
              "secrets) will result in project failure.» Secrets stay on "
              "your machine and out of git."),
        fix=L("Põe `.env` e `secrets/` no `.gitignore`, tira-os do índice "
              "(`git rm --cached`), e lê as passwords de variáveis ou de "
              "`/run/secrets/`.",
              "Put `.env` and `secrets/` in `.gitignore`, remove them from "
              "the index (`git rm --cached`), and read the passwords from "
              "variables or `/run/secrets/`."),
        evidence="\n".join(f"{onde}: {o_que}" for onde, o_que in achados[:12]),
    ))
    return True


def _instrucoes(texto: str) -> list[tuple[int, str, str]]:
    """A Dockerfile's instructions, with the continued lines joined."""
    saida, atual, inicio = [], "", 0
    for numero, linha in enumerate(texto.splitlines(), 1):
        if not atual:
            inicio = numero
            if not linha.strip() or linha.lstrip().startswith("#"):
                continue
        atual += " " + linha.strip().rstrip("\\") if atual else \
            linha.strip().rstrip("\\")
        if not linha.rstrip().endswith("\\"):
            partes = atual.split(None, 1)
            saida.append((inicio, partes[0].upper(),
                          partes[1] if len(partes) > 1 else ""))
            atual = ""
    return saida


def fase_dockerfiles(ctx: Ctx) -> bool:
    servicos = set(OBRIGATORIOS) | set(_servicos(ctx))
    for servico in sorted(servicos):
        df = _dockerfile(ctx, servico)
        if df is None:
            continue
        rel = _rel(ctx, df)
        instrucoes = _instrucoes(df.read_text(errors="replace"))
        ops = {op for _, op, _ in instrucoes}
        etapas = set()
        for numero, op, args in instrucoes:
            if op == "FROM":
                partes = args.split()
                imagem = partes[0] if partes else ""
                if len(partes) >= 3 and partes[-2].lower() == "as":
                    etapas.add(partes[-1].lower())
                _from(ctx, rel, numero, imagem, etapas)
            elif op in ("ENV", "ARG"):
                for chave, valor in re.findall(
                        r"([A-Za-z_][A-Za-z0-9_]*)[= ]\s*(\"[^\"]*\"|'[^']*'"
                        r"|\S+)", args):
                    if SEGREDO.search(chave) and _e_literal(valor):
                        ctx.report.add(Finding(
                            severity=Severity.FAIL,
                            title=L(f"{rel}:{numero}: password no Dockerfile "
                                    f"(`{chave}`)",
                                    f"{rel}:{numero}: password in the "
                                    f"Dockerfile (`{chave}`)"),
                            why=L("O subject: «No password must be present "
                                  "in your Dockerfiles.»",
                                  "The subject: «No password must be "
                                  "present in your Dockerfiles.»"),
                            fix=L("Passa-a pelo `.env` ou por um secret.",
                                  "Pass it through `.env` or a secret."),
                            file=rel, line=numero,
                        ))
            elif op in ("CMD", "ENTRYPOINT"):
                #: `ENTRYPOINT ["bash"]` with a `CMD ["script.sh"]` runs the
                #: script; only the shell on its own is the hack.
                outro = "CMD" if op == "ENTRYPOINT" else "ENTRYPOINT"
                _processo_principal(ctx, rel, numero, op, args,
                                    acompanhado=outro in ops)
            elif op == "RUN" and servico in ("wordpress", "mariadb") and \
                    re.search(r"\b(apt(-get)?|apk)\b[^&;|]*\binstall\b"
                              r"[^&;|]*\bnginx\b", args):
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"{rel}:{numero}: o contentor {servico} instala "
                            "o nginx",
                            f"{rel}:{numero}: the {servico} container "
                            "installs nginx"),
                    why=L(f"O subject: o contentor {servico} tem «only» o "
                          "seu serviço, «without nginx».",
                          f"The subject: the {servico} container has «only» "
                          "its service, «without nginx»."),
                    fix=L("O nginx vive só no contentor do nginx.",
                          "nginx lives only in the nginx container."),
                    file=rel, line=numero,
                ))
    _scripts(ctx)
    return True


def _from(ctx: Ctx, rel: str, numero: int, imagem: str, etapas: set) -> None:
    nome, _, tag = imagem.partition(":")
    nome_base = nome.lower().split("/")[-1]
    if nome.lower() in etapas or nome.lower() == "scratch":
        return
    if "$" in imagem:
        ctx.report.add(Finding(
            severity=Severity.HINT,
            title=L(f"{rel}:{numero}: `FROM {imagem}` vem de uma variável",
                    f"{rel}:{numero}: `FROM {imagem}` comes from a variable"),
            fault=Fault.UNKNOWN,
            why=L("Não consigo ver a versão; confirma que é a penúltima "
                  "estável do Alpine ou do Debian, e nunca `latest`.",
                  "I cannot see the version; check it is the penultimate "
                  "stable Alpine or Debian, and never `latest`."),
            fix="", file=rel, line=numero,
        ))
        return
    if nome_base not in ("alpine", "debian") or "/" in nome:
        ctx.report.add(Finding(
            severity=Severity.FAIL,
            title=L(f"{rel}:{numero}: `FROM {imagem}` é uma imagem pronta",
                    f"{rel}:{numero}: `FROM {imagem}` is a ready-made image"),
            why=L("O subject: os contentores partem do Alpine ou do Debian, "
                  "e é proibido usar imagens prontas ou o DockerHub (Alpine e "
                  "Debian são a excepção).",
                  "The subject: containers start from Alpine or Debian, and "
                  "ready-made images and DockerHub are forbidden (Alpine and "
                  "Debian are the exception)."),
            fix=L(f"Parte de `debian:{DEBIAN_PENULTIMA[1]}` (ou do Alpine) e "
                  "instala o serviço tu.",
                  f"Start from `debian:{DEBIAN_PENULTIMA[1]}` (or Alpine) and "
                  "install the service yourself."),
            file=rel, line=numero,
        ))
        return
    if not tag or tag == "latest":
        ctx.report.add(Finding(
            severity=Severity.FAIL,
            title=L(f"{rel}:{numero}: `FROM {imagem}` usa a `latest`",
                    f"{rel}:{numero}: `FROM {imagem}` uses `latest`"),
            why=L("O subject: «The latest tag is prohibited.» Sem tag, o "
                  "Docker usa a `latest`.",
                  "The subject: «The latest tag is prohibited.» Without a "
                  "tag, Docker uses `latest`."),
            fix=L("Dá a versão: a penúltima estável.",
                  "Give the version: the penultimate stable."),
            file=rel, line=numero,
        ))
        return
    versao = tag.split("-")[0].split(".")[0].lower()
    if nome_base == "debian":
        if versao in DEBIAN_PENULTIMA:
            return
        estavel = versao in DEBIAN_ESTAVEL
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L(f"{rel}:{numero}: `{imagem}` não é a penúltima estável",
                    f"{rel}:{numero}: `{imagem}` is not the penultimate "
                    "stable"),
            why=L(f"Em dezembro de 2026 a estável do Debian é a "
                  f"{DEBIAN_ESTAVEL[0]} ({DEBIAN_ESTAVEL[1]}); a penúltima é "
                  f"a {DEBIAN_PENULTIMA[0]} ({DEBIAN_PENULTIMA[1]}). "
                  + ("Estás na estável." if estavel else ""),
                  f"In December 2026 Debian's stable is "
                  f"{DEBIAN_ESTAVEL[0]} ({DEBIAN_ESTAVEL[1]}); the "
                  f"penultimate is {DEBIAN_PENULTIMA[0]} "
                  f"({DEBIAN_PENULTIMA[1]}). "
                  + ("You are on the stable one." if estavel else "")),
            fix=L(f"Confirma na data da avaliação; hoje seria "
                  f"`debian:{DEBIAN_PENULTIMA[1]}`.",
                  f"Check on the day of the evaluation; today it would be "
                  f"`debian:{DEBIAN_PENULTIMA[1]}`."),
            file=rel, line=numero,
        ))


def _processo_principal(ctx: Ctx, rel: str, numero: int, op: str,
                        args: str, acompanhado: bool = False) -> None:
    texto = args.strip()
    if texto.startswith("["):
        partes = [p.strip().strip("'\"") for p in texto.strip("[]").split(",")]
    else:
        partes = texto.split()
    partes = [p for p in partes if p]
    remendo = next((nome for padrao, nome in REMENDOS
                    if padrao.search(texto)), None)
    so_shell = (len(partes) == 1 and not acompanhado
                and Path(partes[0]).name in ("bash", "sh", "zsh"))
    if remendo or so_shell:
        ctx.report.add(Finding(
            severity=Severity.FAIL,
            title=L(f"{rel}:{numero}: `{op}` mantém o contentor vivo com "
                    f"`{remendo or partes[0]}`",
                    f"{rel}:{numero}: `{op}` keeps the container alive with "
                    f"`{remendo or partes[0]}`"),
            why=L("O subject proíbe os remendos para segurar um contentor: "
                  "«tail -f, bash, sleep infinity, while true».",
                  "The subject forbids hacks that hold a container up: "
                  "«tail -f, bash, sleep infinity, while true»."),
            fix=L("O processo principal é o próprio serviço, em primeiro "
                  "plano: `nginx -g 'daemon off;'`, `php-fpm -F`, "
                  "`mysqld`.",
                  "The main process is the service itself, in the "
                  "foreground: `nginx -g 'daemon off;'`, `php-fpm -F`, "
                  "`mysqld`."),
            file=rel, line=numero,
        ))


def _scripts(ctx: Ctx) -> None:
    """The startup scripts: the subject forbids the same hacks there."""
    raiz = ctx.work / "srcs" / "requirements"
    if not raiz.is_dir():
        return
    for script in sorted(raiz.rglob("*.sh")):
        rel = _rel(ctx, script)
        linhas = script.read_text(errors="replace").splitlines()
        for numero, linha in enumerate(linhas, 1):
            if linha.lstrip().startswith("#"):
                continue
            for padrao, nome in REMENDOS:
                if padrao.search(linha):
                    #: A `while true` with a `break` inside is a wait (for the
                    #: database, for example), not an infinite loop. It stays a warning.
                    corpo = "\n".join(linhas[numero:numero + 20])
                    espera = nome == "while true" and re.search(
                        r"\b(break|exit|return)\b", corpo)
                    ctx.report.add(Finding(
                        severity=Severity.WARN if espera else Severity.FAIL,
                        title=L(f"{rel}:{numero}: `{nome}`",
                                f"{rel}:{numero}: `{nome}`"),
                        why=L("O subject: os contentores não arrancam com um "
                              "ciclo infinito, «this also applies to any "
                              "command used as entrypoint, or used in "
                              "entrypoint scripts».",
                              "The subject: containers must not start with "
                              "an infinite loop, «this also applies to any "
                              "command used as entrypoint, or used in "
                              "entrypoint scripts»."),
                        fix=L("Acaba o script com `exec` do serviço em "
                              "primeiro plano.",
                              "End the script with `exec` of the service in "
                              "the foreground."),
                        file=rel, line=numero, evidence=linha.strip(),
                    ))
                    break


def _falha_compose(ctx: Ctx, pt: str, en: str, why_pt: str, why_en: str,
                   fix_pt: str, fix_en: str,
                   severidade: Severity = Severity.FAIL) -> None:
    ctx.report.add(Finding(
        severity=severidade, title=L(pt, en), why=L(why_pt, why_en),
        fix=L(fix_pt, fix_en), file=ctx.compose_caminho,
    ))


def _porta(porta) -> tuple[str, str]:
    """A `ports:` entry, short (`"443:443"`) or long (`target: 443`), as what
    is published on the host and in the container."""
    if isinstance(porta, dict):
        publicada = str(porta.get("published") or "")
        alvo = str(porta.get("target") or "")
        protocolo = str(porta.get("protocol") or "tcp")
    else:
        texto, _, protocolo = str(porta).partition("/")
        #: Cut only outside `${...}`, which may have a `:` of its own; what
        #: comes before the last two is the address.
        partes = re.findall(r"(?:\$\{[^}]*\}|\[[^\]]*\]|[^:])+", texto)
        alvo = partes[-1] if partes else ""
        publicada = partes[-2] if len(partes) > 1 else ""
        protocolo = protocolo or "tcp"
    return publicada, alvo + ("" if protocolo == "tcp" else f"/{protocolo}")


def fase_compose(ctx: Ctx) -> bool | None:
    if ctx.compose is None:
        ctx.report.leave_out(
            "compose", L("os serviços, a rede, os volumes e as portas",
                         "the services, the network, the volumes and the "
                         "ports",
                         "les services, le réseau, les volumes et les ports"),
            L("não consegui ler o compose", "I could not read the compose",
              "je n'ai pas pu lire le compose"),
            "docker compose config")
        return None
    servicos = _servicos(ctx)
    texto = (ctx.work / ctx.compose_caminho).read_text(errors="replace")
    faltam = [s for s in OBRIGATORIOS if s not in servicos]
    if faltam:
        _falha_compose(
            ctx, "Serviços em falta no compose: " + ", ".join(faltam),
            "Services missing from the compose: " + ", ".join(faltam),
            "O subject pede três contentores: nginx, wordpress (com php-fpm) "
            "e mariadb.",
            "The subject asks for three containers: nginx, wordpress (with "
            "php-fpm) and mariadb.",
            "Dá aos serviços estes nomes.", "Give the services these names.")
    for nome in OBRIGATORIOS:
        conf = servicos.get(nome)
        if not isinstance(conf, dict):
            continue
        imagem = str(conf.get("image") or "")
        if "build" not in conf:
            _falha_compose(
                ctx, f"`{nome}` não tem `build`: a imagem é descarregada",
                f"`{nome}` has no `build`: the image is pulled",
                "O subject: as imagens são construídas por ti, a partir dos "
                "teus Dockerfiles.",
                "The subject: images are built by you, from your own "
                "Dockerfiles.",
                f"`build: requirements/{nome}`",
                f"`build: requirements/{nome}`")
        if imagem:
            base, _, tag = imagem.partition(":")
            if base.split("/")[-1] != nome:
                _falha_compose(
                    ctx, f"A imagem de `{nome}` chama-se `{imagem}`",
                    f"The `{nome}` image is called `{imagem}`",
                    "O subject: «Each Docker image must have the same name "
                    "as its corresponding service.»",
                    "The subject: «Each Docker image must have the same name "
                    "as its corresponding service.»",
                    f"`image: {nome}`", f"`image: {nome}`")
            if tag == "latest":
                _falha_compose(
                    ctx, f"`{nome}` usa a tag `latest`",
                    f"`{nome}` uses the `latest` tag",
                    "O subject: «The latest tag is prohibited.»",
                    "The subject: «The latest tag is prohibited.»",
                    "Tira a tag ou dá outra.", "Drop the tag or use another.")
        else:
            _falha_compose(
                ctx, f"`{nome}` não tem `image:`",
                f"`{nome}` has no `image:`",
                "Sem ela, o compose chama à imagem `<projeto>-" + nome + "`; "
                "o subject quer o nome do serviço.",
                "Without it, compose names the image `<project>-" + nome
                + "`; the subject wants the service name.",
                f"`image: {nome}`", f"`image: {nome}`",
                Severity.WARN)
        if not conf.get("restart"):
            _falha_compose(
                ctx, f"`{nome}` não tem `restart`",
                f"`{nome}` has no `restart`",
                "O subject: «Your containers have to restart in case of a "
                "crash.»",
                "The subject: «Your containers have to restart in case of a "
                "crash.»",
                "`restart: unless-stopped` (ou `always`, `on-failure`).",
                "`restart: unless-stopped` (or `always`, `on-failure`).")
        if str(conf.get("network_mode") or "") == "host" or "links" in conf:
            _falha_compose(
                ctx, f"`{nome}` usa `network_mode: host` ou `links`",
                f"`{nome}` uses `network_mode: host` or `links`",
                "O subject: «using network: host or --link or links: is "
                "forbidden».",
                "The subject: «using network: host or --link or links: is "
                "forbidden».",
                "Liga os serviços por uma rede tua.",
                "Connect the services through your own network.")
        portas = conf.get("ports") or []
        if nome != "nginx" and portas:
            _falha_compose(
                ctx, f"`{nome}` publica portas: {portas}",
                f"`{nome}` publishes ports: {portas}",
                "O subject: o nginx é a única entrada, só pela porta 443.",
                "The subject: nginx is the only entrypoint, via port 443 "
                "only.",
                "Tira o `ports:`; os serviços falam pela rede interna.",
                "Remove `ports:`; services talk over the internal network.")
        if nome == "nginx":
            lidas = [_porta(p) for p in (portas if isinstance(portas, list)
                                         else [portas])]
            #: What a variable holds is only known when the compose is read
            #: with its `.env`.
            por_ver = [f"{h}:{c}" for h, c in lidas if "$" in h + c]
            outras = [f"{h}:{c}" if h else c for h, c in lidas
                      if "$" not in h + c and (h, c) != ("443", "443")]
            if por_ver:
                ctx.report.leave_out(
                    "compose", L("as portas do nginx: ", "nginx's ports: ",
                                 "les ports de nginx : ")
                    + ", ".join(por_ver),
                    L("vêm de variáveis", "they come from variables",
                      "ils viennent de variables"), "docker compose config")
            if outras:
                _falha_compose(
                    ctx, f"O nginx publica outras portas além da 443: {outras}",
                    f"nginx publishes ports other than 443: {outras}",
                    "O subject: «via the port 443 only».",
                    "The subject: «via the port 443 only».",
                    "`ports: [\"443:443\"]`", "`ports: [\"443:443\"]`")
            elif not portas:
                _falha_compose(
                    ctx, "O nginx não publica a porta 443",
                    "nginx does not publish port 443",
                    "Sem ela o site não se abre de fora.",
                    "Without it the site cannot be reached from outside.",
                    "`ports: [\"443:443\"]`", "`ports: [\"443:443\"]`")
        for volume in conf.get("volumes") or []:
            fonte = (str(volume).split(":")[0] if not isinstance(volume, dict)
                     else str(volume.get("source") or ""))
            tipo = volume.get("type") if isinstance(volume, dict) else None
            if tipo == "bind" or fonte.startswith(("/", ".", "~", "$")):
                _falha_compose(
                    ctx, f"`{nome}` monta uma pasta do host: `{fonte}`",
                    f"`{nome}` mounts a host folder: `{fonte}`",
                    "O subject: os dois armazenamentos são volumes com nome "
                    "— «Bind mounts are not allowed for these volumes».",
                    "The subject: both storages are named volumes — «Bind "
                    "mounts are not allowed for these volumes».",
                    "Declara um volume com nome no topo do compose, com "
                    "`driver_opts` a apontar para `/home/<login>/data`.",
                    "Declare a named volume at the top of the compose, with "
                    "`driver_opts` pointing to `/home/<login>/data`.")
    if "network_mode: host" in texto or re.search(r"^\s*network:\s*host",
                                                   texto, re.M):
        _falha_compose(
            ctx, "O compose usa a rede do host",
            "The compose uses the host network",
            "O subject: «using network: host ... is forbidden».",
            "The subject: «using network: host ... is forbidden».",
            "Declara uma rede tua em `networks:`.",
            "Declare your own network under `networks:`.")
    if not ctx.compose.get("networks"):
        _falha_compose(
            ctx, "O compose não declara uma rede",
            "The compose declares no network",
            "O subject: «The network line must be present in your "
            "docker-compose.yml file.»",
            "The subject: «The network line must be present in your "
            "docker-compose.yml file.»",
            "`networks:` no topo, e em cada serviço.",
            "`networks:` at the top, and in each service.")
    volumes = ctx.compose.get("volumes") or {}
    if not isinstance(volumes, dict) or len(volumes) < 2:
        _falha_compose(
            ctx, "Faltam os dois volumes com nome",
            "The two named volumes are missing",
            "O subject: um volume para a base de dados do WordPress e outro "
            "para os ficheiros do site, ambos volumes com nome.",
            "The subject: one volume for the WordPress database and another "
            "for the site files, both named volumes.",
            "Declara-os em `volumes:` no topo do compose.",
            "Declare them under `volumes:` at the top of the compose.")
    else:
        for nome, conf in volumes.items():
            opts = (conf or {}).get("driver_opts") if isinstance(
                conf, dict) else None
            device = str((opts or {}).get("device") or "")
            if not re.search(r"/home/[^/]+/data", device) and \
                    "${" not in device:
                _falha_compose(
                    ctx, f"O volume `{nome}` não guarda em /home/<login>/data",
                    f"Volume `{nome}` does not store in /home/<login>/data",
                    "O subject: os dados dos volumes ficam em "
                    "`/home/login/data` no host, com o teu login.",
                    "The subject: the volume data ends up in "
                    "`/home/login/data` on the host, with your login.",
                    "`driver_opts: {type: none, o: bind, device: "
                    "/home/<login>/data/" + str(nome) + "}`",
                    "`driver_opts: {type: none, o: bind, device: "
                    "/home/<login>/data/" + str(nome) + "}`",
                    Severity.WARN)
    if "secrets" not in ctx.compose:
        ctx.report.add(Finding(
            severity=Severity.HINT,
            title=L("Sem Docker secrets", "No Docker secrets"),
            fault=Fault.UNKNOWN,
            why=L("Não é obrigatório, mas o subject recomenda-os com força "
                  "para as passwords, e o README tem de comparar secrets com "
                  "variáveis de ambiente.",
                  "Not mandatory, but the subject strongly recommends them "
                  "for passwords, and the README must compare secrets with "
                  "environment variables."),
            fix="",
        ))
    return True


def fase_nginx(ctx: Ctx) -> bool | None:
    pasta = ctx.work / "srcs" / "requirements" / "nginx"
    if not pasta.is_dir():
        return None
    protocolos: list[tuple[str, int, str]] = []
    for conf in sorted(p for p in pasta.rglob("*") if p.is_file()
                       and p.name != "Dockerfile"):
        try:
            texto = conf.read_text(errors="replace")
        except OSError:
            continue
        for numero, linha in enumerate(texto.splitlines(), 1):
            m = re.search(r"ssl_protocols\s+([^;]+);", linha)
            if m and not linha.lstrip().startswith("#"):
                protocolos.append((_rel(ctx, conf), numero, m.group(1)))
    if not protocolos:
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("Não encontrei `ssl_protocols` na configuração do nginx",
                    "I found no `ssl_protocols` in the nginx configuration"),
            why=L("O subject: o nginx só com TLSv1.2 ou TLSv1.3. Sem a "
                  "directiva, depende da versão do nginx.",
                  "The subject: nginx with TLSv1.2 or TLSv1.3 only. Without "
                  "the directive, it depends on the nginx version."),
            fix="ssl_protocols TLSv1.2 TLSv1.3;",
        ))
        return True
    for rel, numero, valor in protocolos:
        velhos = [p for p in valor.split()
                  if p not in ("TLSv1.2", "TLSv1.3")]
        if velhos:
            ctx.report.add(Finding(
                severity=Severity.FAIL,
                title=L(f"{rel}:{numero}: o nginx aceita {' '.join(velhos)}",
                        f"{rel}:{numero}: nginx accepts {' '.join(velhos)}"),
                why=L("O subject: «NGINX with TLSv1.2 or TLSv1.3 only».",
                      "The subject: «NGINX with TLSv1.2 or TLSv1.3 only»."),
                fix="ssl_protocols TLSv1.2 TLSv1.3;",
                file=rel, line=numero,
            ))
    return True


def fase_admin(ctx: Ctx) -> bool:
    """The WordPress administrator without «admin» in the name."""
    fontes = [p for p in (ctx.source / "srcs" / ".env",
                          ctx.source / "secrets" / "credentials.txt")
              if p.is_file()]
    for p in fontes:
        for chave, valor in _valores_env(p.read_text(errors="replace")
                                         ).items():
            if re.search(r"ADMIN", chave, re.I) and re.search(
                    r"(USER|LOGIN|NAME)", chave, re.I) and \
                    not re.search(r"(PASS|MAIL)", chave, re.I) and \
                    re.search(r"admin", valor, re.I):
                ctx.report.add(Finding(
                    severity=Severity.FAIL,
                    title=L(f"O administrador do WordPress chama-se "
                            f"`{valor}`",
                            f"The WordPress administrator is called "
                            f"`{valor}`"),
                    why=L("O subject: o nome do administrador não pode conter "
                          "admin/Admin ou administrator/Administrator.",
                          "The subject: the administrator's username can't "
                          "contain admin/Admin or administrator/"
                          "Administrator."),
                    fix=L("Escolhe outro nome (e confirma que há dois "
                          "utilizadores na base de dados).",
                          "Pick another name (and check there are two users "
                          "in the database)."),
                    file=p.relative_to(ctx.source).as_posix(),
                ))
    env = ctx.source / "srcs" / ".env"
    if not env.is_file():
        ctx.report.add(Finding(
            severity=Severity.WARN,
            title=L("Não há `srcs/.env` nesta pasta",
                    "There is no `srcs/.env` in this folder"),
            why=L("O subject torna-o obrigatório («mandatory to use a .env "
                  "file»). Se o tens fora do git, como deve ser, cria-o antes "
                  "da avaliação: o `make` precisa dele.",
                  "The subject makes it mandatory («mandatory to use a .env "
                  "file»). If you keep it out of git, as you should, create "
                  "it before the evaluation: `make` needs it."),
            fix=L("Explica no DEV_DOC.md como o criar.",
                  "Explain in DEV_DOC.md how to create it."),
        ))
    else:
        dominio = _valores_env(env.read_text(errors="replace")).get(
            "DOMAIN_NAME", "")
        if dominio and not dominio.endswith(".42.fr"):
            ctx.report.add(Finding(
                severity=Severity.WARN,
                title=L(f"O domínio é `{dominio}`",
                        f"The domain is `{dominio}`"),
                why=L("O subject: o domínio é `login.42.fr`, com o teu login.",
                      "The subject: the domain is `login.42.fr`, with your "
                      "login."),
                fix="DOMAIN_NAME=<login>.42.fr",
                file="srcs/.env",
            ))
    return True


#: What Inception's README must compare, besides the usual sections.
COMPARACOES = (
    (("virtual machine", "docker"), "Virtual Machines vs Docker"),
    (("secret", "environment variable"), "Secrets vs Environment Variables"),
    (("docker network", "host network"), "Docker Network vs Host Network"),
    (("volume", "bind mount"), "Docker Volumes vs Bind Mounts"),
)


def fase_documentos(ctx: Ctx) -> bool:
    readme = ctx.work / "README.md"
    if readme.is_file():
        texto = readme.read_text(errors="replace")
        baixo = texto.lower()
        primeira = next((l for l in texto.splitlines() if l.strip()), "")
        faltam = [nome for nome in ("Description", "Instructions",
                                    "Resources")
                  if nome.lower() not in baixo]
        faltam += [nome for chaves, nome in COMPARACOES
                   if not all(c in baixo for c in chaves)]
        if not re.match(r"^\s*[*_].*42 curriculum.*[*_]\s*$", primeira, re.I):
            faltam.insert(0, L("a primeira linha em itálico",
                               "the first line in italics"))
        if faltam:
            ctx.report.add(Finding(
                severity=Severity.WARN,
                title=L("O README não tem: " + ", ".join(faltam),
                        "The README lacks: " + ", ".join(faltam)),
                why=L("O subject: a linha «This project has been created as "
                      "part of the 42 curriculum by …» em itálico, "
                      "Description, Instructions, Resources (com o uso de "
                      "IA), e as quatro comparações.",
                      "The subject: the line «This project has been created "
                      "as part of the 42 curriculum by …» in italics, "
                      "Description, Instructions, Resources (with the use of "
                      "AI), and the four comparisons."),
                fix=L("Acrescenta o que falta, em inglês.",
                      "Add what is missing, in English."),
                file="README.md",
            ))
    makefile = ctx.work / "Makefile"
    if makefile.is_file() and ctx.compose_caminho:
        texto = makefile.read_text(errors="replace")
        if "docker-compose" not in texto and "compose" not in texto:
            ctx.report.add(Finding(
                severity=Severity.WARN,
                title=L("O Makefile não chama o docker compose",
                        "The Makefile does not call docker compose"),
                why=L("O subject: os Dockerfiles são chamados no "
                      "docker-compose.yml pelo Makefile.",
                      "The subject: the Dockerfiles are called in "
                      "docker-compose.yml by the Makefile."),
                fix=f"docker compose -f {ctx.compose_caminho} up -d --build",
                file="Makefile",
            ))
    return True


def fase_auditoria(ctx: Ctx) -> None:
    from .project import audit_script

    script = audit_script(ctx.subject)
    if script is not None:
        ctx.report.add(Finding(
            severity=Severity.HINT,
            title=L("O resto verifica-se dentro da VM",
                    "The rest is checked inside the VM"),
            fault=Fault.UNKNOWN,
            why=L("Os contentores a arrancar, o TLS, o site em login.42.fr, "
                  "os volumes em /home/login/data e os dois utilizadores do "
                  "WordPress só se vêem com a stack a correr.",
                  "The containers starting, TLS, the site at login.42.fr, "
                  "the volumes in /home/login/data and the two WordPress "
                  "users can only be seen with the stack running."),
            fix=L(f"Com o `make` feito, corre na VM:\n    bash {script.name}"
                  f"\nO caminho é: {script}",
                  f"With `make` done, run in the VM:\n    bash {script.name}"
                  f"\nThe path is: {script}"),
        ))
    ctx.report.leave_out(
        "audit", L("os contentores a correr: TLS, site, volumes, utilizadores",
                   "the containers running: TLS, site, volumes, users",
                   "les conteneurs en marche : TLS, site, volumes, "
                   "utilisateurs"),
        L("aqui só leio os ficheiros", "here I only read the files",
          "ici je ne lis que les fichiers"),
        f"bash {script.name}" if script is not None else "")
    return None


PIPELINE = (
    ("entregáveis", fase_entregaveis, True),
    ("credenciais", fase_credenciais, False),
    ("dockerfiles", fase_dockerfiles, False),
    ("compose", fase_compose, False),
    ("nginx", fase_nginx, False),
    ("admin", fase_admin, False),
    ("documentos", fase_documentos, False),
    ("auditoria", fase_auditoria, False),
)

#: No container is started here. What this pipeline has to show is what it read
#: in the compose, that has most of what the subject asks for.
PROOF = frozenset({"compose"})

PHASE_IDS = {
    "entregáveis": "deliverables",
    "credenciais": "credentials",
    "dockerfiles": "dockerfiles",
    "compose": "compose",
    "nginx": "nginx",
    "admin": "admin",
    "documentos": "docs",
    "auditoria": "audit",
}

PHASE_HELP = {
    "credentials": ("passwords no repositório (o subject chumba por isso)",
                    "passwords in the repository (the subject fails you "
                    "for it)"),
    "dockerfiles": ("FROM Alpine/Debian com versão, sem passwords nem "
                    "tail -f", "FROM Alpine/Debian with a version, no "
                    "passwords or tail -f"),
    "compose": ("serviços, build, restart, rede, volumes com nome, portas",
                "services, build, restart, network, named volumes, ports"),
    "nginx": ("só TLSv1.2 e TLSv1.3", "TLSv1.2 and TLSv1.3 only"),
    "admin": ("administrador do WordPress sem «admin»; o .env e o domínio",
              "WordPress admin without «admin»; the .env and the domain"),
    "docs": ("README com as quatro comparações; Makefile chama o compose",
             "README with the four comparisons; Makefile calls compose"),
    "audit": ("o script para correr dentro da VM",
              "the script to run inside the VM"),
}


def avalia(source: Path, subject, report: Report, *, only=None,
           skip=frozenset(), fail_fast=False, avisa=None) -> Report:
    from .project import run_phases
    from .sandbox import Sandbox

    caixa = Sandbox(Path(source))
    with caixa as work:
        caixa.explica(report)
        ctx = Ctx(subject=subject, source=Path(source), work=work,
                  report=report)
        run_phases(PIPELINE, PHASE_IDS, ctx, report, proof=PROOF, only=only,
                   skip=skip, fail_fast=fail_fast, avisa=avisa)
    return report
