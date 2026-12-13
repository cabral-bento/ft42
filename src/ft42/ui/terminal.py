"""O terminal como ecrã de aplicação, e não como rolo de papel.

Antes, cada ecrã era impresso a seguir ao anterior com um «limpar» pelo meio:
o terminal guardava tudo no histórico, a roda do rato trazia os ecrãs antigos
de volta, e as setas escreviam `^[[A` em vez de voltar ao comando anterior.

Três coisas mudam isso, e só quando se está mesmo num terminal (numa pipe ou
num teste, tudo continua como estava):

- **O ecrã alternativo** (`\\x1b[?1049h`), o mesmo do `vim`, do `less` e do
  `htop`. Abre-se ao entrar e fecha-se ao sair, e o terminal volta exactamente
  como estava. Não há histórico para onde rolar: o que passou, passou.
- **O `readline`**: setas para os lados mexem o cursor dentro do que se está a
  escrever, setas para cima e para baixo percorrem o que já se escreveu. O
  histórico fica em `~/.ft42/historico`, entre sessões.
- **A altura**: um ecrã que não cabe na janela é cortado, e `n`/`a` mostram o
  resto. Sem isto, o que passasse da altura rolava para fora do topo.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

HISTORICO = Path.home() / ".ft42" / "historico"
#: Quantas entradas se guardam. Chega para uma semana de exercícios.
TAMANHO_HISTORICO = 1000

ENTRAR = "\x1b[?1049h\x1b[H"
SAIR = "\x1b[?1049l"
LIMPAR = "\x1b[H\x1b[2J"

_ANSI = re.compile(r"(\x1b\[[0-9;]*m)")


def interativo() -> bool:
    """Se há uma pessoa do outro lado: entrada e saída num terminal."""
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def altura() -> int:
    return shutil.get_terminal_size((80, 24)).lines


class Ecra:
    """Abre e fecha o ecrã de aplicação. Usa-se com `with`.

    O `__exit__` corre sempre — Ctrl-C, erro, ou sair normal — por isso o
    terminal nunca fica preso no ecrã alternativo.
    """

    def __init__(self, ativo: bool) -> None:
        self.ativo = ativo
        self.readline = None

    def __enter__(self) -> "Ecra":
        if self.ativo:
            sys.stdout.write(ENTRAR)
            sys.stdout.flush()
        self.readline = _prepara_readline() if self.ativo else None
        return self

    def __exit__(self, *_exc) -> None:
        if self.readline is not None:
            try:
                HISTORICO.parent.mkdir(parents=True, exist_ok=True)
                self.readline.write_history_file(HISTORICO)
            except OSError:
                pass
        if self.ativo:
            sys.stdout.write(SAIR)
            sys.stdout.flush()


def _prepara_readline():
    """Liga as setas e o histórico. Sem `readline` (Windows), segue sem eles."""
    try:
        import readline
    except ImportError:
        return None
    readline.set_history_length(TAMANHO_HISTORICO)
    try:
        readline.read_history_file(HISTORICO)
    except OSError:
        pass
    return readline


def prompt_para_readline(prompt: str) -> str:
    """Marca as cores do prompt como invisíveis para o `readline`.

    O `readline` conta cada byte do prompt como uma coluna. Os códigos de cor
    ocupam bytes e zero colunas, e sem estas marcas (`\\001`…`\\002`) o cursor
    ficava desalinhado: a seta para a esquerda parava no sítio errado, e uma
    linha longa reescrevia-se por cima do prompt.
    """
    return _ANSI.sub("\x01\\1\x02", prompt)


def esquece_teclas(texto: str) -> None:
    """Uma tecla de uma letra (`v`, `1`, `n`) não vai para o histórico.

    A seta para cima serve para voltar a uma resposta ou a uma procura, não
    para percorrer cinquenta `v` e `enter`. Também não se guarda duas vezes
    seguidas a mesma linha.
    """
    try:
        import readline
    except ImportError:
        return
    n = readline.get_current_history_length()
    if not n:
        return
    ultima = readline.get_history_item(n)
    curta = len(texto.strip()) <= 1
    repetida = n >= 2 and readline.get_history_item(n - 1) == ultima
    if ultima == texto and (curta or repetida):
        readline.remove_history_item(n - 1)


def le(prompt: str) -> str | None:
    """Lê uma linha. `None` quando a pessoa interrompe (Ctrl-C ou Ctrl-D)."""
    try:
        texto = input(prompt_para_readline(prompt) if interativo() else prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    esquece_teclas(texto)
    return texto


class Janela:
    """Corta o corpo de um ecrã à altura do terminal.

    O cabeçalho e a barra de teclas ficam sempre; o meio mostra uma fatia, e
    uma linha diz que fatia é e como ver o resto. A posição guarda-se por ecrã:
    voltar a um ecrã volta ao sítio onde se estava.
    """

    def __init__(self) -> None:
        self.inicio: dict[int, int] = {}
        self.fim: dict[int, bool] = {}

    def corta(self, ecra_id: int, corpo: list[str], cabem: int,
              indicador) -> tuple[list[str], bool]:
        """A fatia do corpo que cabe, e se havia mais do que isso.

        `indicador(primeira, ultima, total)` devolve a linha que diz onde se
        está; ocupa uma das linhas que cabem.
        """
        if cabem < 3 or len(corpo) <= cabem:
            self.inicio.pop(ecra_id, None)
            self.fim[ecra_id] = True
            return corpo, False
        visiveis = cabem - 1
        inicio = self.inicio.get(ecra_id, 0)
        inicio = max(0, min(inicio, len(corpo) - visiveis))
        self.inicio[ecra_id] = inicio
        fatia = corpo[inicio:inicio + visiveis]
        fim = min(inicio + visiveis, len(corpo))
        self.fim[ecra_id] = fim >= len(corpo)
        return fatia + [indicador(inicio + 1, fim, len(corpo))], True

    def no_fim(self, ecra_id: int) -> bool:
        """Se a fatia mostrada já é a última (ou se não houve corte)."""
        return self.fim.get(ecra_id, True)

    def no_topo(self, ecra_id: int) -> bool:
        return self.inicio.get(ecra_id, 0) == 0

    def avanca(self, ecra_id: int, passo: int) -> None:
        self.inicio[ecra_id] = self.inicio.get(ecra_id, 0) + passo

    def recua(self, ecra_id: int, passo: int) -> None:
        self.inicio[ecra_id] = max(0, self.inicio.get(ecra_id, 0) - passo)
