# Achados de segurança — ataques ao próprio ft42

Registo de vulnerabilidades encontradas a **atacar** o ft42, não a usá-lo.
Cada achado tem: o modelo de ameaça (quem é o atacante), o que se demonstrou,
onde está no código, a prova de conceito que corri, e uma ideia de correção.

Data: 2026-12-14. Máquina de teste: `bwrap` presente, logo o modo por
omissão é **JAILED**.

**Estado (2026-12-19):** V1, V2, V3 e V5 **corrigidas** e V4 **mitigada** — ver
as notas em cada uma e o resumo no fim. V4 fica mitigada, não fechada, porque
sem `bwrap` nenhuma blocklist é uma fronteira; o isolamento a sério é o `bwrap`.

## Modelos de ameaça

- **MA1 — resposta local a um exercício.** O atacante é a própria pessoa que
  usa o ft42. Lê e gasta os seus próprios recursos: impacto baixo, exceto onde
  derruba a ferramenta (DoS de si mesmo) ou escapa à pasta de trabalho.
- **MA2 — avaliar um projeto que não é meu.** O `ft42 project` corre sobre
  repositórios de terceiros (a pasta `Adm/` tem Libft de três colegas). O
  atacante é quem **escreveu o repositório**; a vítima é quem avalia. É o
  modelo com mais a perder: o código, o Makefile e os ficheiros do projeto são
  hostis. **A maioria dos achados abaixo é grave só neste modelo.**
- **MA3 — conteúdo importado.** Um pack de exercícios de outra origem, ou um
  progresso importado. Atacante = autor do conteúdo; vítima = quem o corre.

A jaula com `bwrap` (`jail.build_command`, `jail.envolve`) está sólida para o
código que corre **dentro** dela: sistema só de leitura, `--unshare-all`, a
cópia é a única pasta escrevível, sem rede. Os achados estão nas fases que
correm **fora** da jaula (compilar, norma, ler ficheiros, mostrar output) e na
ausência de limites de recursos.

---

## V1 — Leitura de ficheiros do avaliador ao testar um projeto hostil (MA2) — ALTO

As fases de compilação, norma e leitura de fontes correm **fora** da jaula,
sobre a cópia do projeto. Dois caminhos dão a um repositório hostil a leitura
de ficheiros privados de quem avalia (`~/.ssh/id_rsa`, `~/.bash_history`, ...),
com o conteúdo a aparecer no achado mostrado no ecrã.

### V1a — `#include` de um caminho absoluto para dentro do erro do compilador

`runner.compile_c` (`core/runner.py:311`) corre `cc` **sem jaula**. O log
(`stdout+stderr`) é embutido na evidência de um achado BLOCKER
(`core/cex.py:249`, `core/project.py:782`). Um `.c` com
`#include "/caminho/privado"` faz o `cc` ecoar uma linha do ficheiro no erro.

```
Resposta: #include "/.../isco_segredo.txt"
Achado:   BLOCKER "Your code does not compile"
evidence:   1 | SEGREDO-FICTICIO-chave-privada-ABC123-linha-secreta
```

### V1b — symlink preservado, seguido pelas fases fora da jaula

`Sandbox.create` copia com `symlinks=True` (`core/sandbox.py:93`). Um símbolo
com nome de fonte (`roubado.h -> /home/.../id_rsa`) é copiado como symlink, e
`read_text()` nas fases de header/norma/protótipos (`core/project.py:880`, etc.)
segue-o para fora da cópia.

```
copiado como symlink: True -> /.../isco_segredo.txt
ft42 leria: 'SEGREDO-FICTICIO-chave-privada-ABC123-linha-secreta'
```

**Correção possível:** compilar e correr a norma **dentro** da jaula (ou, no
mínimo, `cc` com `jaula=`); recusar `#include` com `/` ou `..` no início antes
de compilar; na cópia, não seguir symlinks que saiam da árvore (resolver cada
symlink e descartar/neutralizar os que apontam para fora, em vez de
`symlinks=True`).

**✅ CORRIGIDO (2026-12-19).**
- V1a: `runner.compile_c` ganhou `jaula=`, e todos os `compile_c` do motor de C
  e de projeto passam agora a pasta de trabalho. O `cc` deixa de ver a `/home`;
  um `#include "/home/.../id_rsa"` falha com "ficheiro não existe", sem ecoar
  nada. (Os caminhos world-readable de `/etc` continuam legíveis dentro da
  jaula, mas não são segredo do utilizador.)
- V1b: `Sandbox.create` descarta os symlinks cuja resolução sai da árvore de
  origem (mantém os internos), em vez de os preservar com `symlinks=True`.
- Testes: `test_compilador_jaulado_nao_le_ficheiros_de_fora` e
  `test_sandbox_descarta_symlink_para_fora` em `tests/test_seguranca.py`.

---

## V2 — Sem limites de recursos: DoS por memória, disco e CPU (MA1, MA2) — ALTO

`runner.run` (`core/runner.py:162`) lança o processo sem `setrlimit`. O teto de
8 MiB (`LIMITE_SAIDA`) cobre **só** o stdout/stderr; não cobre memória nem
escrita em ficheiro. O `bwrap` também não limita memória.

Medido (filho lê os próprios limites, dentro e fora da jaula):

```
RLIMIT_AS  -1 -1     (memória: ilimitada)
RLIMIT_DATA -1 -1
RLIMIT_FSIZE -1 -1   (tamanho de ficheiro: ilimitado)
RLIMIT_CPU -1 -1
```

Demonstrado:

- **Disco:** `dd of=enche bs=1M count=300` escreveu 300 MB em 0,1 s, sem ser
  parado. Enche o disco (a cópia/scratch) até rebentar.
- **Memória:** alocar e tocar 400 MiB passou em 0,2 s, sem ser morto — bem
  antes do timeout de 10 s. Um `malloc` em ciclo esgota a RAM da máquina.

**Isto é quase de certeza a causa de a sessão ter caído duas vezes** ao medir
output: o problema não era só o stdout (já tapado), é a memória, que continua
aberta.

**Correção possível:** `preexec_fn` com `setrlimit(RLIMIT_AS, ...)`,
`RLIMIT_FSIZE`, `RLIMIT_CPU` e `RLIMIT_NPROC` em `runner.run`; ou, com bwrap,
correr debaixo de um cgroup com `memory.max`.

**✅ CORRIGIDO (2026-12-19).** `runner.run` aplica, por `preexec_fn`, um
`setrlimit` de `RLIMIT_AS` (1 GiB) e `RLIMIT_FSIZE` (256 MiB) — herdados pelo
programa dentro do `bwrap`. Os perfis estão em `runner.Limites`/`PADRAO`.
Exceção necessária: um binário com AddressSanitizer reserva dezenas de TB de
espaço de endereços e morreria com `RLIMIT_AS`; esses correm com
`SEM_LIMITE_DE_MEMORIA` (sem teto de AS) e o teto de memória passa a ser o
`hard_rss_limit_mb` nas `ASAN_OPTIONS`. Verificado: alocar 1,5 GiB dá
`MemoryError`; `dd` é cortado nos 256 MiB; o `sanitizer_works` e a fase de
memória continuam a funcionar. Testes: `test_memoria_tem_teto`,
`test_ficheiro_tem_teto`, `test_asan_corre_sem_teto_de_memoria`.

Residual (não endereçado aqui): `RLIMIT_CPU`/`RLIMIT_NPROC` não são postos (o
timeout de parede e o namespace de PID do bwrap chegam), e muitos ficheiros
pequenos ainda podem encher o disco dentro do tempo limite.

---

## V3 — Injeção de sequências de escape no terminal (MA2, MA3) — MÉDIO

O output do programa é embutido **em bruto** na evidência dos motores de C
(`core/cex.py:547`, `f"--- obtido:\n{got.stdout}"`) e de shell
(`core/shellex.py:426,440`), e impresso sem limpar caracteres de controlo
(`ui/screens.py:922` via `canvas.raw`, e `project_cli.py:289-291`). Um programa
que escreva `\x1b]0;...\x07` (muda o título), `\x1b[2J` (limpa o ecrã) ou
sequências piores injeta-as no terminal de quem vê o diff.

```
shellex: ESC cru no evidence: True | OSC titulo: True
```

O motor de **Python está seguro**: usa `repr()` no diff (`core/pyex.py:400`),
que escapa os caracteres de controlo. Os de C e de shell não.

**Correção possível:** passar toda a evidência e todo o output de aluno por um
filtro que troque os caracteres de controlo por `repr`/texto visível antes de
imprimir — idealmente no `canvas` e no `project_cli._detalhe`, de uma vez.

**✅ CORRIGIDO (2026-12-19).** Há um `torna_visivel()` em `ui/screen.py` que
troca cada caractere de controlo (C0, DEL e C1 de 8 bits) pela sua forma
escapada (`\x1b`, `\r`, `\x9b`, ...), deixando o tab e a mudança de linha.
É aplicado à evidência e ao título nos dois sítios que escrevem achados no
terminal: `ui/screens._draw_report` (ecrã interativo) e
`project_cli._detalhe`/`_achados` (linha de comandos), além da localização.
O `cc`/norma não escrevem para o terminal por outro caminho. O motor de Python
já estava a salvo, por usar `repr()` nos diffs. Testes:
`test_torna_visivel_escapa_o_controlo_mantem_o_resto` e
`test_evidencia_hostil_nao_chega_crua_ao_terminal`.

---

## V4 — Blocklist do modo REDIRECTED trivial de contornar (MA1 sem bwrap) — MÉDIO

Sem `bwrap`, a única defesa é `jail.screen` (`core/jail.py:78`), um padrão
que procura `rm|mv|dd|...` seguido de caminho absoluto ou `~`. Está documentado
como "não é uma fronteira" — mas é mais fraco do que a documentação sugere, e o
`HOME` redirecionado só protege `~`, não caminhos absolutos.

7 de 9 cargas passaram:

```
PASSOU   echo x > /home/cabral/.bashrc           (redireção, sem comando da lista)
PASSOU   > /home/cabral/.ssh/authorized_keys     (truncar, sem comando)
PASSOU   cat /dev/null > /home/cabral/.profile
PASSOU   find / -maxdepth 2 -name '*.txt' -delete
PASSOU   R=rm; $R -rf /home/cabral/x              (comando numa variável)
PASSOU   python3 -c "...os.remove('/home/cabral/x')"
PASSOU   rm -rf /tmp/outra-sessao                 (/tmp está excluído do padrão)
RECUSADO busybox rm -rf /home/cabral/x
RECUSADO rm -rf /home/cabral/x
```

A escrita por **redireção** (`>`), que não envolve nenhum comando da lista, não
é apanhada de todo, e para um caminho **absoluto** o redirecionamento de `HOME`
não ajuda. Uma blocklist por padrões não fecha isto.

**Correção possível:** em vez de recusar padrões, não oferecer execução sem
`bwrap` para exercícios que escrevem (ou avisar que o isolamento está
desligado, como o `doctor` já faz, e não deixar a `screen` dar a ideia de que
protege). A longo prazo, uma allowlist ou um namespace sem bwrap
(`unshare`/`firejail`) em vez do padrão.

**◐ MITIGADO (2026-12-19).** Os dois furos que uma blocklist *pode* fechar sem
recusar respostas válidas ficaram fechados, e sem falso positivo (as 50
soluções de shell e as 212 de make continuam a passar o filtro):
- escrita por redireção (`>`/`>>`) para caminho absoluto, `~` ou `$HOME` — o
  padrão `_REDIRECAO` apanha `echo x > /home/.../.bashrc`,
  `> /home/.../.ssh/authorized_keys` e `cat /dev/null > /home/.../.profile`,
  deixando `> /dev/null`, `2>/dev/null`, `>&2`, `>/dev/stdout` e os caminhos
  relativos;
- `find` sobre caminho de fora com `-delete` ou `-exec rm/shred/...`
  (`_FIND_DESTRUTIVO`), deixando `find . -delete` e `find . -exec cat`.

**Não fechado, e assumido como tal:** a indireção por variável
(`R=rm; $R -rf /`) e por interpretador (`python3 -c "os.remove('/home/...')"`)
continua a escapar — não há forma de a apanhar por padrões sem recusar
respostas legítimas. A docstring do módulo diz isto por palavras. O isolamento
a sério é o `bwrap`; esta rede é contra o acidente e o ataque directo, não uma
fronteira. Testes novos em `tests/test_jail.py` (redireção, find e /tmp, dos
dois lados).

---

## V5 — Apagar `/tmp` de outras sessões em modo REDIRECTED (MA1 sem bwrap) — BAIXO

O padrão `_DANGEROUS` exclui `/tmp/` de propósito (`core/jail.py:60`), por isso
`rm -rf /tmp/...` passa. Noutro sítio, o scratch de outras sessões do ft42 vive
em `/tmp`. Em modo REDIRECTED, uma resposta pode apagá-lo. Baixo: só sem bwrap,
e o `/tmp` costuma ter o sticky bit.

**✅ CORRIGIDO (2026-12-19).** Tirou-se o `/tmp/` da lista de exclusões do
`_DANGEROUS`, por isso `rm -rf /tmp/...` e `dd of=/tmp/...` passam a ser
recusados; o `_REDIRECAO` apanha também `> /tmp/...`. Não dá falso positivo:
em REDIRECTED o `TMPDIR` aponta para a sandbox, logo um exercício nunca precisa
de escrever em `/tmp` absoluto. Continuam de fora `/dev/null`, `/proc/` e
`/sys/`.

---

## Resumo

| # | Vulnerabilidade | Modelo | Gravidade | Demonstrado | Estado |
|---|---|---|---|---|---|
| V1a | Leitura de ficheiros via `#include` no erro do `cc` | MA2 | Alto | sim | ✅ corrigido |
| V1b | Leitura de ficheiros via symlink seguido fora da jaula | MA2 | Alto | sim | ✅ corrigido |
| V2 | Sem `setrlimit`: DoS por memória/disco/CPU | MA1, MA2 | Alto | sim | ✅ corrigido |
| V3 | Injeção de escape no terminal (C e shell) | MA2, MA3 | Médio | sim | ✅ corrigido |
| V4 | Blocklist do modo REDIRECTED contornável | MA1 (sem bwrap) | Médio | sim | ◐ mitigado |
| V5 | Apagar `/tmp` partilhado em REDIRECTED | MA1 (sem bwrap) | Baixo | — | ✅ corrigido |

As provas de conceito ficaram em `/tmp/.../scratchpad/` (ficheiros-isco
fictícios, nunca segredos reais). Nenhum ataque tocou em `~/Desktop/ps` nem em
dados reais.
