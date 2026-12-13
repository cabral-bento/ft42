#!/bin/bash
# cli.sh LANG — corre cada comando do ft42 com uma casa limpa e guarda tudo.
L=$1; R=$(cd "$(dirname "$0")/../.." && pwd); cd "$R"
run() {
  H=$(mktemp -d); mkdir -p $H/vazio
  echo "################ [$L] ft42 $* (stdin: ${IN:-vazio})"
  ( cd $H/vazio; printf "${IN:-}" | HOME=$H PYTHONPATH=$R/src COLUMNS=80 timeout 120 python3 -c "import sys; from ft42.cli import main; sys.exit(main(sys.argv[1:]))" --lang $L --no-color --no-clear "$@" ) 2>&1 | head -${MAX:-60}
  echo "[exit ${PIPESTATUS[0]}]"
}
run --help; run --versao
IN='q\n' run
IN='q\n' run shell; IN='q\n' run shell 2; IN='pwd\n\nq\n' run shell 1; IN='echo errado\n\nq\n' run shell 1
run shell 9999; run shell zzzz
run percurso; run percurso libft; run percurso py00; run percurso push_swap; run percurso nao_existe
MAX=25 run list; run next; run progress
MAX=80 run doctor; MAX=40 run --ci doctor
run ler; MAX=30 run ler pipe; MAX=30 run ler ponteiros; run ler zzzz
run lingua en; run lingua xx
run declarar pipe; run declarar --esquecer pipe; run declarar zzzz; run declarar --nivel 2; run declarar
IN='q\n' run exame; IN='q\n' run exame --rank 2 --minutos 5; run exame --rank 99
MAX=40 run project; run project --list-phases; MAX=30 run project --json; run project /nao/existe
run reset 1; run reset zzzz
run projet; run --lnag en; run list extra
run path; run read pointers; run declare --level 1; run exam --rank 99
run rendu --dir $(mktemp -d) --status; run rendu --dir $(mktemp -d) --grade
run progress --export /dev/null; run progress --import /etc/hostname
