#!/bin/bash
#  Instalador do ft42.
#
#  Não copia nada: faz uma ligação simbólica para onde o repositório já está.
#  Assim um `git pull` actualiza a ferramenta e não há duas cópias a divergir.
#
#  A ligação vai para `~/.local/bin`, e não um alias no `.bashrc`, por uma
#  razão que custou uma instalação: um alias só existe numa shell interactiva
#  de bash ou zsh. Não existe no fish, nem num script, nem num Makefile, nem
#  no `xargs`, nem noutro emulador de terminal. Quem usa fish instalava e o
#  comando não aparecia. Uma ligação em `~/.local/bin` funciona em todos.

set -eu

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ALVO="$RAIZ/bin/ft42"
DESTINO="${FT42_BINDIR:-$HOME/.local/bin}"
LIGACAO="$DESTINO/ft42"

echo "ft42 in $RAIZ"
echo

# -- o que falta --------------------------------------------------------------

falta=()
for ferramenta in bash cc make python3; do
	command -v "$ferramenta" >/dev/null || falta+=("$ferramenta")
done
if [ ${#falta[@]} -gt 0 ]; then
	echo "Missing and required: ${falta[*]}"
	exit 1
fi

python3 - <<'PY' || { echo "ft42 needs Python 3.10 or newer."; exit 1; }
import sys
raise SystemExit(0 if sys.version_info >= (3, 10) else 1)
PY

recomendado=()
for ferramenta in norminette valgrind bwrap git; do
	command -v "$ferramenta" >/dev/null || recomendado+=("$ferramenta")
done
if [ ${#recomendado[@]} -gt 0 ]; then
	echo "Recommended, not required: ${recomendado[*]}"
	pacotes=()
	for ferramenta in "${recomendado[@]}"; do
		case "$ferramenta" in
			norminette) ;;  # not in apt, which then refuses the whole line
			bwrap) pacotes+=(bubblewrap) ;;
			*) pacotes+=("$ferramenta") ;;
		esac
	done
	if [ ${#pacotes[@]} -gt 0 ]; then
		echo "  sudo apt install ${pacotes[*]}"
	fi
	if [[ " ${recomendado[*]} " == *" norminette "* ]]; then
		echo "  pipx install norminette"
	fi
	echo "  (bubblewrap isolates the code that runs: without it, code that"
	echo "   wants to can write outside its folder, in your home too)"
	echo
fi

# -- a ligação ----------------------------------------------------------------

[ -x "$ALVO" ] || chmod +x "$ALVO"
mkdir -p "$DESTINO"

if [ -L "$LIGACAO" ]; then
	antigo="$(readlink -f "$LIGACAO" 2>/dev/null || true)"
	if [ "$antigo" = "$(readlink -f "$ALVO")" ]; then
		echo "already linked: $LIGACAO"
	else
		ln -sfn "$ALVO" "$LIGACAO"
		echo "link updated: $LIGACAO"
		echo "  (it pointed to ${antigo:-a place that no longer exists})"
	fi
elif [ -e "$LIGACAO" ]; then
	echo "There is a file at $LIGACAO that is not a link. Leaving it alone."
	echo "Move it out of the way and run this again."
	exit 1
else
	ln -s "$ALVO" "$LIGACAO"
	echo "linked: $LIGACAO -> $ALVO"
fi

# -- o alias de antes ---------------------------------------------------------
#
#  A primeira versão deste instalador escrevia um `alias ft42=...` no .bashrc e
#  no .zshrc. Isso tinha dois defeitos: não funciona no fish nem em scripts, e
#  um alias **ganha ao PATH** — quando o repositório mudou de pasta, o alias
#  ficou a apontar para um caminho que já não existia e o comando deixou de
#  funcionar, apesar de a ligação estar certa. Por isso tira-se.

for ficheiro in "$HOME/.bashrc" "$HOME/.zshrc"; do
	[ -f "$ficheiro" ] || continue
	grep -q "alias ft42=" "$ficheiro" || continue
	cp "$ficheiro" "$ficheiro.ft42-antes"
	python3 - "$ficheiro" <<'PY'
import sys
from pathlib import Path

alvo = Path(sys.argv[1])
linhas = alvo.read_text().splitlines(keepends=True)
fora, i = [], 0
while i < len(linhas):
    if linhas[i].strip() == "# ft42" and i + 1 < len(linhas) \
            and "alias ft42=" in linhas[i + 1]:
        i += 2
        while fora and fora[-1].strip() == "":
            fora.pop()
        continue
    if "alias ft42=" in linhas[i]:
        i += 1
        continue
    fora.append(linhas[i])
    i += 1
alvo.write_text("".join(fora))
PY
	echo "removed the old alias from $(basename "$ficheiro")"
	echo "  (an alias wins over PATH, and that one pointed to the old folder)"
	echo "  (copy of the file in $(basename "$ficheiro").ft42-antes)"
done

# -- o PATH -------------------------------------------------------------------
#
#  Ter a ligação não basta: a pasta tem de estar no PATH. Na maior parte das
#  distribuições o `~/.profile` já põe `~/.local/bin` lá, mas só se a pasta
#  existir no arranque da sessão — quem a acabou de criar tem de voltar a
#  entrar, ou acrescentá-la à mão.

no_path=0
case ":$PATH:" in
	*":$DESTINO:"*) no_path=1 ;;
esac

echo
if [ "$no_path" = 1 ]; then
	echo "done: type  ft42  in any folder"
	command -v ft42 >/dev/null || echo "  (open a new terminal so that PATH picks up the link)"
else
	echo "$DESTINO is not on your PATH yet. Pick your shell:"
	echo
	echo "  bash   echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc"
	echo "  zsh    echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc"
	echo "  fish   fish_add_path ~/.local/bin"
	echo
	echo "Then open a new terminal and type  ft42"
fi
