# Contribuir para o ft42

Obrigado pelo interesse. O ft42 é uma ferramenta para quem faz o percurso da
42, e cresce com quem o usa. Esta página diz como pôr o projeto a correr, como
testá-lo e o que se espera de um pull request.

## Pôr a correr

Só precisas da biblioteca padrão do **Python 3.11+**. Não há dependências de
execução.

```bash
git clone https://github.com/cabral-bento/ft42.git
cd ft42
./instalar.sh        # cria um alias `ft42`; não copia nada
ft42 doctor          # diz o que tens e o que falta (bwrap, cc, make, ...)
```

Em alternativa, para desenvolvimento, uma instalação editável com `pip`:

```bash
pip install -e .     # instala o comando `ft42` a apontar para esta pasta
```

> Nota: usa a instalação **editável** (`-e`). Os packs de conteúdo vivem em
> `packs/`, ao lado do código, e são encontrados a partir da pasta do
> repositório — um `pip install .` normal (não editável) ainda não os leva
> consigo. Ver a issue aberta sobre empacotamento.

## Correr os testes

A suíte usa só o `pytest`:

```bash
python3 -m pytest                 # tudo
python3 -m pytest tests/test_jail.py -q    # um ficheiro
```

Muitos testes adaptam-se à máquina e **saltam-se** sozinhos quando falta uma
ferramenta (`bwrap`, `valgrind`, `norminette`) ou um projeto real local — isso
é esperado e não é uma falha. Para o máximo de cobertura, tem instalados:

- `gcc`/`g++`, `make`, `git` — compilar e avaliar;
- `bubblewrap` — isolamento a sério (sem ele, os testes da jaula saltam);
- `valgrind` — fase de memória do codexion;
- `norminette` (`pip install norminette`) — testes da norma.

Antes de um PR, valida também os packs de conteúdo:

```bash
ft42 --ci doctor
```

## O que se espera de um pull request

- **Testes.** Código novo traz testes. Uma correção traz o teste que falhava
  antes e passa depois.
- **Sem falsos positivos.** A regra de ouro de um corretor: acusar código
  correto é o pior defeito que pode ter. Se um teste ou verificação pode
  recusar uma resposta válida, não entra.
- **Só biblioteca padrão.** Nada de dependências de execução novas.
- **Conteúdo próprio.** Exercícios e páginas escritos de raiz. **Nunca** texto
  de enunciados oficiais da 42 nem PDFs de subjects no repositório — só factos.
- **Três línguas.** A interface e a biblioteca existem em pt/en/fr; uma página
  ou exercício novo deve trazer as três (ou abrir a porta a quem as acrescente).
- **Mensagens de commit** que expliquem o *porquê*, não só o *o quê*.

## Segurança

Encontraste uma forma de fugir ao isolamento? Lê [`SECURITY.md`](SECURITY.md) —
reporta em privado, não numa issue pública.

## Licença

Ao contribuir, aceitas que a tua contribuição fique sob a
[Apache License 2.0](LICENSE), como o resto do projeto.
