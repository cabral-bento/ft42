#!/bin/sh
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

RAIZ="$(cd "$(dirname "$0")" && pwd)"
ALVO="$RAIZ/bin/ft42"
DESTINO="${FT42_BINDIR:-$HOME/.local/bin}"
LIGACAO="$DESTINO/ft42"

echo "ft42 in $RAIZ"
echo

# -- o que falta --------------------------------------------------------------

#  Só `sh`: isto corre antes de se saber se há bash ou Python. O que se escreve
#  para instalar cada ferramenta está na tabela, que é a mesma do `ft42 doctor`.

TABELA="$RAIZ/src/ft42/packs/ferramentas.tsv"
#  Outside Linux there is no `apt`: nobody is told to use it.
SISTEMA="$(uname -s 2>/dev/null || echo Linux)"

em_falta() {
	for ferramenta in "$@"; do
		command -v "$ferramenta" >/dev/null || printf ' %s' "$ferramenta"
	done
}

diz_como_instalar() {
	pacotes="" outros=""
	while IFS="$(printf '\t')" read -r nome pacote outro; do
		case "$1 " in *" $nome "*) ;; *) continue ;; esac
		if [ -n "$outro" ]; then
			outros="$outros  $outro
"
			command -v "${outro%% *}" >/dev/null && continue
		fi
		pacotes="$pacotes $pacote"
	done < "$TABELA"
	if [ "$SISTEMA" != Linux ]; then
		echo "ft42 was only tested on Linux, and this is $SISTEMA:"
		echo "install what is missing the way this system does."
		printf '%s' "$outros"
		return
	fi
	[ -z "$pacotes" ] || {
		echo "On Debian or Ubuntu, copy:"
		echo "  sudo apt install$pacotes"
	}
	printf '%s' "$outros"
}

PRECISA="ft42 needs Python 3.10 or newer."
python_serve() {
	python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'
}

falta="$(em_falta bash cc make python3)"
recomendado="$(em_falta norminette valgrind bwrap git)"
if [ -n "$falta" ]; then
	echo "Missing and required:$falta"
	[ -z "$recomendado" ] || echo "Recommended, not required:$recomendado"
	#  Sem compilador também não há sanitizer: o `doctor` conta os dois.
	case "$falta " in *" cc "*) recomendado="$recomendado sanitizer" ;; esac
	diz_como_instalar "$falta$recomendado"
	echo "Then run this again."
	[ "$SISTEMA" != Linux ] ||
		echo "Without sudo, ask whoever runs this machine."
	#  To open, ft42 only needs Python. Quoted, for a folder with a space.
	case "$falta " in *" python3 "*) ;; *)
		if python_serve; then
			echo "Until then, ft42 opens with:  $(python3 -c \
				'import shlex, sys; print(shlex.quote(sys.argv[1]))' "$ALVO")"
		else
			echo "$PRECISA"
		fi ;;
	esac
	exit 1
fi

python_serve || { echo "$PRECISA"; exit 1; }

if [ -n "$recomendado" ]; then
	echo "Recommended, not required:$recomendado"
	diz_como_instalar "$recomendado"
	case "$recomendado " in *" bwrap "*)
		echo "  (bubblewrap isolates the code that runs: without it, code that"
		echo "   wants to can write outside its folder, in your home too)" ;;
	esac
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
