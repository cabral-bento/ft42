# ft42

[![testes](https://github.com/cabral-bento/ft42/actions/workflows/ci.yml/badge.svg)](https://github.com/cabral-bento/ft42/actions/workflows/ci.yml)
[![licença: Apache-2.0](https://img.shields.io/badge/licen%C3%A7a-Apache--2.0-blue.svg)](LICENSE)
[![python: 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)

Ferramenta única para o percurso da 42: testar projetos, praticar exercícios de
exame, treinar shell e Makefile, e aprender — da Piscine ao fim do Common Core.

**838 exercícios · 228 páginas de biblioteca · 24 contratos de projeto · 739 funções de teste**

Nasce da junção de duas ferramentas existentes, **não** da cópia delas:

- **francinette** — motor de 1174 linhas de Python, abandonada pelo autor, só
  testada em macOS. Deu-nos as boas ideias: cópia que respeita o `.gitignore`,
  deteção automática do projeto, deteção de bónus pelo Makefile.
- **42_examshell** — 76 exercícios de exame dos ranks 02 a 06. Deu-nos o modelo
  de prática e os argumentos de teste.

O conteúdo de teste do `ft42` é **próprio**, escrito de início.

---

## Como usar

Sem dependências externas além da biblioteca padrão do Python 3.11+.

```bash
cd ~/Desktop/42-School/ft42
./instalar.sh        # cria um alias; não copia nada
ft42
```

| Comando | O que faz |
|---|---|
| `ft42` | o menu: escolhe o que queres fazer; `enter` continua onde ficaste |
| `ft42 shell 22` | abre o exercício 22 de shell |
| `ft42 shell make/030` | abre um exercício de outro trilho |
| `ft42 list` | os 838 exercícios, com ✔ feitos e ↑ acima do teu nível |
| `ft42 exame --minutos 180` | sessão de exame cronometrada, como a real |
| `ft42 rendu` | pratica os exames como no examshell: o enunciado em `~/ft42-rendu/subject/`, a resposta em `~/ft42-rendu/rendu/<exercício>/`, no teu editor; `grademe` corrige |
| `ft42 rendu --grade` | corrige uma vez e sai (0 passou, 1 falhou) — dá para usar de dentro do vim |
| `ft42 rendu --watch` | corrige sozinho cada vez que gravas o ficheiro |
| `ft42 rendu --exam` | como o exame real: um sorteado por nível, só sobe quando passa, com relógio |
| `ft42 rendu --review` / `--weak` | rever o que resolveste há dias / treinar os conceitos onde mais falhas |
| `ft42 progress --export p.json` | leva o progresso para outra máquina (`--import` junta-o lá, sem duplicar) |
| `ft42 next` | o teu nível e o que fazer a seguir |
| `ft42 progress` | escada de conceitos e onde tropeças mais |
| `ft42 declarar makefile` | já sabes isto: destranca o que dele depende |
| `ft42 declarar --nivel 2` | já sabes tudo até ao nível 2 |
| `ft42 ler ponteiros` | abre uma página — tolera plurais, acentos e nomes parciais |
| `ft42 lingua pt` | escolhe a língua da biblioteca |
| `ft42 project` | avalia o projeto na pasta actual |
| `ft42 project -v` | o mesmo, com cada fase e cada teste a sair à medida que corre |
| `ft42 project --audit` | o script a correr dentro da VM (Born2beroot) |
| `ft42 doctor` | ferramentas, segurança e conteúdo |
| `ft42 --ci doctor` | valida todos os packs — para automação |
| `ft42 --versao` | versão e registo de alterações |

Teclas iguais em todos os ecrãs: `enter`, `v` voltar, `i` início, `/` procurar
(ou `/palavra` de uma vez), `?` ajuda, `q` sair, números para escolher, `n`/`a`
para paginar.

**Abre como uma aplicação.** Num terminal, o `ft42` usa o ecrã alternativo,
como o `vim` ou o `htop`: um ecrã só, sem histórico para onde rolar, e ao sair
o terminal volta como estava. O que não cabe na altura da janela é cortado, e
`n`/`a` mostram o resto. As setas funcionam ao escrever: para os lados mexem o
cursor, para cima e para baixo percorrem o que já escreveste (guardado em
`~/.ft42/historico`, sem as teclas de uma letra).

**Os enganos dão uma dica, não um traceback.** Um comando ou uma opção mal
escritos dizem o que não se percebeu e propõem o mais parecido
(`ft42 projet` → *did you mean project?*). Ctrl-C sai em silêncio. Um erro
inesperado é uma linha; `--debug` mostra o resto.

### `ft42 rendu`: os exames numa pasta, como no examshell

Escrever um programa de C dentro do ecrã não é prático. O `ft42 rendu` faz o
que o examshell faz: põe o exercício em `~/ft42-rendu/subject/` (o
`subject.txt` e os ficheiros que o enunciado dá) e espera a resposta em
`~/ft42-rendu/rendu/<exercício>/`, que se abre no vim, no VS Code ou no que
for. `grademe` (ou enter) compila e corre a resposta contra a referência, com
os mesmos casos, funções permitidas e sanitizer do resto do ft42: passa, e
vêm os parabéns e o exercício seguinte; falha, e vêm os argumentos, o esperado
e o obtido — e o mesmo exercício fica à espera.

A pasta é permanente: o que se escreve nunca é apagado, e quem falha corrige
o que falta em vez de reescrever tudo. `--rank 03` escolhe o rank, `--track
make` ou `--track python` os outros trilhos de ficheiro, `--random` sorteia o
próximo, `--next` salta e `--dir` muda a pasta.

`--watch` vigia o ficheiro e corrige a cada gravação, sem trocar de janela.
`--exam` é o simulador: sorteia um exercício por nível, só sobe quando passa e
conta o tempo (`--minutes`, 180 por omissão). `--review` traz de volta o que se
resolveu há mais de três dias, primeiro o que custou mais; `--weak` monta a
sessão com exercícios dos conceitos onde mais se falha. Quando o exercício é
«repara este código» (o `broken_gnl`), o ficheiro partido já está à espera em
`rendu/`.

Os comandos que nasceram em português têm nome inglês também: `path`,
`read`, `language`, `declare`, `exam`, e `--level`, `--forget`, `--all`,
`--minutes`, `--version`. Os dois funcionam sempre. Para terminais que desenham
mal os símbolos há um terceiro aspecto, `ascii`.

**Setas.** Em qualquer lista, ↑ e ↓ movem um cursor e enter (ou →) abre o item
marcado; ← ou Esc voltam atrás (no início não fecham nada: sair é `q`); PgUp e
PgDn mudam de página, e nas pontas da lista as setas também. Escrever o número
continua a funcionar. Num exercício, onde se escreve a resposta, as setas
editam o texto e percorrem o histórico, como numa shell.

### `ft42 project`

| Opção | O que faz |
|---|---|
| `-v`, `--verbose`, `--live` | cada fase e cada teste à medida que correm; um que falhe leva o porquê, a dica (`→`) e as linhas da prova (`│`) |
| `--failures` | com `-v`, só os testes que falham |
| `-q`, `--quiet` | só a linha do veredito |
| `--json` | o relatório inteiro em JSON, para scripts e CI |
| `--min LEVEL` | esconde o que está abaixo de `hint`, `warn`, `leak`, `fail` ou `blocker` |
| `--evidence N` | linhas de prova por achado (6 por omissão; 0 esconde) |
| `--no-hints` | sem as dicas do que fazer |
| `--brief` | só os títulos |
| `--no-notes` | sem a nota sobre o subject no fim |
| `--only F1,F2` / `--skip F1,F2` | escolher fases (`deliverables` e `build` correm sempre) |
| `--list-phases` | as fases e o que cada uma verifica |
| `--fail-fast` | parar na primeira fase que deixe uma falha |
| `--subject ID` | usar este contrato em vez de o detectar |
| `--audit` | o script de auditoria (Born2beroot) |

O código de saída é 0 se a moulinette aceitaria, 1 se rejeitaria, 2 num engano
de uso.

**Tudo cabe de 40 a 120 colunas.** Uma linha que transborda não é só feia: o
terminal dobra-a sozinho e desalinha tudo o que vem depois, o que num ecrã de
exercício faz o diagnóstico parecer outro. Um teste desenha as 228 páginas da
biblioteca, a lista dos 838 exercícios e o changelog inteiro em quatro larguras,
e falha se **uma** linha de prosa transbordar.

As linhas de **código** ficam de fora de propósito: dobrá-las ou cortá-las
estraga-as, e algumas são saída literal de programas que encurtar tornaria
falsa.

---

## Porque não usámos nenhuma das duas como está

Medimos as duas sobre código real e ambas quebram a confiança, em sentidos
opostos.

**O examshell dava PASS a código que não compila.** O motor mata o tester por
timeout aos 10 s, o que deixa os binários `out1`/`out2` para trás. Na execução
seguinte o `gcc` falha e não escreve o `out2`; o binário obsoleto sobrevive, é
executado, e todos os diffs passam. Reproduzido com um `ft_strlen.c` que tem
`int i` sem ponto e vírgula: `PASSED 🎉`, exit code 0. Causa raiz: 56 dos 76
testers nunca verificavam o código de saída do compilador.

**A francinette dava FAIL a código correcto.** Reportou `Failed tests: strlcat`
sobre um `ft_strlcat` que comparámos com o `strlcat` do libbsd em 65 combinações
— zero divergências. O que ela viu foi um `15 byte(s) leaked` do
AddressSanitizer em `war-machine/tests/.../ft_strlcat/main.c:34`, que é um
`malloc(15)` no `main.c` **do próprio harness**, sem um único `free`. A fuga era
do teste e foi atribuída ao aluno.

Um falso PASS faz entregar com confiança errada. Um falso FAIL faz perder horas
a caçar um bug que não existe.

---

## Os quatro requisitos, e onde estão

| requisito | onde está |
|---|---|
| **corretude funcional** | oráculo em todos os trilhos, e harness por função nos projetos |
| **memory safety** | fase `memória` nos projetos e passagem com sanitizer nos 70 exames, com a culpa atribuída |
| **Norma 42** | fase `norma`, com o `norminette` e o âmbito limitado ao que entregas |
| **benchmark** | push_swap: 5 amostras por tamanho e a **nota** que tirarias |

A fase de memória foi a última a ser ligada, e a sua ausência era o maior buraco
da ferramenta: as flags do sanitizer existiam em `runner.SANITIZE`, o módulo que
atribui a culpa existia e estava testado — e **nada chamava nenhum dos dois**. O
pipeline só dizia ao aluno para correr o sanitizer ele próprio.

---

## O conceito central: atribuição

Cada veredito diz **de quem é a culpa**:

```python
Fault.STUDENT      # o teu código
Fault.HARNESS      # o código de teste
Fault.EXERCISE     # o enunciado ou a solução de referência
Fault.ENVIRONMENT  # runtime, libc, toolchain
Fault.UNKNOWN      # indeterminado — e na dúvida não se culpa ninguém
```

`core/attribution.py` lê a stack trace do ASan ou do valgrind, filtra os frames
de runtime e encontra o primeiro frame atribuível de dentro para fora. Se existir
um frame do aluno, a culpa é dele, mesmo que o `main()` seja do harness. Se só
existirem frames do harness, **não conta contra a pessoa**.

Os testes deste módulo usam a saída literal do LeakSanitizer que capturámos.

### Uma fuga segue a posse, não o acesso

A regra "culpar o frame mais interno" está certa para um **erro** — quem
desreferenciou o ponteiro inválido foi quem o fez. Para uma **fuga** está ao
contrário: uma função como o `ft_strdup` existe **para** alocar, e o que ela faz
é entregar a posse ao chamador.

    malloc ← ft_strdup(aluno) ← teste(harness)

Esta pilha é a mesma em dois casos diferentes: o teste não libertou o que
recebeu, ou o `ft_strdup` perdeu memória lá dentro. **A pilha não os
distingue.**

O que resolve a ambiguidade é uma premissa **verificada**: se o harness liberta
sempre o que recebe, o primeiro caso não existe. Há um teste que corre o harness
inteiro contra um libft real e falha se aparecer uma fuga — e é esse teste que
torna o `trust_harness=True` do pipeline legítimo. Sem ele, volta-se a seguir a
posse e na dúvida não se culpa ninguém.

Isto apanhou um bug meu: o `teste_ft_lstmap.c` passava `NULL` como `del` ao
`ft_lstclear`. O subject não define esse caso, e uma implementação correcta pode
fazer `if (!lst || !del) return;` — que não liberta nada. O harness leakava, e o
sanitizer reportava a fuga no `ft_lstnew` do aluno: o falso-FAIL da francinette,
reproduzido por mim.

### O bug nº1, que era invisível

`malloc(strlen(s))` sem o `+1` dá a **saída certa** — o `'\0'` escrito no byte a
mais quase sempre pertence a outra coisa do mesmo programa — e não rebenta.
Passava os 17 casos do `ft_strdup` sem uma queixa. Na moulinette, esse byte
pertence a outra coisa.

A passagem com sanitizer apanha-o. **O que ela não apanha**, e vale dizer: os
`main.c` dos exames vieram do examshell e usam buffers folgados (o do `ft_strcpy`
aloca 100 bytes para strings curtas), e um off-by-one que caia dentro desse
buffer não é um acesso inválido. Apertá-los tornaria o ft42 mais estrito que o
exame — a direcção do falso-FAIL — e por isso não se faz.

---

## A escada: de quem não sabe nada a quem sabe muito

`packs/curriculum.toml` tem **87 conceitos** em seis níveis, do "o que é um
terminal" ao "servir muitos clientes ao mesmo tempo". Cada conceito declara
pré-requisitos; cada exercício declara o que exige e o que ensina.

Isto também apanha erros de conteúdo. Três conceitos de Python estavam na escada
**sem nada que os ensinasse** — declaráveis, mas nunca conquistáveis. Um teste
percorre os quatro trilhos a partir de "abri o terminal" e falha se algum
exercício estiver trancado quando chega a sua vez.

Um conceito fica dominado quando passas um item que o ensina, **ou** quando o
declaras — para quem já sabe não ter de repetir o básico. Daí saem de graça:

- quem chega do zero vê **um** passo seguinte: "o que é um terminal";
- quem declara o nível salta direito ao que lhe interessa;
- "como chego a servir HTTP?" responde com a escada em ordem de estudo: 29
  passos do zero, 5 para quem domina o intermédio;
- um exercício acima do teu nível diz o que exige e por onde começar — **e abre-se
  igual**.

### Nada está trancado

**Qualquer exercício abre-se a qualquer momento, desde o primeiro arranque.** A
escada é uma sugestão e serve para responder «o que faço agora?»; nunca para
responder «não podes».

Houve uma versão com um ecrã de trancado à frente do exercício. Tinha uma saída
(`f`, fazer mesmo assim) e continuava errado: um ecrã à frente é uma porta, e
quem entrava para fazer uma coisa concreta não conseguia. O aviso passou para
**dentro** do exercício, ao lado do enunciado:

```
  ↑ aviso  isto costuma vir depois de: ponteiros, malloc, strings. b abre a
           página do conceito, j diz que já sabes — e ninguém te impede de o
           fazer agora.
```

A marca nas listagens é `↑` («vem acima de onde estás»), não um cadeado: um
cadeado desenhava uma parede onde não há nenhuma.

O `j` — e, fora da aplicação, `ft42 declarar makefile` ou `ft42 declarar
--nivel 2` — declara o que já sabes: tira o aviso, acerta a escada e muda o que
o `enter` propõe a seguir. As declarações ficam guardadas, arrastam os
pré-requisitos (quem diz saber ponteiros sabe variáveis) e desfazem-se com
`--esquecer`.

Não é batota: o que se declara não conta como conquistado nos números, e um
exercício feito fora de ordem é avaliado exactamente da mesma forma.

**A biblioteca é sempre livre.** As 228 páginas estão abertas desde o primeiro
arranque — ler nunca depende de progresso.

### A primeira pergunta é a língua

Quem abre a ferramenta pela primeira vez escolhe a língua antes de tudo:

```
 ESCOLHE A LÍNGUA · CHOOSE YOUR LANGUAGE · CHOISIS TA LANGUE
  • 1  português  46/46 páginas da biblioteca · activa
  · 2  English    46/46 páginas da biblioteca
  · 3  français   46/46 páginas da biblioteca
```

Uma vez só: depois de escolher, o ecrã **troca-se** pelo menu em vez de ficar
debaixo dele (senão o `i` voltaria aqui para sempre). Muda-se quando se quiser,
pela opção *Língua* do menu ou pelo `l` da biblioteca. A escolha estava num
comando (`ft42 lingua fr`) que quem chega não conhece.

Honestidade: a **biblioteca** está nas três línguas; os **enunciados** dos
exercícios estão em português. O ecrã diz isso.

### O início é um menu, não um exercício

A primeira versão abria com «a seguir» e **um** exercício. Esse exercício é
sempre o primeiro destrancado do nível mais baixo — shell — e por isso quem
abria a ferramenta via shell e mais nada. Depois juntou-se-lhe um bloco «também
podes começar» por baixo: continuava errado de origem, porque o início decidia
e as escolhas eram a nota de pé de página.

Agora o início pergunta **o que queres fazer** e lista tudo:

```
  O QUE QUERES FAZER
  • 1  Shell               12/50 · o terminal, de `pwd` a scripts
  • 2  Makefile             0/50 · de um alvo ao Makefile do libft
  • 3  Exames               0/70 · rank 02 a 06, importados e corrigidos
  • 4  Python               0/10 · a linguagem e a disciplina de testes
  • 5  Exame cronometrado  180 minutos com relógio, como o real
  • 6  Biblioteca        46/46 páginas · ler sobre um conceito
  • 7  Projetos            24 contratos · avaliar o que vais entregar
  • 8  Progresso            o que já fizeste, e onde tropeças mais

  enter  continuar onde ficaste — Pastas e caminhos `shell/004`
```

O caminho guiado continua a existir, como **uma** das opções: o `enter` leva ao
exercício seguinte sem se decidir nada. O menu não se reorganiza com o
progresso — só as contagens mudam — porque um menu que muda de forma obriga a
reaprender a navegação a cada passo.

O **exame cronometrado** passou a estar aqui pela mesma razão: existia desde a
0.6.0 e só se chegava lá por `ft42 exame`, isto é, só para quem já sabia que
existia.

E dentro da biblioteca, `l` troca a língua. Ela estava **escrita** no topo
daquele ecrã e só se mudava pela linha de comandos: quem lê em francês tinha de
sair da ferramenta para o dizer.

---

## O conteúdo

### Exercícios — 838

| Trilho | Quantos | Nível | Como é avaliado |
|---|---|---|---|
| **shell** | 213 | 0–4 | oráculo: a resposta e a referência correm na mesma pasta, e comparam-se stdout, stderr, status e a árvore de ficheiros |
| **Makefile** | 212 | 1–4 | transcrito: para cada passo, que ficheiros nasceram, mudaram ou desapareceram — cobre relink, recompilação selectiva e `clean`/`fclean`/`re` |
| **exames** | 201 | 2–5 | oráculo de C: o teu `.c` compilado com o mesmo `main` da referência, funções proibidas por `nm -u`, e uma passagem com **sanitizer** depois de os casos passarem |
| **Python** | 212 | 4–5 | oráculo em processos separados; sintaxe verificada com `ast.parse` antes de correr, e `import` proibidos pela **estrutura** e não por `grep` |

Cada exercício traz enunciado, solução de referência, pistas que ficam mais
concretas a cada falha, e uma explicação que ensina o conceito. **A solução
aparece depois de três tentativas falhadas**, e o contador reinicia quando
acertas.

**Acertar segue para o seguinte.** Não há que voltar à lista e escolher: a
resposta certa abre o exercício seguinte do mesmo trilho — e, num exame, do
mesmo rank — com a explicação do que acabaste de resolver por cima. Até aqui
essa explicação só aparecia a quem falhasse três vezes, e quem acertava à
primeira nunca a lia. Quando o trilho acaba, o avanço dá a volta e vai buscar o
que ficou atrás.

O alvo é **200 por trilho**, numa progressão de dificuldade, com cada conceito
explicado na biblioteca como um man simplificado. O plano por lotes, com o mapa
do que entra em cada um, está em `docs/CONTEUDO.md`. Cada lote só fecha quando a
solução de referência de **todos** os seus exercícios passa o próprio oráculo.

### Biblioteca — 228 páginas em três línguas, ~136 000 palavras

Uma página por conceito, em `packs/library/<conceito>.<lingua>.md`. A cobertura
é exacta por desenho: **só nasce a página que um exercício referencia**, e dois
testes prendem as duas pontas — nenhuma página puxada falta, e nenhuma página
existe sem um exercício que a puxe. É o que impede uma biblioteca de crescer sem
fim.

A tecla `b` num exercício salta para a página que o explica.

As tabelas — que são metade do valor das páginas — alinham-se em colunas quando
cabem, e quando não cabem cada linha passa a ser o termo com a explicação
recuada por baixo. Uma tabela não se reflui como prosa, mas também não se deixa
transbordar.

**Português, inglês e francês**, os três completos. São traduções, não
transliterações: os exemplos são adaptados à língua, e o código **não** se traduz —
um teste verifica que marcadores como `.PHONY`, `ar rcs`, `$@` e `'\0'`
sobreviveram.

Quatro testes prendem a qualidade, cada um a tapar uma forma de fingir que se
traduziu: paridade de estrutura, substância (≥180 palavras), não ser uma cópia do
português, e os títulos das secções serem traduzidos. Uma tradução em falta recua
para a portuguesa em vez de mostrar um ecrã vazio.

### Projetos — 24 contratos

`ft42 project` corre doze fases sobre uma **cópia isolada**: entregáveis,
ficheiros a mais, norma, build, funções proibidas, protótipos, símbolos, funções,
**memória**, programa e limpeza.

A ideia que torna isto possível é **o subject como dados**. Cada projeto declara
num `subject.toml` os ficheiros obrigatórios, as funções permitidas, os
protótipos e as regras do Makefile — e o relatório é o diff entre o contrato e a
realidade. É daí que saem as dicas do que falta. O contrato tem uma `version`,
porque os subjects mudam.

Os cinco contratos de C cobrem as **cinco formas diferentes** que os projetos do
Common Core têm, e cada forma precisou de uma peça nova:

| Projeto | A forma | O que exigiu |
|---|---|---|
| **libft** | biblioteca | harness com **as 43 funções** (34 obrigatórias + 9 de bónus), cada uma no seu processo: um `ft_strdup` que rebenta não leva consigo os testes das outras |
| **ft_printf** | biblioteca variádica | 70 casos comparados com o `printf` real — output **e** valor devolvido |
| **push_swap** | programa | não há saída certa: avalia-se **aplicando as operações** à pilha e vendo se fica ordenada |
| **get_next_line** | sem Makefile | `produces` opcional; compila-se com cinco valores de `-D BUFFER_SIZE`, de 1 a 1 000 000 |
| **Born2beroot** | configuração de uma VM | não se avalia de fora: gera um script de 38 verificações para correr **dentro** da máquina |

#### Codexion — threads, com o log como oráculo

O Codexion (o philosophers com dongles, cooldown e escalonador `fifo`/`edf`)
usa o motor de C — entregáveis, norma, build, funções permitidas — e um
`verificar.py` que corre 12 simulações (e 7 invocações inválidas) e lê o log
de cada uma: o formato,
dois dongles antes de compilar, vizinhos nunca a compilar juntos, o cooldown,
o burnout anunciado até 10 ms depois, o fim quando todos compilaram, os
argumentos inválidos recusados, as variáveis globais (pelo `nm`) e as fugas
(pelo valgrind). Os tempos dependem da máquina, por isso as tolerâncias são
largas e um burnout num caso viável só é falha se se repetir: com os CPUs
todos ocupados, a referência dos testes continua sem uma falha.

#### Inception — lido de fora, auditado dentro da VM

O Inception tem um motor próprio (`core/composeprojeto.py`, `linguagem =
"docker"`) que lê o repositório sem Docker: **credenciais no git** (o que um
`git add .` levaria — o subject chumba por isso), `FROM` só Alpine/Debian com
versão e nunca `latest`, passwords nos Dockerfiles, `tail -f`/`sleep
infinity`/`while true`/`bash` como processo principal, o compose (build,
imagem com o nome do serviço, `restart`, rede, volumes com nome em
`/home/<login>/data`, só o nginx na 443), TLS só 1.2/1.3, o administrador sem
«admin», e o README com as quatro comparações. O que só se vê com a stack a
correr fica para o `auditoria.sh`, dentro da VM.

#### Os projetos de Python — 17 contratos

Os módulos de Python (Growing Code ao FuncMage) e os projetos grandes
(A-Maze-ing, Fly-in, call me maybe, Pacman, RAG) têm um motor próprio,
`core/pyprojeto.py`, com `linguagem = "python"` no contrato. As fases:
entregáveis (e onde está o ficheiro, se estiver na pasta errada), lixo
(`__pycache__`, venvs), sintaxe, **funções e módulos autorizados lidos da AST**,
anotações e docstrings, `flake8` e `mypy` (com as flags do `make lint`),
Makefile, README e `.gitignore`, e **os exemplos do subject**.

Os contratos saíram dos subjects com o `tools/ler_subject.py` (factos, nunca o
texto) e o `tools/contrato_py.py`. A regra é não acusar código certo:

- um exemplo só compara a saída palavra por palavra (`exato = true`) depois de
  confirmado à mão que é determinista — o Growing Code todo é;
- quando só parte da saída está no subject (o que as funções do The Codex
  devolvem), verifica-se essa parte (`contem`) e a frase à volta é tua;
- um traceback pedido pelo subject (`ft_alembic_4`, `ft_kaboom_1`) não é falha;
- um `ModuleNotFoundError` de pandas ou pydantic é do **ambiente**, não teu;
- os erros do mypy que o subject provoca de propósito são avisos.

Cada contrato tem uma solução de referência nos testes que tem de passar sem
uma única falha.

A lógica específica de um projeto não vive no núcleo: se existir
`packs/projetos/<id>/verificar.py`, o pipeline chama-a.

Os contratos são alcançáveis pelo menu (`t`, depois **Projetos**), não só pelo
comando. Estiveram escondidos durante um tempo — prontos, a funcionar, e com o
menu a dizer «por construir». Numa ferramenta cuja primeira prioridade é a
navegação, uma parte que só existe se já souberes que existe não conta.

---

## Regras que o motor impõe, cada uma de um bug medido

- O binário de destino é apagado **antes** de compilar, e o exit code do
  compilador é sempre verificado → o falso PASS não volta.
- `-Wall -Wextra -Werror -std=gnu17`. O `gnu17` é deliberado: o subject oficial
  declara callbacks como `int (*cmp)()`, e do C23 em diante `()` passou a
  significar `(void)`, o que deixou exercícios sem compilar nem na referência.
- Comparação **sempre em processos separados**: o `write()` não tem buffer e o
  `printf` tem, por isso no mesmo processo os blocos saem trocados.
- Timeout mata o **grupo** de processos, não o subshell.
- As bibliotecas vão no **fim** da linha de ligação. Não é cosmético: o linker lê
  da esquerda para a direita, e uma biblioteca antes das fontes é descartada.
- **Não se compara com comportamento indefinido.** O `strncmp` compara-se pelo
  **sinal**, porque a norma C só define "menor, igual ou maior que zero"; e as
  `is*`/`toupper`/`tolower` comparam-se com a **definição do subject**, porque a
  libc com valores negativos é UB.
- O que o **git segue** é o que a moulinette vê: um `.o` ignorado pelo
  `.gitignore` não é entregue.

### Segurança

As respostas correm isoladas por `bubblewrap`: o sistema entra só de leitura, a
pasta de trabalho é a única coisa escrevível, `HOME` aponta para lá, e não há
rede. Sem `bwrap`, há um modo degradado que recusa padrões destrutivos — e que
**diz que não é uma fronteira de segurança**.

Medimos porque isto importa: antes, uma resposta apagava ficheiros fora da
sandbox e `$HOME` apontava para a pasta pessoal real. Numa ferramenta para quem
está a aprender `rm`, experimentar podia destruir o próprio trabalho.

A mesma jaula vale para os **projetos**: o `make` do teu Makefile, os binários
de teste, a passagem com sanitizer e os casos dos projetos de Python correm
dentro dela, com o projeto copiado. Um Makefile que tente escrever na pasta
pessoal, ler o `~/.bashrc` ou ver as tuas variáveis de ambiente não consegue
fazer nenhuma das três.

E mais três barreiras, para o que corre mal sem malícia:

- **saída limitada a 8 MiB** por processo: um `while (1) printf(...)` é parado
  e explicado, em vez de encher a memória até a máquina cair;
- **ambiente limpo**: o que corre não herda as tuas variáveis (tokens, chaves
  de API), só um `PATH` e o essencial;
- **o progresso sobrevive a um disco estragado**: uma base de dados danificada
  é guardada à parte (`progress.db.danificada-<data>`) e começa-se outra, e
  uma pasta sem escrita dá uma frase que diz o que fazer, não um traceback.
  `FT42_DIR=/outra/pasta` muda o sítio dos dados.

---

## Estado e plano

| Fase | Estado |
|---|---|
| 1 Navegação | ✅ |
| 2 Makefile | ✅ 212 exercícios |
| 3 Biblioteca | ✅ 228 páginas: pt, en, fr |
| 4 Exames (70 exercícios) | ✅ incluindo o modo cronometrado |
| 5 Testers de projeto | ✅ 24 contratos: C (com o Codexion), 17 de Python e o Inception |
| 6 Python | ✅ 212 exercícios, 33 páginas e os testers dos projetos |
| 7 Acabamento | ✅ |

Plano completo, com o registo de riscos, em `docs/PLANO.md`.

**Ainda sem tester:** NetPractice, TAP, treenity e Agent Smith — formas que
pedem peças novas (configuração de rede, um agente com LLM).

## Correr os testes

```bash
python3 -m pytest tests/ -q
```

São **520 funções de teste** e leva alguns minutos, porque metade do que se testa
são compilações e execuções a sério. Para só o conteúdo, mais rápido:

```bash
ft42 --ci doctor      # valida os exercícios e os 24 contratos, ~1 min
```

## Contribuir

Ideias, exercícios e correções são bem-vindos. Vê o
[CONTRIBUTING.md](CONTRIBUTING.md) para pôr a correr, testar e abrir um PR. Uma
falha de segurança reporta-se em privado — ver [SECURITY.md](SECURITY.md).

## Licença

[Apache License 2.0](LICENSE). O conteúdo de teste (exercícios, casos e páginas
da biblioteca) é próprio, escrito de raiz; o ft42 inspirou-se na francinette e
no 42_examshell sem copiar o seu código — ver o [NOTICE](NOTICE).
