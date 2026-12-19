"""Isolamento da execução de respostas.

Porque existe: medimos, em 2026-11-30, que uma resposta a um exercício de shell
conseguia apagar um ficheiro fora da pasta de trabalho, e que `$HOME` apontava
para a pasta pessoal real. Numa ferramenta feita para quem está a aprender `rm`,
isso significa que experimentar podia destruir o trabalho da própria pessoa.

Dois níveis, escolhidos automaticamente:

**JAILED** — com `bubblewrap` (`bwrap`), que funciona sem root. O sistema entra
só de leitura, a pasta de trabalho é a única coisa escrevível, `HOME` aponta para
lá, e não há rede. É isolamento a sério, garantido pelo kernel.

**REDIRECTED** — sem `bwrap`. Redireciona `HOME` e `TMPDIR` para a sandbox e
recusa respostas com padrões claramente destrutivos fora dela: comandos como
`rm`/`dd`/`chmod` sobre caminhos absolutos ou `~`, escrita por redireção
(`echo x > /home/.../.bashrc`) e `find ... -delete` para fora da pasta. É uma
rede de segurança, **não** uma fronteira: a indireção por variáveis
(`R=rm; $R -rf /`) ou por um interpretador (`python3 -c "os.remove(...)"`)
escapa, e não há forma de a apanhar por padrões sem recusar respostas válidas.
Quem quiser escapar, escapa. Está documentado assim de propósito, porque uma
falsa sensação de segurança é pior do que nenhuma — o isolamento a sério é o
`bwrap`.
"""

from __future__ import annotations

from .idioma import L

import re
import shutil
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

#: Caminhos do sistema que a resposta precisa de ver, só de leitura.
_SYSTEM_PATHS = ("/usr", "/etc", "/bin", "/sbin", "/lib", "/lib32", "/lib64")


class Isolation(Enum):
    JAILED = "isolado pelo kernel (bwrap)"
    REDIRECTED = "HOME redirecionado e padrões recusados"

    @property
    def is_real(self) -> bool:
        return self is Isolation.JAILED


def available() -> Isolation:
    return Isolation.JAILED if shutil.which("bwrap") else Isolation.REDIRECTED


# ---------------------------------------------------------------------------
#  Rede de segurança para quando não há bwrap
# ---------------------------------------------------------------------------

# Comandos destrutivos apontados a um caminho absoluto ou ao ~.
_DANGEROUS = re.compile(
    r"""
    \b(rm|rmdir|mv|dd|shred|truncate|chmod|chown|mkfs|ln)\b   # comando
    [^;&|\n]*?                                                 # opções
    (?:
        # Caminho absoluto ou ~, precedido de espaço OU de `=`. O `=` é
        # necessário para apanhar `dd of=/dev/sda`, que escapava à primeira
        # versão deste padrão — um teste apanhou-o. `/tmp/` já não está
        # excluído: em REDIRECTED o /tmp é partilhado com outras sessões e um
        # `rm -rf /tmp/...` apaga o scratch delas (V5 dos ataques).
        [\s=](?:~|/(?!dev/null|proc/|sys/))
      | [\s=]\$HOME\b
    )
    """,
    re.VERBOSE,
)

# Escrita por redireção (`>`/`>>`) para um caminho absoluto ou ~, sem precisar
# de nenhum comando da lista acima — era o pior furo da V4: um `echo x >
# /home/.../.bashrc` ou `> /home/.../.ssh/authorized_keys` passava inteiro.
# `> /dev/null`, `2>/dev/null`, `>&2` e `>/dev/stdout` ficam de fora.
#: Exige-se que o alvo seja mesmo um caminho (ao menos um caractere a seguir),
#: senão um `> /` literal dentro de um `sed 's/^/> /'` era tomado por redireção
#: — um teste com as 50 soluções apanhou esse falso positivo.
_REDIRECAO = re.compile(
    r">>?\s*['\"]?"
    r"(?:~[^\s;&|]|\$HOME\b"
    r"|/(?!dev/(?:null|std(?:out|err)|fd/)|proc/|sys/)[^\s;&|'\"])"
)

# `find` sobre um caminho absoluto ou ~ que apaga ou corre algo destrutivo.
# `find . -delete` (dentro da sandbox) e `find . -exec cat` não são apanhados:
# exige-se caminho de fora e uma acção que estraga.
_FIND_DESTRUTIVO = re.compile(
    r"\bfind\b[^;&|\n]*?[\s](?:~|\$HOME\b|/(?!dev/|proc/|sys/))"
    r"[^;&|\n]*?\s-(?:delete\b|exec(?:dir)?\s+"
    r"(?:rm|rmdir|shred|mv|dd|truncate|chmod|chown)\b)"
)

_FORK_BOMB = re.compile(r":\s*\(\s*\)\s*\{.*\|.*&.*\}\s*;?\s*:")


@dataclass(frozen=True, slots=True)
class Refusal:
    """A resposta foi recusada antes de correr."""

    reason: str
    fix: str


def _recusa_fora_da_pasta(trecho: str) -> Refusal:
    """A mesma recusa, venha ela de um comando, de uma redireção ou de um find."""
    return Refusal(
        reason=(
            L(f"A tua resposta mexe em caminhos fora da pasta do exercício "
            f"({trecho!r}).",
                f"Your answer touches paths outside the exercise folder "
                f"({trecho!r}).")
        ),
        fix=(
            L("Os exercícios trabalham sempre na pasta actual. Usa nomes "
            "relativos, sem `/` no início e sem `~`. "
            "Instala o `bubblewrap` para o ft42 isolar a execução de verdade "
            "e deixar de precisar desta verificação.",
                "Exercises always work in the current folder. Use relative "
                "names, with no leading `/` and no `~`. Install `bubblewrap` so "
                "ft42 truly isolates execution and no longer needs this check.")
        ),
    )


def screen(answer: str) -> Refusal | None:
    """Recusa o que é obviamente perigoso. Só usado em modo REDIRECTED.

    Deliberadamente conservador: prefere recusar algo inofensivo a deixar passar
    um `rm -rf ~`. Em troca, explica sempre o porquê, para não parecer arbitrário.

    Não é uma fronteira, e não finge sê-lo: a indireção por variáveis
    (`R=rm; $R -rf /`) ou por interpretadores (`python3 -c "os.remove(...)"`)
    não é capturável por padrões sem recusar respostas válidas. O que fecha
    isso é o `bwrap`. O que esta rede apanha é o acidente e o ataque directo:
    comandos destrutivos, escrita por redireção e `find ... -delete` para fora
    da pasta.
    """
    if _FORK_BOMB.search(answer):
        return Refusal(
            reason=L("Isto parece uma fork bomb.",
                "This looks like a fork bomb."),
            fix=L("Nenhum exercício precisa disso. Escreve a resposta ao enunciado.",
                "No exercise needs that. Write the answer to the statement."),
        )
    for padrao in (_DANGEROUS, _REDIRECAO, _FIND_DESTRUTIVO):
        match = padrao.search(answer)
        if match:
            return _recusa_fora_da_pasta(match.group(0).strip())
    return None


# ---------------------------------------------------------------------------
#  Construção do comando
# ---------------------------------------------------------------------------


def build_command(
    script: Path,
    workdir: Path,
    args: tuple[str, ...] = (),
    mode: Isolation | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Comando e ambiente para correr `script` com `workdir` como pasta de trabalho.

    O ambiente é fixo nos dois modos. Sem isso, o `ls` muda de formato com as
    cores e o `sort` muda de ordem com o locale, e a comparação com o oráculo
    deixa de ser fiável.
    """
    mode = mode or available()
    env = {
        "LC_ALL": "C",
        "LANG": "C",
        "TERM": "dumb",
        "NO_COLOR": "1",
        "COLUMNS": "80",
        "PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
    }

    if mode is Isolation.REDIRECTED:
        # `~` e `$HOME` passam a apontar para dentro da sandbox, por isso um
        # `rm -rf ~` destrói apenas a pasta descartável do exercício.
        env["HOME"] = str(workdir)
        env["TMPDIR"] = str(workdir)
        return ["bash", str(script), *args], env

    command = ["bwrap"]
    for path in _SYSTEM_PATHS:
        source = Path(path)
        if not source.exists():
            continue
        if source.is_symlink():
            # Em Ubuntu, /bin e /lib são links para dentro de /usr. Montá-los
            # como pastas falha; recria-se o link.
            command += ["--symlink", str(source.readlink()), path]
        else:
            command += ["--ro-bind", path, path]

    command += [
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        # A pasta de trabalho é a ÚNICA coisa escrevível.
        "--bind", str(workdir), str(workdir),
        "--ro-bind", str(script), "/tmp/resposta.sh",
        "--chdir", str(workdir),
        "--setenv", "HOME", str(workdir),
        "--setenv", "TMPDIR", str(workdir),
        "--unshare-all",       # sem rede, sem pids, sem IPC do sistema
        "--die-with-parent",   # o ft42 morre, isto morre com ele
        "--new-session",       # impede truques com o terminal
        "bash", "/tmp/resposta.sh", *args,
    ]
    return command, env


def envolve(
    argv: list[str],
    gravavel: Path,
    so_leitura: tuple[Path, ...] = (),
    mode: Isolation | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Qualquer comando (não só um script de bash), isolado.

    É o que corre o `make` de um projeto, os binários dos testes e os
    exemplos de Python: código que pode ser de outra pessoa. O sistema entra
    só de leitura, sem rede, e `gravavel` (a cópia do projeto) é a única
    pasta escrevível. `so_leitura` acrescenta pastas para ler (os pacotes de
    Python instalados com `--user`, por exemplo).

    Sem `bwrap`, fica o que há: o ambiente limpo e o `HOME` dentro da cópia.
    """
    mode = mode or available()
    gravavel = Path(gravavel).resolve()
    env = {
        "LC_ALL": "C.UTF-8",
        "LANG": "C.UTF-8",
        "TERM": "dumb",
        "NO_COLOR": "1",
        "PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(gravavel),
        "TMPDIR": str(gravavel),
    }
    if mode is Isolation.REDIRECTED:
        return list(argv), env

    command = ["bwrap"]
    for path in _SYSTEM_PATHS:
        source = Path(path)
        if not source.exists():
            continue
        if source.is_symlink():
            command += ["--symlink", str(source.readlink()), path]
        else:
            command += ["--ro-bind", path, path]
    command += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    for extra in so_leitura:
        extra = Path(extra).resolve()
        if extra.exists() and not str(extra).startswith(_SYSTEM_PATHS):
            command += ["--ro-bind", str(extra), str(extra)]
    command += [
        "--bind", str(gravavel), str(gravavel),
        "--chdir", str(gravavel),
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        *argv,
    ]
    return command, env


def describe() -> str:
    """Uma linha para o `ft42 doctor`."""
    mode = available()
    if mode.is_real:
        return L("execução isolada pelo kernel (bwrap): o teu sistema está protegido",
            "execution isolated by the kernel (bwrap): your system is protected")
    return (
        L("execução NÃO isolada: instala o `bubblewrap` "
        "(`sudo apt install bubblewrap`) para o ft42 proteger o teu sistema",
            "execution NOT isolated: install `bubblewrap` "
            "(`sudo apt install bubblewrap`) so ft42 can protect your system")
    )
