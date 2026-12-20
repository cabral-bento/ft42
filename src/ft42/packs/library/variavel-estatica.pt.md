# Variáveis estáticas e estado entre chamadas

## o que é

Uma variável declarada `static` dentro de uma função: existe uma vez, dura o
programa todo, e só aquela função a vê. É o único mecanismo em C para uma
função se lembrar de algo sem receber nem usar uma global.

## como se escreve

    int	contador(void)
    {
    	static int	vezes;      /* criada uma vez, começa a ZERO */

    	vezes++;
    	return (vezes);
    }

    static int	escondida = 42;   /* fora de função: só este ficheiro a vê */

    static void	ajuda(void)       /* função que não sai do ficheiro */
    {
    }

    char	*get_next_line(int fd)
    {
    	static char	*resto;       /* o que sobrou da chamada anterior */

    	/* ... */
    }

## como funciona

**Dura o programa todo, mas só se vê ali.** O tempo de vida é global, a
visibilidade é local. É essa combinação que a torna útil: ninguém de fora lhe
mexe, e ela não desaparece quando a função acaba.

**Começa a zeros, garantido.** Uma local começa com o que estava na stack; uma
`static` sem inicializador começa a zero (ou a `NULL`, para ponteiros). Está na
norma, e é por isso que `static int n;` sem `= 0` está correcto.

**O inicializador tem de ser constante.** `static int n = 5;` compila;
`static int n = f();` não. É inicializada antes de o programa arrancar, quando
ainda não há quem chame nada.

**A palavra `static` tem dois significados.** Dentro de uma função, fala do
tempo de vida. Fora dela — antes de uma variável global ou de uma função —
fala da visibilidade: só este ficheiro. A mesma palavra, duas coisas
diferentes.

**Não é uma global disfarçada, para a Norma.** A Norma da 42 proíbe variáveis
globais e permite `static`. A diferença que ela protege é real: uma global pode
ser alterada por qualquer ficheiro do projeto; uma `static` só pela função que a
declara.

**Mata a reentrância.** Uma função com estado não pode ser chamada por duas
threads ao mesmo tempo, nem reiniciada, nem usada em dois sítios
independentes. O `get_next_line` com um `static` não consegue ler dois
ficheiros em paralelo — e é por isso que o bónus do projeto pede uma versão com
um descritor por estado.

## exemplos

Lembrar-se entre chamadas, que é o coração do `get_next_line`:

    char	*proxima_linha(int fd)
    {
    	static char	*resto;
    	char		*linha;

    	resto = enche_ate_newline(fd, resto);
    	linha = corta_ate_newline(resto);
    	resto = avanca(resto);
    	return (linha);
    }

Inicializar uma vez, custe o que custar:

    int	tabela(int i)
    {
    	static int	valores[256];
    	static int	pronta;

    	if (!pronta)
    	{
    		enche(valores);
    		pronta = 1;
    	}
    	return (valores[i]);
    }

Um ficheiro inteiro escondido, que é o uso mais comum em 42:

    static int	e_branco(char c)      /* não aparece nos símbolos do .o */
    {
    	return (c == ' ' || c == '\t');
    }

E o que a `static` **não** resolve: duas chamadas independentes.

    /* isto lê dois ficheiros e mistura-os, porque o `resto` é um só */
    linha_a = proxima_linha(fd_a);
    linha_b = proxima_linha(fd_b);

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `static char *resto;` e nunca libertar | fuga no fim do programa | libertar quando a leitura acaba |
| contar com uma local para lembrar | perde-se a cada chamada | `static` |
| `static int n = calcula();` | não compila | inicializar na primeira chamada |
| uma `static` partilhada por dois fds | mistura os dois ficheiros | estado por descritor |
| global sem `static` num projeto da 42 | reprova na Norma | `static` |
| esperar que a `static` reinicie | dura o programa todo | função que a reponha |
| `static` numa função recursiva | é **uma** para todas as chamadas | parâmetro, se é por chamada |

## ver também

- **ler de um ficheiro (open, read, close)** — onde a `static` ganha sentido
- **escopo e tempo de vida das variáveis** — as outras durações
- **stack e heap** — onde uma `static` **não** mora
- **a Norma da 42** — porque é que `static` passa e global não
- **threads** — porque é que estado escondido se torna um problema
