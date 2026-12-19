# ft42

[![testes](https://github.com/cabral-bento/ft42/actions/workflows/ci.yml/badge.svg)](https://github.com/cabral-bento/ft42/actions/workflows/ci.yml)
[![licença: Apache-2.0](https://img.shields.io/badge/licen%C3%A7a-Apache--2.0-blue.svg)](LICENSE)
[![python: 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)

> Uma ferramenta de terminal para o percurso da [42](https://42.fr): testar
> projetos, praticar exames e treinar shell, Makefile e Python — da Piscine ao
> fim do Common Core.

O ft42 corre num só comando, sem dependências além da biblioteca padrão do
Python, e com uma ideia no centro: **nunca acusar código correto**. Cada
veredito diz de quem é a culpa — do teu código, do teste, do enunciado ou do
ambiente — e nunca a atribui a ti quando o problema não é teu.

**838 exercícios · 228 páginas de biblioteca em 3 línguas · 24 contratos de projeto · 746 testes**

## Destaques

- **Quatro trilhos de prática** — shell, Makefile, exames de C e Python —, cada
  um corrigido por um oráculo e com dica, solução e explicação.
- **Testers de 24 projetos** do Common Core, da libft ao Inception, sobre uma
  cópia isolada do teu trabalho.
- **Verificação de memória** com AddressSanitizer e valgrind, com a culpa
  atribuída à stack trace certa.
- **Biblioteca** de 228 páginas (uma por conceito) em português, inglês e
  francês.
- **Isolamento por `bubblewrap`**: o que corre não escreve fora da pasta de
  trabalho, não vê a tua `HOME` e não tem rede.
- **Aplicação de terminal** completa: menu, navegação por teclas e setas,
  progresso guardado, três línguas na interface.

## Instalação

Precisas de **Python 3.11+** e, para o isolamento a sério, do `bubblewrap`.

```bash
git clone https://github.com/cabral-bento/ft42.git
cd ft42
./instalar.sh     # cria um alias `ft42`; não copia nada
ft42 doctor       # mostra o que tens e o que falta
```

Para desenvolvimento, uma instalação editável com `pip`:

```bash
pip install -e .
```

## Começar

```bash
ft42                  # o menu: escolhe o que fazer; enter continua onde ficaste
ft42 shell 22         # abre o exercício 22 de shell
ft42 rendu --exam     # simulador de exame, como o real
ft42 project          # avalia o projeto da pasta atual
ft42 list             # todos os exercícios, com ✔ feitos
```

Em qualquer ecrã: `enter` segue, `v` volta, `/` procura, `?` ajuda, `q` sai,
setas e números navegam.

## Comandos

| Comando | O que faz |
|---|---|
| `ft42` | o menu principal |
| `ft42 shell 22` · `ft42 shell make/030` | abre um exercício de um trilho |
| `ft42 list` | todos os exercícios, com ✔ feitos e ↑ acima do teu nível |
| `ft42 rendu` | pratica exames numa pasta (enunciado + resposta no teu editor) |
| `ft42 rendu --exam` · `--watch` · `--review` · `--weak` | simulador · corrigir ao gravar · rever · treinar fraquezas |
| `ft42 exame --minutos 180` | sessão de exame cronometrada |
| `ft42 project [-v] [--json]` | avalia um projeto (verboso · relatório JSON) |
| `ft42 project --audit` | gera o script de auditoria (Born2beroot) |
| `ft42 ler ponteiros` | abre uma página da biblioteca |
| `ft42 next` · `ft42 progress` | o que fazer a seguir · a tua escada de conceitos |
| `ft42 declarar makefile` · `--nivel 2` | declara o que já sabes |
| `ft42 progress --export p.json` | leva o progresso para outra máquina |
| `ft42 lingua pt` · `ft42 doctor` · `ft42 --versao` | língua · diagnóstico · versão |

Os comandos têm nome em português e inglês (`read`/`ler`, `exam`/`exame`,
`--level`/`--nivel`): os dois funcionam.

## Conteúdo

| Trilho | Exercícios | Nível | Como é avaliado |
|---|---|---|---|
| **shell** | 213 | 0–4 | oráculo: resposta e referência na mesma pasta; comparam-se stdout, stderr, status e a árvore de ficheiros |
| **Makefile** | 212 | 1–4 | transcrito: que ficheiros nasceram, mudaram ou desapareceram em cada passo (relink, `clean`/`fclean`/`re`) |
| **exames** | 201 | 2–5 | oráculo de C: o teu `.c` com o `main` da referência, funções proibidas por `nm`, e uma passagem com **sanitizer** |
| **Python** | 212 | 4–5 | oráculo em processos separados; sintaxe por `ast.parse`, `import` proibidos pela estrutura |

Cada exercício traz enunciado, solução de referência, pistas que ficam mais
concretas a cada falha, e uma explicação. A solução aparece depois de três
tentativas falhadas.

Os **24 contratos de projeto** cobrem as cinco formas dos projetos de C (libft,
ft_printf, push_swap, get_next_line, Born2beroot), o Codexion (threads, com o
log como oráculo), o Inception (lido sem Docker) e 17 projetos de Python. O
detalhe de cada um está em [docs/COMO-FUNCIONA.md](docs/COMO-FUNCIONA.md).

## Como funciona

- **Atribuição.** `core/attribution.py` lê a stack trace do ASan ou do valgrind
  e encontra o primeiro frame atribuível. Se só há frames do teste, não conta
  contra ti. Uma fuga segue a *posse*, não o acesso.
- **O subject como dados.** Cada projeto declara num `subject.toml` os ficheiros,
  as funções permitidas e os protótipos; o relatório é o diff entre o contrato e
  a realidade.
- **A escada.** 87 conceitos em seis níveis respondem a «o que faço agora?» —
  mas nada está trancado: qualquer exercício abre a qualquer momento.
- **Regras nascidas de bugs medidos** — o binário é apagado antes de compilar, a
  comparação é em processos separados, nunca se compara com comportamento
  indefinido.

As decisões por trás de tudo isto, e os falsos PASS/FAIL que motivaram o
projeto, estão em **[docs/COMO-FUNCIONA.md](docs/COMO-FUNCIONA.md)**.

## Segurança

As respostas e os projetos correm isolados por `bubblewrap`: sistema só de
leitura, só a pasta de trabalho escrevível, sem rede. Sem `bwrap`, há um modo
degradado que recusa padrões destrutivos — e que **diz que não é uma fronteira
de segurança**.

Reporta uma falha de isolamento em privado — ver [SECURITY.md](SECURITY.md). O
registo dos ataques feitos ao próprio ft42 está em
[docs/ACHADOS-SEGURANCA.md](docs/ACHADOS-SEGURANCA.md).

## Documentação

- [docs/COMO-FUNCIONA.md](docs/COMO-FUNCIONA.md) — design, atribuição e os
  testers por dentro.
- [docs/CONTEUDO.md](docs/CONTEUDO.md) — o plano de conteúdo por lotes.
- [docs/PLANO.md](docs/PLANO.md) — plano geral e registo de riscos.
- [docs/ACHADOS-SEGURANCA.md](docs/ACHADOS-SEGURANCA.md) — ataques e correções.

## Desenvolvimento

```bash
python3 -m pytest        # a suíte inteira (leva alguns minutos)
python3 -m pytest tests/test_jail.py -q
```

São 746 testes; metade compila e corre código a sério. Os que precisam de uma
ferramenta ausente (`bwrap`, `valgrind`, `norminette`) ou de projetos locais
saltam-se sozinhos. Ver [CONTRIBUTING.md](CONTRIBUTING.md).

## Contribuir

Ideias, exercícios e correções são bem-vindos. O
[CONTRIBUTING.md](CONTRIBUTING.md) diz como pôr a correr, testar e abrir um PR.

## Licença

[Apache License 2.0](LICENSE). O conteúdo de teste — exercícios, casos e páginas
— é próprio, escrito de raiz; o ft42 inspirou-se na francinette e no
42_examshell sem copiar o seu código (ver o [NOTICE](NOTICE)).
