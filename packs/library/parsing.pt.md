# Análise sintática de texto

## o que é

Transformar texto em algo com que o programa possa trabalhar: números,
palavras, comandos, uma árvore. Começa no `atoi` que sabe falhar e acaba no
minishell.

## como se escreve

    /* 1. medir, 2. validar, 3. converter — por esta ordem */

    int	le_numero(const char *s, int *fora)
    {
    	long	valor;
    	int		digitos;

    	valor = 0;
    	digitos = 0;
    	while (*s >= '0' && *s <= '9')
    	{
    		valor = valor * 10 + (*s - '0');
    		s++;
    		digitos++;
    	}
    	if (!digitos || *s)        /* nada, ou lixo depois */
    		return (0);
    	*fora = (int)valor;
    	return (1);
    }

    /* o ciclo de qualquer parser: salta separadores, lê um campo, repete */
    while (*s)
    {
    	while (*s && separador(*s))
    		s++;
    	inicio = s;
    	while (*s && !separador(*s))
    		s++;
    	trata(inicio, s - inicio);
    }

## como funciona

**Validar não é opcional, é a função.** Um parser que aceita tudo não é um
parser, é uma conversão optimista. A diferença entre `atoi` e um parser é que o
segundo sabe dizer «isto não é um número».

**Diz **o quê** e **onde**.** O retorno certo de um parser raramente é só o
valor: é o valor e se funcionou, ou o valor e onde parou. É por isso que
`strtol` recebe um `char **endptr` — para quem chama saber até onde foi lido.

**Separa medir de construir.** Contar as palavras numa primeira passagem e
alocar de uma vez é mais simples e mais seguro do que crescer à medida. É o que
faz o `ft_split` caber na cabeça.

**O estado é inevitável a partir de certo ponto.** «Estou dentro de uma
palavra», «estou dentro de quotes», «o anterior era uma barra». Quando as
bandeiras passam de três, o que se tem é uma **máquina de estados** — e
escrevê-la como tal é mais curto do que a cadeia de `if`.

**As quotes mudam tudo.** `echo "a b"` tem dois argumentos para um parser
ingénuo e um para o correcto. Partir por espaços só funciona até alguém poder
escrever um espaço dentro de um campo — e é aí que o minishell começa a ser
difícil.

**Erro cedo é melhor que erro tarde.** Um parser que valida tudo antes de agir
pode recusar sem desfazer nada. Um que converte à medida tem de limpar o que já
fez — e é aí que nascem as fugas.

## exemplos

O `push_swap`: validar **todos** os argumentos antes de empurrar nenhum.

    int	i;
    int	valor;

    i = 1;
    while (i < ac)
    {
    	if (!le_numero(av[i], &valor))
    		return (erro());       /* nada foi construído ainda */
    	i++;
    }
    /* só agora se constrói a pilha */

Partir uma linha em campos, sem alocar:

    const char	*inicio;

    while (*s)
    {
    	while (*s == ',')
    		s++;
    	inicio = s;
    	while (*s && *s != ',')
    		s++;
    	usa(inicio, (size_t)(s - inicio));
    }

Uma máquina de estados minúscula, que é o que as quotes exigem:

    int		dentro;    /* 0 fora, 1 em ', 2 em " */
    char	c;

    dentro = 0;
    while (*s)
    {
    	c = *s;
    	if (!dentro && (c == '\'' || c == '"'))
    		dentro = 1 + (c == '"');
    	else if ((dentro == 1 && c == '\'') || (dentro == 2 && c == '"'))
    		dentro = 0;
    	else
    		acumula(c);
    	s++;
    }

E a pergunta que decide o desenho: quem é o dono do resultado?

    char	**ft_split(const char *s, char c);   /* devolve memória nova */
    void	percorre(const char *s, void (*f)(const char *, size_t));
    /* a segunda não aloca nada — e por isso não pode falhar */

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `atoi` para validar | `atoi("abc")` dá 0, como `atoi("0")` | um parser que devolve sucesso |
| aceitar `"12abc"` como 12 | o ciclo acaba e ninguém verifica | exigir `'\0'` no fim |
| não exigir um dígito | `"-"` e `""` passam | contar os dígitos |
| construir e validar ao mesmo tempo | tem de limpar no erro | validar tudo primeiro |
| partir por espaços com quotes | `"a b"` vira dois campos | máquina de estados |
| não tratar transbordo | `"99999999999"` dá lixo | acumular em `long` e comparar |
| cada campo numa alocação nova sem plano | fuga no caminho de erro | medir, alocar, encher |

## ver também

- **strings em C e o terminador nulo** — a matéria-prima
- **caracteres e a tabela ASCII** — de `'7'` para 7
- **argc e argv** — a entrada mais comum de um parser
- **árvores sintáticas** — onde isto chega, no minishell
- **memória dinâmica (malloc, free)** — quem fica com o resultado
