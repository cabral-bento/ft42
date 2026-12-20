#!/bin/bash
#  Auditoria do Inception — para correr DENTRO da VM, com a stack a correr.
#  Inception audit — run INSIDE the VM, with the stack running.
#
#  O ft42 lê o repositório de fora; isto verifica o que só se vê com os
#  contentores ligados: estado, rede, volumes, TLS, portas, PID 1, WordPress.
#
#      make && bash auditoria.sh [login]
#
#  Precisa de acesso ao docker (sudo, ou o utilizador no grupo docker).

ok=0
mal=0
duvida=0

case "${FT42_LANG:-${LANG:-en}}" in
	pt*) PT=1 ;;
	*) PT=0 ;;
esac
m() { if [ "$PT" = 1 ]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }

verde()    { printf '  \033[32m✔\033[0m %s\n' "$1"; ok=$((ok + 1)); }
vermelho() { printf '  \033[31m✘\033[0m %s\n' "$1"; mal=$((mal + 1)); }
amarelo()  { printf '  \033[33m⚠\033[0m %s\n' "$1"; duvida=$((duvida + 1)); }
titulo()   { printf '\n\033[1m%s\033[0m\n' "$1"; }

login="${1:-${SUDO_USER:-$USER}}"
dominio="$login.42.fr"
SERVICOS="nginx wordpress mariadb"

if ! command -v docker >/dev/null; then
	echo "$(m 'O docker não está instalado nesta máquina.' 'docker is not installed on this machine.')"
	exit 1
fi
if ! docker info >/dev/null 2>&1; then
	echo "$(m 'Sem acesso ao docker: corre com sudo.' 'No access to docker: run with sudo.')"
	exit 1
fi

vivos=""
for s in $SERVICOS; do
	[ "$(docker inspect -f '{{.State.Status}}' "$s" 2>/dev/null)" = "running" ] \
		&& vivos="$vivos $s"
done
vivo() { case " $vivos " in *" $1 "*) return 0 ;; esac; return 1; }
if [ -z "$vivos" ]; then
	echo "$(m 'Nenhum contentor nginx, wordpress ou mariadb a correr. Faz `make` primeiro (e confirma que o container_name é o nome do serviço).' 'No nginx, wordpress or mariadb container is running. Run `make` first (and check that container_name is the service name).')"
	exit 1
fi

titulo "$(m 'CONTENTORES' 'CONTAINERS')"
for s in $SERVICOS; do
	estado=$(docker inspect -f '{{.State.Status}}' "$s" 2>/dev/null)
	if [ "$estado" = "running" ]; then
		verde "$s: running"
	else
		vermelho "$s: ${estado:-$(m 'não existe (o container_name tem de ser o do serviço?)' 'does not exist (is container_name the service name?)')}"
		continue
	fi
	politica=$(docker inspect -f '{{.HostConfig.RestartPolicy.Name}}' "$s")
	case "$politica" in
		always|unless-stopped|on-failure) verde "$s: restart=$politica" ;;
		*) vermelho "$s: restart=${politica:-no} — $(m 'o subject exige reiniciar depois de um crash' 'the subject requires restarting after a crash')" ;;
	esac
	imagem=$(docker inspect -f '{{.Config.Image}}' "$s")
	if [ "${imagem%%:*}" = "$s" ]; then
		verde "$s: $(m 'imagem' 'image') $imagem"
	else
		vermelho "$s: $(m 'a imagem chama-se' 'the image is called') $imagem — $(m 'tem de ter o nome do serviço' 'it must be named after the service')"
	fi
	pid1=$(docker exec "$s" cat /proc/1/cmdline 2>/dev/null | tr '\0' ' ')
	case "$pid1" in
		*"tail -f"*|*"sleep infinity"*|"bash "|"sh "|"/bin/bash "|"/bin/sh ")
			vermelho "$s: PID 1 = $pid1 — $(m 'remendo proibido' 'forbidden hack')" ;;
		"") amarelo "$s: $(m 'não consegui ler o PID 1' 'could not read PID 1')" ;;
		*) verde "$s: PID 1 = $pid1" ;;
	esac
done

for s in wordpress mariadb; do
	vivo "$s" || continue
	if docker exec "$s" sh -c 'command -v nginx' >/dev/null 2>&1; then
		vermelho "$s: $(m 'tem o nginx instalado' 'has nginx installed') — $(m 'o subject diz «without nginx»' 'the subject says «without nginx»')"
	fi
done

titulo "$(m 'REDE' 'NETWORK')"
for s in $vivos; do
	modo=$(docker inspect -f '{{.HostConfig.NetworkMode}}' "$s" 2>/dev/null)
	case "$modo" in
		host) vermelho "$s: network_mode=host — $(m 'proibido' 'forbidden')" ;;
		default|bridge|"") amarelo "$s: $(m 'na rede por omissão, não numa rede tua' 'on the default network, not one of your own') ($modo)" ;;
		*) verde "$s: $(m 'rede' 'network') $modo" ;;
	esac
	links=$(docker inspect -f '{{.HostConfig.Links}}' "$s" 2>/dev/null)
	if [ -n "$links" ] && [ "$links" != "[]" ] && [ "$links" != "<no value>" ]; then
		vermelho "$s: links $links — $(m 'proibido' 'forbidden')"
	fi
done

titulo "$(m 'VOLUMES' 'VOLUMES')"
n=0
for v in $(docker volume ls -q); do
	device=$(docker volume inspect -f '{{index .Options "device"}}' "$v" 2>/dev/null)
	case "$device" in
		/home/*/data*)
			n=$((n + 1))
			if [ -n "$(ls -A "$device" 2>/dev/null)" ]; then
				verde "$v → $device"
			else
				amarelo "$v → $device $(m '(vazio)' '(empty)')"
			fi ;;
	esac
done
if [ "$n" -ge 2 ]; then
	verde "$n $(m 'volumes com nome em /home/<login>/data' 'named volumes in /home/<login>/data')"
else
	vermelho "$(m "só $n volume(s) com nome em /home/<login>/data; o subject pede 2" "only $n named volume(s) in /home/<login>/data; the subject asks for 2")"
fi
for s in $vivos; do
	binds=$(docker inspect -f '{{range .Mounts}}{{if eq .Type "bind"}}{{.Source}} {{end}}{{end}}' "$s" 2>/dev/null)
	for b in $binds; do
		case "$b" in
			/run/secrets*|*/secrets/*) ;;
			*) vermelho "$s: bind mount $b — $(m 'o subject pede volumes com nome' 'the subject asks for named volumes')" ;;
		esac
	done
done

titulo "$(m 'PORTAS E TLS' 'PORTS AND TLS')"
publicadas=$(docker ps --format '{{.Names}} {{.Ports}}' | grep -- '->' || true)
while read -r nome portas; do
	[ -z "$nome" ] && continue
	for p in $(echo "$portas" | grep -oE -- '->[0-9]+/tcp' | grep -oE '[0-9]+'); do
		if [ "$nome" = "nginx" ] && [ "$p" = "443" ]; then
			verde "nginx: 443"
		elif echo " $SERVICOS " | grep -q " $nome "; then
			vermelho "$nome: $(m 'publica a porta' 'publishes port') $p — $(m 'só o nginx, só a 443' 'only nginx, only 443')"
		fi
	done
done <<< "$publicadas"

if ! vivo nginx; then
	amarelo "$(m 'o nginx não está a correr: TLS e portas por verificar' 'nginx is not running: TLS and ports not checked')"
elif command -v openssl >/dev/null; then
	for v in tls1 tls1_1; do
		if echo | timeout 5 openssl s_client -connect localhost:443 -"$v" >/dev/null 2>&1; then
			vermelho "$(m 'o nginx aceita' 'nginx accepts') $v"
		else
			verde "$(m 'recusa' 'refuses') $v"
		fi
	done
	if echo | timeout 5 openssl s_client -connect localhost:443 -tls1_2 >/dev/null 2>&1 \
		|| echo | timeout 5 openssl s_client -connect localhost:443 -tls1_3 >/dev/null 2>&1; then
		verde "$(m 'aceita TLSv1.2/TLSv1.3' 'accepts TLSv1.2/TLSv1.3')"
	else
		vermelho "$(m 'não responde em TLSv1.2 nem TLSv1.3 na 443' 'does not answer TLSv1.2 or TLSv1.3 on 443')"
	fi
else
	amarelo "$(m 'sem openssl: não verifiquei o TLS' 'no openssl: TLS not checked')"
fi

if vivo nginx && command -v curl >/dev/null; then
	if timeout 5 curl -s -o /dev/null http://localhost 2>/dev/null; then
		vermelho "$(m 'a porta 80 responde' 'port 80 answers')"
	else
		verde "$(m 'a porta 80 está fechada' 'port 80 is closed')"
	fi
	codigo=$(timeout 10 curl -sk -o /dev/null -w '%{http_code}' --resolve "$dominio:443:127.0.0.1" "https://$dominio" 2>/dev/null)
	case "$codigo" in
		200|301|302) verde "https://$dominio → $codigo" ;;
		*) vermelho "https://$dominio → ${codigo:-$(m 'sem resposta' 'no answer')}" ;;
	esac
fi

titulo "$(m 'DOMÍNIO' 'DOMAIN')"
if grep -Eq "^[[:space:]]*127\.[0-9.]+[[:space:]].*\b$dominio\b" /etc/hosts; then
	verde "$dominio → 127.x $(m 'no /etc/hosts' 'in /etc/hosts')"
else
	vermelho "$(m "$dominio não aponta para o IP local no /etc/hosts" "$dominio does not point to the local IP in /etc/hosts")"
fi

titulo "WORDPRESS"
if ! vivo wordpress; then
	amarelo "$(m 'o wordpress não está a correr' 'wordpress is not running')"
elif docker exec wordpress sh -c 'command -v wp' >/dev/null 2>&1; then
	utilizadores=$(docker exec wordpress wp user list --allow-root --path=/var/www/html --field=user_login 2>/dev/null)
	total=$(echo "$utilizadores" | grep -c .)
	if [ "$total" -ge 2 ]; then
		verde "$total $(m 'utilizadores' 'users'): $(echo $utilizadores)"
	else
		vermelho "$(m "$total utilizador(es); o subject pede dois" "$total user(s); the subject asks for two")"
	fi
	admins=$(docker exec wordpress wp user list --allow-root --path=/var/www/html --role=administrator --field=user_login 2>/dev/null)
	for a in $admins; do
		if echo "$a" | grep -qi admin; then
			vermelho "$(m 'administrador' 'administrator') $a — $(m 'não pode conter «admin»' 'must not contain «admin»')"
		else
			verde "$(m 'administrador' 'administrator') $a"
		fi
	done
else
	amarelo "$(m 'sem wp-cli no contentor: confirma à mão os dois utilizadores e o nome do administrador' 'no wp-cli in the container: check the two users and the admin name by hand')"
fi

titulo "MARIADB"
if ! vivo mariadb; then
	amarelo "$(m 'o mariadb não está a correr' 'mariadb is not running')"
elif docker exec mariadb sh -c 'mariadb -u root -e ";" || mysql -u root -e ";"' >/dev/null 2>&1; then
	amarelo "$(m 'o root entra sem password' 'root logs in without a password')"
else
	verde "$(m 'o root precisa de password' 'root needs a password')"
fi

printf '\n  %s ok · %s %s · %s %s\n' "$ok" "$mal" "$(m 'mal' 'wrong')" "$duvida" "$(m 'por confirmar' 'to check')"
[ "$mal" -eq 0 ]
