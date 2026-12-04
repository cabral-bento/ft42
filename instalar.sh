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

echo "ft42 em $RAIZ"
echo

# -- o que falta --------------------------------------------------------------

falta=()
for ferramenta in bash cc make python3; do
	command -v "$ferramenta" >/dev/null || falta+=("$ferramenta")
done
if [ ${#falta[@]} -gt 0 ]; then
	echo "Em falta e necessário: ${falta[*]}"
	exit 1
fi

python3 - <<'PY' || { echo "O ft42 precisa de Python 3.11 ou mais recente (o tomllib vem de lá)."; exit 1; }
import sys
raise SystemExit(0 if sys.version_info >= (3, 11) else 1)
PY

recomendado=()
for ferramenta in norminette valgrind bwrap git; do
	command -v "$ferramenta" >/dev/null || recomendado+=("$ferramenta")
done
if [ ${#recomendado[@]} -gt 0 ]; then
	echo "Recomendado mas não obrigatório: ${recomendado[*]}"
	echo "  sudo apt install $(printf '%s ' "${recomendado[@]}" | sed 's/bwrap/bubblewrap/')"
	echo "  (o bubblewrap isola a execução das respostas: sem ele, um"
	echo "   'rm -rf ~' num exercício alcança a tua pasta pessoal)"
	echo
fi

# -- a ligação ----------------------------------------------------------------

[ -x "$ALVO" ] || chmod +x "$ALVO"
mkdir -p "$DESTINO"

if [ -L "$LIGACAO" ]; then
	antigo="$(readlink -f "$LIGACAO" 2>/dev/null || true)"
	if [ "$antigo" = "$(readlink -f "$ALVO")" ]; then
		echo "já estava ligado: $LIGACAO"
	else
		ln -sfn "$ALVO" "$LIGACAO"
		echo "ligação actualizada: $LIGACAO"
		echo "  (apontava para ${antigo:-um sítio que já não existe})"
	fi
elif [ -e "$LIGACAO" ]; then
	echo "Há um ficheiro em $LIGACAO que não é uma ligação. Não lhe toco."
	echo "Tira-o do caminho e corre isto outra vez."
	exit 1
else
	ln -s "$ALVO" "$LIGACAO"
	echo "ligado: $LIGACAO -> $ALVO"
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
	echo "tirei o alias velho de $(basename "$ficheiro")"
	echo "  (um alias ganha ao PATH, e aquele apontava para a pasta antiga)"
	echo "  (cópia do ficheiro em $(basename "$ficheiro").ft42-antes)"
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
	echo "pronto: escreve  ft42  em qualquer pasta"
	command -v ft42 >/dev/null || echo "  (abre um terminal novo para o PATH apanhar a ligação)"
else
	echo "Falta pôr $DESTINO no PATH. Escolhe a tua shell:"
	echo
	echo "  bash   echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc"
	echo "  zsh    echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc"
	echo "  fish   fish_add_path ~/.local/bin"
	echo
	echo "Depois abre um terminal novo e escreve  ft42"
fi
