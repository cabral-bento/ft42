#!/bin/bash
#  Instalador do ft42.
#
#  Não copia nada: cria um alias para onde o repositório já está. Assim um
#  `git pull` actualiza a ferramenta, e não há duas cópias a divergir.

set -eu

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ALIAS="alias ft42='$RAIZ/bin/ft42'"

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

# -- o alias ------------------------------------------------------------------

instalado=0
for ficheiro in "$HOME/.bashrc" "$HOME/.zshrc"; do
	[ -f "$ficheiro" ] || continue
	if grep -qF "$RAIZ/bin/ft42" "$ficheiro"; then
		echo "o alias já está em $(basename "$ficheiro")"
		instalado=1
		continue
	fi
	printf '\n# ft42\n%s\n' "$ALIAS" >> "$ficheiro"
	echo "alias acrescentado a $(basename "$ficheiro")"
	instalado=1
done

if [ "$instalado" = 0 ]; then
	echo "Não encontrei .bashrc nem .zshrc. Acrescenta à mão:"
	echo "  $ALIAS"
fi

chmod +x "$RAIZ/bin/ft42"

echo
echo "Pronto. Abre um terminal novo (ou corre 'source ~/.bashrc') e escreve:"
echo "  ft42"
