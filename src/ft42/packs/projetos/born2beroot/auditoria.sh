#!/bin/bash
#  Auditoria do Born2beroot — para correr DENTRO da VM.
#
#  O ft42 não consegue avaliar este projeto de fora, porque o que se avalia é a
#  configuração da máquina. Este script corre lá dentro e diz o que está certo,
#  o que falta, e o que não consegue verificar sozinho.
#
#  Copia-o para a VM e corre com sudo:
#      sudo bash auditoria.sh

ok=0
mal=0
duvida=0

verde()  { printf '  \033[32m✔\033[0m %s\n' "$1"; ok=$((ok + 1)); }
vermelho() { printf '  \033[31m✘\033[0m %s\n' "$1"; mal=$((mal + 1)); }
amarelo() { printf '  \033[33m⚠\033[0m %s\n' "$1"; duvida=$((duvida + 1)); }
titulo() { printf '\n\033[1m%s\033[0m\n' "$1"; }

if [ "$(id -u)" != "0" ]; then
	echo "Corre com sudo: muitas destas verificações precisam de root."
	exit 1
fi

titulo "SISTEMA"
if [ -f /etc/debian_version ]; then
	verde "Debian $(cat /etc/debian_version)"
elif [ -f /etc/redhat-release ]; then
	verde "$(cat /etc/redhat-release)"
else
	amarelo "distribuição não reconhecida"
fi

if systemctl get-default 2>/dev/null | grep -q multi-user; then
	verde "sem ambiente gráfico (multi-user.target)"
else
	vermelho "o alvo por omissão não é multi-user: pode ter ambiente gráfico"
fi

titulo "PARTIÇÕES (LVM)"
if command -v lsblk >/dev/null && lsblk | grep -q lvm; then
	n=$(lsblk | grep -c lvm)
	if [ "$n" -ge 2 ]; then
		verde "$n volumes LVM"
	else
		vermelho "só $n volume LVM; o subject pede pelo menos 2"
	fi
	lsblk | sed 's/^/      /'
else
	vermelho "não encontrei volumes LVM"
fi

titulo "SSH"
porta=$(grep -oP '^\s*Port\s+\K[0-9]+' /etc/ssh/sshd_config 2>/dev/null | head -1)
if [ "$porta" = "4242" ]; then
	verde "a escutar na porta 4242"
else
	vermelho "porta configurada: ${porta:-por omissão (22)}; o subject pede 4242"
fi
if grep -qiP '^\s*PermitRootLogin\s+no' /etc/ssh/sshd_config 2>/dev/null; then
	verde "acesso do root por SSH desligado"
else
	vermelho "PermitRootLogin não está a 'no'"
fi
if systemctl is-active --quiet ssh || systemctl is-active --quiet sshd; then
	verde "o serviço está activo"
else
	vermelho "o serviço de SSH não está activo"
fi

titulo "FIREWALL"
if command -v ufw >/dev/null; then
	if ufw status | head -1 | grep -qi active; then
		verde "UFW activo"
		if ufw status | grep -q 4242; then
			verde "a porta 4242 está aberta"
		else
			vermelho "a porta 4242 não aparece nas regras"
		fi
		ufw status numbered | sed 's/^/      /'
	else
		vermelho "o UFW está instalado mas inactivo"
	fi
elif command -v firewall-cmd >/dev/null; then
	amarelo "firewalld em vez de UFW (válido no Rocky)"
	firewall-cmd --list-all 2>/dev/null | sed 's/^/      /'
else
	vermelho "não encontrei UFW nem firewalld"
fi

titulo "POLÍTICA DE SENHAS"
verificar_login() {
	valor=$(grep -oP "^\s*$1\s+\K\S+" /etc/login.defs 2>/dev/null | head -1)
	if [ "$valor" = "$2" ]; then
		verde "$1 = $2"
	else
		vermelho "$1 = ${valor:-não definido}; o subject pede $2"
	fi
}
verificar_login PASS_MAX_DAYS 30
verificar_login PASS_MIN_DAYS 2
verificar_login PASS_WARN_AGE 7

pwq=/etc/security/pwquality.conf
if [ -f "$pwq" ]; then
	verificar_pwq() {
		valor=$(grep -oP "^\s*$1\s*=\s*\K\S+" "$pwq" 2>/dev/null | head -1)
		if [ "$valor" = "$2" ]; then
			verde "$1 = $2"
		else
			vermelho "$1 = ${valor:-não definido}; o subject pede $2"
		fi
	}
	verificar_pwq minlen 10
	verificar_pwq ucredit -1
	verificar_pwq lcredit -1
	verificar_pwq dcredit -1
	verificar_pwq maxrepeat 3
	verificar_pwq difok 7
	if grep -qP '^\s*usercheck\s*=\s*1' "$pwq"; then
		verde "usercheck = 1 (a senha não pode conter o nome)"
	else
		vermelho "usercheck não está a 1"
	fi
	if grep -qP '^\s*enforce_for_root' "$pwq"; then
		verde "enforce_for_root (a política aplica-se ao root)"
	else
		vermelho "falta o enforce_for_root"
	fi
else
	vermelho "não encontrei o $pwq (falta o libpam-pwquality?)"
fi

titulo "UTILIZADORES E GRUPOS"
if getent group user42 >/dev/null; then
	verde "o grupo user42 existe"
	membros=$(getent group user42 | cut -d: -f4)
	if [ -n "$membros" ]; then
		verde "membros de user42: $membros"
	else
		vermelho "o grupo user42 não tem membros"
	fi
else
	vermelho "o grupo user42 não existe"
fi
sudoers=$(getent group sudo | cut -d: -f4)
if [ -n "$sudoers" ]; then
	verde "membros de sudo: $sudoers"
else
	vermelho "ninguém no grupo sudo"
fi

titulo "SUDO"
#  Uma regra comentada não conta.
regras=$(cat /etc/sudoers /etc/sudoers.d/* 2>/dev/null | grep -v '^[[:space:]]*#')
#  O sudo-rs não conhece algumas das opções que o subject pede, e o visudo dele
#  recusa-as: não as ter ali não é uma falha de quem o configurou.
sudo_rs=0
if sudo --version 2>/dev/null | grep -q 'sudo-rs'; then
	sudo_rs=1
fi
#  Com um terceiro argumento, a opção não existe no sudo-rs.
verificar_sudo() {
	if printf '%s' "$regras" | grep -qP "$1"; then
		verde "$2"
	elif [ "$sudo_rs" = "1" ] && [ -n "${3:-}" ]; then
		amarelo "não avaliado: $2 -- o sudo-rs não tem esta opção"
	else
		vermelho "falta: $2"
	fi
}
verificar_sudo 'passwd_tries\s*=\s*3' "no máximo 3 tentativas (passwd_tries=3)"
verificar_sudo 'badpass_message' "mensagem de erro personalizada" so_no_classico
verificar_sudo 'logfile\s*=' "registo num ficheiro (logfile)" so_no_classico
verificar_sudo 'log_input' "log_input" so_no_classico
verificar_sudo 'log_output' "log_output" so_no_classico
verificar_sudo 'requiretty' "TTY obrigatório (requiretty)" so_no_classico
verificar_sudo 'secure_path\s*=' "secure_path definido"
if [ -d /var/log/sudo ]; then
	verde "/var/log/sudo existe"
elif [ "$sudo_rs" = "1" ]; then
	amarelo "não avaliado: /var/log/sudo -- o sudo-rs não escreve lá"
else
	vermelho "a pasta /var/log/sudo não existe"
fi
if [ "$sudo_rs" = "1" ]; then
	echo "      O teu sudo é o sudo-rs. O subject pede opções que ele não tem:"
	echo "      instala o clássico (apt install sudo), escolhe-o com"
	echo "      update-alternatives --config sudo, e corre isto outra vez."
fi

titulo "MONITORING"
#  Procura-se primeiro no crontab, que é onde ele tem de estar agendado, e só
#  depois nos sítios habituais. Um `find /` apanha qualquer monitoring.sh que
#  esteja em /tmp, e é lento numa VM.
script=$(crontab -l 2>/dev/null | grep -oP '\S+monitoring\.sh' | head -1)
if [ -z "$script" ] || [ ! -f "$script" ]; then
	script=$(grep -rhoP '\S+monitoring\.sh' /etc/cron* 2>/dev/null | head -1)
fi
if [ -z "$script" ] || [ ! -f "$script" ]; then
	for onde in /root /home/*/ /usr/local/bin /opt /usr/local/sbin; do
		achado=$(find "$onde" -maxdepth 3 -name 'monitoring.sh' -type f \
			2>/dev/null | head -1)
		if [ -n "$achado" ]; then
			script="$achado"
			break
		fi
	done
fi
if [ -n "$script" ]; then
	verde "encontrado em $script"
	if [ -x "$script" ]; then
		verde "é executável"
	else
		vermelho "não é executável"
	fi
	campos="Architecture CPU physical vCPU Memory Disk Load Connexions User Network Sudo"
	for campo in $campos; do
		if grep -qi "$campo" "$script"; then
			verde "menciona $campo"
		else
			amarelo "não encontrei $campo no script"
		fi
	done
else
	vermelho "não encontrei o monitoring.sh"
fi

if crontab -l 2>/dev/null | grep -q monitoring; then
	verde "no crontab do root: $(crontab -l | grep monitoring)"
elif grep -rq monitoring /etc/cron* 2>/dev/null; then
	verde "agendado em /etc/cron*"
else
	vermelho "não encontrei o agendamento do monitoring.sh"
fi

titulo "O QUE ESTE SCRIPT NÃO CONSEGUE VERIFICAR"
cat <<'FIM'
      · o SHA-1 do disco virtual bate com o signature.txt
        (gera-o em ÚLTIMO lugar: ligar a VM depois muda o hash)
      · o monitoring.sh corre de 10 em 10 minutos e em todos os terminais
      · sabes explicar cada comando que usaste no monitoring.sh
        -- é a pergunta mais frequente da defesa
      · a senha do root e a tua respeitam a política (só se vê ao mudá-las)
FIM

titulo "RESUMO"
printf '  %s certo(s) · %s por corrigir · %s a confirmar à mão\n' \
	"$ok" "$mal" "$duvida"
if [ "$mal" -gt 0 ]; then
	exit 1
fi
