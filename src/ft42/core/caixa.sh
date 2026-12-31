# Runs in the box, around the answer: sh caixa.sh SECONDS COMMAND [ARGS...]
#
# And once more, at the very end of COMMAND: sh caixa.sh MARK ANSWER [ARGS...]
# writes MARK and turns into the answer. It is how ft42 knows that the answer was
# started (`runner._dentro_da_caixa`), whatever failed on the way to it.
#
# `bwrap` ends with what it runs, and the box with that: this gives what the
# answer left some SECONDS (`guarda.FOLGA`) to end by itself, as there is with
# no box. A signal to the whole group is not for it, and what a shell says of an
# answer that crashed is not the answer's. In `/proc` are the box's process 1,
# this, and the `sleep` that counts the time.
#
# It is a file because its text, in the command line, was found by an answer
# that looks for a process by name (`pgrep -f sleep`). And it is not process 1:
# AppArmor takes `--die-with-parent` from what `bwrap` executes, and the box
# would outlive its guard.
case $1 in
[0-9]*) ;;
*)
	printf %s "$1" >&2
	shift
	exec "$@"
	;;
esac
trap : HUP INT QUIT PIPE ALRM TERM USR1 USR2
folga=$1
shift
exec 3>&2 2>/dev/null
(exec 2>&3 3>&-; exec "$@")
fim=$?
set -- /proc/[0-9]*
[ $# = 2 ] && exit $fim
sleep "$folga" &
while sleep 0.01; set -- /proc/[0-9]*; [ $# -gt 3 ] && [ -d /proc/$! ]
do :; done
exit $fim
