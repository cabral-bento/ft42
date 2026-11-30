# ft42

Ferramenta única para o percurso da 42: testar projetos, praticar exercícios de
exame, treinar shell e Makefile, e aprender — da Piscine ao fim do Common Core.

Nasce da junção de duas ferramentas existentes, **não** da cópia delas:

- **francinette** (`~/francinette`) — motor de 1174 linhas de Python, abandonada
  pelo autor, só testada em macOS. Deu-nos as boas ideias: cópia que respeita o
  `.gitignore`, deteção automática do projeto, deteção de bónus pelo Makefile,
  cruzamento entre funções esperadas e presentes.
- **42_examshell** (`~/Documents/42_examshell`) — 76 exercícios de exame dos ranks
  02 a 06 e um menu interativo. Deu-nos o modelo de prática.

Os testes do `ft42` são **próprios**, escritos de início. Não vendoriza os suites
de terceiros da francinette.

---

## Porque não usámos nenhuma das duas como está

Medimos as duas sobre código real e ambas quebram a confiança, em sentidos opostos.

**O examshell dava PASS a código que não compila.** O motor mata o tester por
timeout aos 10 s, o que deixa os binários `out1`/`out2` para trás. Na execução
seguinte o `gcc` falha e não escreve o `out2`; o binário obsoleto sobrevive, é
executado, e todos os diffs passam. Reproduzido com um `ft_strlen.c` que tem
`int i` sem ponto e vírgula: `PASSED 🎉`, exit code 0. Causa raiz: 56 dos 76
testers nunca verificavam o código de saída do compilador.

**A francinette dava FAIL a código correcto.** Reportou `Failed tests: strlcat`
sobre um `ft_strlcat` que comparámos com o `strlcat` do libbsd em 65 combinações
de `dst`, `src` e `dsize` — zero divergências. O que ela viu foi um
`15 byte(s) leaked` do AddressSanitizer em
`war-machine/tests/Part1_functions/ft_strlcat/main.c:34`, que é um `malloc(15)`
no `main.c` **do próprio harness**, sem um único `free` no ficheiro. A fuga era do
teste e foi atribuída ao aluno.

Um falso PASS faz entregar com confiança errada. Um falso FAIL faz perder horas a
caçar um bug que não existe. É daqui que sai o conceito central do `ft42`.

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

`core/attribution.py` lê a stack trace do AddressSanitizer ou do valgrind, filtra
os frames de runtime e encontra o primeiro frame atribuível de dentro para fora.
Se existir um frame do aluno, a culpa é dele, mesmo que o `main()` seja do harness.
Se só existirem frames do harness, a culpa é do harness e **não conta contra a
pessoa** (`Report.exit_code == 2`, não 1).

Os testes deste módulo usam a saída literal do LeakSanitizer que capturámos.

---

## A escada: de quem não sabe nada a quem sabe muito

O requisito é servir os dois extremos e **subir** com a pessoa. Isso não se resolve
com uma etiqueta de dificuldade em cada exercício; resolve-se com um grafo de
conceitos, em `packs/curriculum.toml` — **79 conceitos** em seis níveis, do "o que
é um terminal" ao "servir muitos clientes ao mesmo tempo".

| Nível | | Conceitos |
|---|---|---|
| 0 | começar do zero | 7 |
| 1 | iniciante | 11 |
| 2 | base | 10 |
| 3 | intermédio | 20 |
| 4 | avançado | 17 |
| 5 | perito | 14 |

Cada conceito declara pré-requisitos; cada item (exercício, projeto, página)
declara o que exige e o que ensina. Um conceito fica dominado quando passas um item
que o ensina, **ou** quando o declaras — para quem já sabe não ter de repetir o
básico. Daí saem de graça:

- **Quem chega do zero** vê um único passo seguinte: "o que é um terminal". Não lhe
  aparecem ponteiros, threads nem HTTP.
- **Quem já sabe** declara o nível e salta direito ao que lhe interessa: processos,
  parsing, C++, Python.
- **"Como chego a servir HTTP?"** responde com a escada em ordem de estudo: 29
  passos para quem vem do zero, 5 para quem já domina o intermédio.
- Um item trancado nunca diz "não podes": diz o que falta dominar e por onde começar.

Duas medidas de nível, ambas honestas: **alcançado** (até onde chegou, é o que se
mostra) e **completado** (último degrau sólido, sem buracos atrás). A primeira
versão só tinha a estrita e classificava como nível ZERO quem dominava ponteiros e
memória dinâmica, só por nunca ter feito o exercício de "ficheiros e pastas". Um
teste apanhou-o.

---

## Estado

### Pronto e testado — **190 testes a passar**

| Módulo | O que garante |
|---|---|
| `core/verdict.py` | `Severity`, `Fault`, `Finding` (com `why` e `fix`), `Report` |
| `core/attribution.py` | A culpa é de quem a merece (ASan e valgrind) |
| `core/runner.py` | Compilação com exit code verificado, timeout que mata o grupo, deteção de sinal |
| `core/sandbox.py` | Cópia isolada que respeita o `.gitignore`; nunca escreve no original |
| `core/progress.py` | Tentativas, tempos, taxa de falha, "mostrar solução após 3 falhas" |
| `core/curriculum.py` | A escada: conceitos, pré-requisitos, o que está destrancado, onde a pessoa está |
| `core/content.py` | Conteúdo em TOML, validado ao carregar — um erro de conteúdo nunca chega ao aluno |
| `core/shellex.py` | Exercícios de shell avaliados por oráculo; revelação da solução |
| `core/shellpack.py` | Carregamento e validação do pack de shell |

### Pack de shell — **50 exercícios**, do primeiro `pwd` a scripts robustos

| Ficheiro | Exercícios | Nível |
|---|---|---|
| `01-primeiros-passos.toml` | 001–012 | 0 — nunca abriu um terminal |
| `02-redirecao-e-pipes.toml` | 013–026 | 1 — redireção, pipes, permissões |
| `03-procurar-e-filtrar.toml` | 027–042 | 2 — grep, find, sed, awk, pipelines |
| `04-scripts.toml` | 043–050 | 2–3 — argumentos, condições, ciclos, robustez |

Cada exercício traz enunciado, solução de referência, pistas progressivas e uma
explicação que ensina o conceito (não só a resposta). A dificuldade é monótona: um
exercício nunca é mais fácil que o anterior, e um teste prende isso.

**Avaliação por oráculo.** A resposta do aluno e a solução de referência correm
sequencialmente na **mesma pasta, no mesmo caminho absoluto**, e comparam-se
stdout, stderr, código de saída e a árvore de ficheiros resultante. Nenhuma saída
esperada é escrita à mão, o que traz três vantagens: não desatualiza, aceita
qualquer resposta que produza o efeito correcto (`ls | wc -l` e `ls -1 | wc -l`
passam ambas), e trata sem código especial os exercícios cujo efeito é no disco.

O caminho tinha de ser o mesmo nos dois lados — a primeira versão corria `ref/` e
`usr/` em paralelo, e então o `pwd`, logo o primeiro exercício, falhava sempre.

**Revelação da solução.** Primeira falha: pista vaga. Segunda: pista concreta.
Terceira: solução e explicação completa. O contador vive no progresso em disco, por
isso vale para qualquer pack sem uma linha por exercício, e reinicia quando se
acerta.

Regras que o motor impõe, cada uma vinda de um bug medido:

- O binário de destino é apagado **antes** de compilar → o falso PASS não volta.
- O código de saída do compilador é sempre verificado.
- `-Wall -Wextra -Werror -std=gnu17`. O `gnu17` é deliberado: o subject oficial
  declara callbacks como `int (*cmp)()`, e do C23 em diante `()` passou a significar
  `(void)`, o que deixou os exercícios de listas ligadas sem compilar nem na
  referência.
- Comparação **sempre em processos separados**: `write()` não tem buffer e `printf`
  tem, por isso no mesmo processo os blocos saem trocados.
- Timeout mata o grupo de processos, não o subshell.

### Por construir

Os restantes `packs/` (projetos, exames, 50 exercícios de Makefile,
biblioteca de aprendizagem em pt/en/fr), `ui/` com o menu e o CLI, e os testers dos
projetos a partir do push_swap.

Plano completo em `../testador42/docs/PLANO_UNIFICADO.md`.

---

## Como usar

Sem instalação. Sem dependências externas além da biblioteca padrão do Python 3.11+.

```bash
cd ~/Desktop/42-School/ft42
./bin/ft42
```

Isso abre o menu. Para ir directo ao que queres:

| Comando | O que faz |
|---|---|
| `./bin/ft42` | menu interativo |
| `./bin/ft42 shell` | continua de onde paraste, exercício a exercício |
| `./bin/ft42 shell 22` | abre o exercício 22 |
| `./bin/ft42 shell pipe` | abre o exercício cujo título tem "pipe" |
| `./bin/ft42 list` | os 50 exercícios, com ✔ feitos e 🔒 trancados |
| `./bin/ft42 next` | o teu nível e o que fazer a seguir |
| `./bin/ft42 progress` | escada de conceitos e onde tropeças mais |
| `./bin/ft42 doctor` | confirma as ferramentas instaladas |
| `./bin/ft42 reset 22` | apaga o histórico de um exercício |

Para o ter em qualquer pasta:

```bash
echo "alias ft42='$HOME/Desktop/42-School/ft42/bin/ft42'" >> ~/.bashrc
source ~/.bashrc
```

### Dentro de um exercício

Escreves a resposta e submetes com uma **linha vazia** (respostas de várias linhas
são suportadas — os exercícios 043 em diante precisam delas). Durante um exercício:

- `:pista` — a pista do momento, sem gastar tentativa
- `:solucao` — só funciona depois de três falhas
- `:saltar` — passa ao seguinte
- `:sair` — termina a sessão

O progresso fica em `~/.ft42/progress.db` e persiste entre sessões. Usa
`--db ficheiro.db` para o guardar noutro sítio (útil para experimentar).

## Correr os testes

```bash
python3 -m pytest tests/ -q
```
