# Plano de conteúdo: 200 exercícios por trilho, e a biblioteca como um man

> «vamos precisar de 200 exercícios para todo o python que engloba tudo mas de
> uma forma progressiva em questão à dificuldade delas»
>
> «o mesmo tem que servir para todos os outros, shell makefile e c, com os
> conceitos na biblioteca bem explicado como um man mas só que
> simplificadamente melhor»

Este é o documento de trabalho da expansão. Vive aqui, e não na cabeça de
ninguém, porque é trabalho de muitas sessões: o que está feito está marcado, e
o que falta está na ordem em que se faz.

## O tamanho real

| trilho | agora | alvo | falta |
|---|---|---|---|
| shell | **200** | 200 | **0** |
| make | **200** | 200 | **0** |
| exames (C) | 70 | 200 | 130 |
| python | **200** | 200 | **0** |
| **exercícios** | **670** | **800** | **130** |
| conceitos na escada | 107 | ~120 | ~13 |
| páginas de biblioteca | 198 | ~360 | ~162 |

Nenhum número destes é negociável para baixo, mas também não se cumpre num
empurrão: cada lote tem de passar a suite, e a suite corre **a solução de
referência de cada exercício contra o próprio oráculo**. Conteúdo mau não
chega ao fim do lote.

## A regra que torna isto possível

Um exercício novo custa pouco. Um **conceito** novo custa três páginas de
biblioteca (pt, en, fr), porque dois testes se seguram um ao outro:

- `test_paginas_cobrem_tudo_o_que_e_puxado` — todo o conceito que um exercício
  exige ou ensina tem de ter página;
- `test_nao_ha_paginas_que_ninguem_puxa` — nenhuma página existe sem um
  exercício que a puxe.

Daí a escolha de **conceitos largos**: 12 para todo o Python em vez de 26.
Menos páginas, cada uma com mais substância — que é exactamente o que um man
bem feito é.

## O formato de página: um man simplificado, e melhor

Um man é a melhor forma já inventada de responder «o que é isto e como se
usa» — e a pior de ensinar. O que se aproveita é a **estrutura**: saber sempre
onde está a resposta. O que se corrige é o resto: o man assume que já sabes.

Cada página passa a ter, por esta ordem:

```markdown
# <título legível>

## o que é
Uma frase. A definição que se guarda de cabeça.

## como se escreve
    a forma, ou as formas, em bloco de código

## como funciona
A explicação de verdade — o corpo que estas páginas já têm.

## exemplos
Do mais simples ao que se usa a sério, com a saída à vista.

## erros comuns
| o que se escreve | o que acontece | o que se queria |

## ver também
Os conceitos vizinhos, pelos nomes que a escada lhes dá.
```

As três línguas têm as **secções traduzidas** (já há um teste para isso) e os
blocos de código **idênticos** (também já há).

## Ordem de trabalho

1. **Formato e testes que o obrigam** — o teste que exige as secções de man em
   todas as páginas, nas três línguas. Sem ele, o formato é uma intenção.
2. **Python 10 → 200**, por lotes de ~20, cada lote com os conceitos que
   introduz e as páginas desses conceitos.
3. **Shell 50 → 200**, idem.
4. **Makefile 50 → 200**, idem.
5. **C/exames 70 → 200**, idem.
6. **Retrofitar o formato de man** às 138 páginas que já existem.

O 6 vem no fim de propósito: as páginas que existem já ensinam bem, e o que
lhes falta é a estrutura. As que nascem agora nascem com ela.

## O mapa do Python (200)

Doze conceitos largos, e os exercícios por conceito. A progressão é a ordem
dos ids: o `python/001` é `print("ola")` e o `python/200` é um servidor
assíncrono.

| ids | conceito | o que entra |
|---|---|---|
| 001–010 | `python-base` *(feito)* | print, input, argv, listas, dicionários, ficheiros, funções, testes |
| 011–030 | `python-tipos` | int/float/str/bool/None, conversões, `//` e `/`, módulo, `is` vs `==`, verdade e falsidade, `chr`/`ord`, imprecisão do float |
| 031–060 | `python-colecoes` | índices e fatias, métodos de lista, tuplos e desempacotamento, dicionários, conjuntos, aliasing e cópias, mutabilidade |
| 061–090 | `python-controlo` | if/elif, while, for, `range`, `enumerate`, `zip`, break/continue/else, ciclos encaixados, matrizes, `any`/`all` |
| 091–115 | `python-strings` | f-strings, `format`, métodos, `split`/`join`, fatias de texto, `bytes` vs `str`, imutabilidade |
| 116–135 | `python-compreensoes` | compreensões de lista/dicionário/conjunto, expressões geradoras, `map`/`filter`, `lambda`, `sorted(key=)` |
| 136–150 | `python-funcoes` | argumentos por omissão e a armadilha do mutável, `*args`/`**kwargs`, escopo, closures, decoradores, anotações de tipo |
| 151–165 | `python-ficheiros` | `open`/`with`, modos, linhas, `pathlib`, `csv`, `json`, codificações |
| 166–178 | `python-excecoes` | try/except/else/finally, `raise`, excepções próprias, EAFP vs LBYL, `assert` |
| 179–192 | `python-classes` | `__init__`, métodos, `__str__`/`__repr__`/`__eq__`/`__len__`, propriedades, herança, `dataclass` |
| 193–197 | `python-modulos` | `import`, `__name__`, pacotes, `re`, `collections`, `itertools` |
| 198–200 | `python-concorrencia` *(nível 5)* | `threading`, `asyncio`, sockets |

Os dois conceitos que já existem — `python-ambiente` e `python-testes` —
ficam onde estão: o ambiente e os testes atravessam tudo, e cada lote novo
acrescenta-lhes exercícios em vez de lhes dar um bloco só.

## O mapa do shell (200)

| ids | o que entra |
|---|---|
| 001–030 | o terminal: `pwd`, `ls`, `cd`, criar, copiar, mover, apagar, ver, `man`, globbing, nomes com espaços |
| 031–070 | redirecção e pipes: `>`, `>>`, `<`, `2>`, `/dev/null`, `tee`, `grep`, `sort`, `uniq`, `cut`, `tr`, `wc`, `head`/`tail` |
| 071–120 | texto e ficheiros a sério: `sed`, `awk`, `find`, `xargs`, permissões, links, `tar`, `diff`, `stat`, datas |
| 121–170 | guiões: shebang, variáveis, citações, `$(...)`, aritmética, `test`, if/for/while/case, funções, `$?`, `getopts`, here-doc, arrays, expansão de parâmetros |
| 171–200 | robustez e ferramentas: `set -euo pipefail`, `IFS`, `find -print0 \| xargs -0`, sinais, processos, `trap`, descritores, `mktemp`, e guiões compostos de verdade |

## O mapa do Makefile (200)

| ids | o que entra |
|---|---|
| 001–040 | regras, alvos, pré-requisitos, o TAB, `@`, `.PHONY`, `clean`/`fclean`/`re`, variáveis `=` `:=` `?=` `+=` |
| 041–090 | automáticas `$@ $< $^ $?`, regras de padrão, funções de texto (`wildcard`, `patsubst`, `subst`, `addprefix`, `notdir`) |
| 091–140 | condicionais, `include`, `-include`, `foreach`, `call`, `shell`, pré-requisitos só de ordem, `VPATH`, bibliotecas e `ar` |
| 141–180 | dependências automáticas `-MMD -MP`, paralelismo `-j`, recursividade e `-C`, relink, alvos de norma e de sanitizer |
| 181–200 | o Makefile completo de cada projeto do Common Core, com as restrições que a moulinette impõe |

## O mapa do C (200)

Os 70 importados do 42_examshell ficam (ranks 02 a 06). Os 130 novos cobrem o
C que os exames pressupõem e não ensinam:

| ids | o que entra |
|---|---|
| 100–139 | `write`, ciclos, condições, caracteres, conversões, `argc`/`argv` |
| 140–179 | ponteiros, aritmética de ponteiros, arrays, strings à mão, `const` |
| 180–219 | `malloc`/`free`, matrizes, strings dinâmicas, posse da memória |
| 220–259 | `struct`, listas ligadas, ponteiros para função, recursão |
| 260–299 | bits, ficheiros, `read`/`write`, parsing, ordenação, complexidade |

Os ids dos exames importados começam em `exame/02...`; os novos entram num
espaço de ids próprio para não colidirem com o que o examshell numerou.

## Estado

- [x] Formato de página definido (este documento)
- [x] Teste que obriga as secções de man (`tests/test_library.py`, `MAN`)
- [x] Python 011–030 · `python-tipos`
- [x] Python 031–060 · `python-colecoes`
- [x] Python 061–090 · `python-controlo`
- [x] Python 091–115 · `python-strings`
- [x] Python 116–135 · `python-compreensoes`
- [x] Python 136–150 · `python-funcoes`
- [x] Python 151–165 · `python-ficheiros`
- [x] Python 166–178 · `python-excecoes`
- [x] Python 179–192 · `python-classes`
- [x] Python 193–200 · `python-modulos`, `python-concorrencia`
- [x] **Python completo: 200 exercícios, 471 casos, 12 conceitos, 36 páginas**
- [x] Shell 051–080 · `shell-filtros`
- [x] Shell 081–110 · `shell-sed-awk`
- [x] Shell 111–140 · `shell-ficheiros`
- [x] Shell 141–175 · `shell-guiao`
- [x] Shell 176–200 · `shell-robusto`
- [x] **Shell completo: 200 exercícios, 5 conceitos novos, 15 páginas**
- [x] Makefile 051–090 · `make-funcoes`
- [x] Makefile 091–120 · `make-condicionais`
- [x] Makefile 121–150 · `make-avancado`
- [x] Makefile 151–200 · `make-projeto`
- [x] **Makefile completo: 200 exercícios, 4 conceitos novos, 12 páginas**
- [ ] C 100–299
- [ ] Retrofit do formato de man às 138 páginas antigas
