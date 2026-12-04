# Ler de um ficheiro (open, read, close)

## o que é

A sequência que qualquer programa faz para ler do disco: pedir ao kernel um
descritor, ler em pedaços até ao fim, e devolvê-lo. São três chamadas ao
sistema, e nenhuma delas te dá a linha feita.

## como se escreve

    #include <fcntl.h>     /* open  */
    #include <unistd.h>    /* read, close */

    int		fd;
    char	buf[BUFFER_SIZE];
    ssize_t	lidos;

    fd = open("dados.txt", O_RDONLY);
    if (fd < 0)
    	return (1);
    lidos = read(fd, buf, BUFFER_SIZE);
    while (lidos > 0)
    {
    	trata(buf, (size_t)lidos);
    	lidos = read(fd, buf, BUFFER_SIZE);
    }
    close(fd);
    if (lidos < 0)
    	return (1);           /* erro a meio: não se finge que acabou */

## como funciona

**O `open` devolve -1 em erro, e o `errno` diz qual.** Ficheiro inexistente,
sem permissão, é uma pasta: são todos -1, e a diferença está no `errno`. Nos
projetos da 42 basta tratar o -1.

**O `read` avança um cursor.** Cada leitura continua onde a anterior parou. Não
há «ler a linha 5»: há ler bytes, por ordem, e contar.

**O tamanho do pedaço é uma escolha, não um limite.** Ler 1 byte de cada vez
funciona e faz uma chamada ao sistema por byte — milhares de vezes mais lento.
Ler 4096 é o habitual, porque é o tamanho de uma página de memória e o que o
disco entrega de uma vez.

**O ficheiro não tem linhas.** Tem bytes, alguns dos quais são `'\n'`. Dar uma
linha a quem pede é trabalho teu: acumular o que leste, procurar o `'\n'`,
devolver até lá, e **guardar o resto** para a próxima chamada.

**O que sobra entre chamadas tem de viver em algum lado.** Numa variável
`static`, numa struct que o chamador passa, ou num buffer global. É a decisão de
desenho do `get_next_line`, e é por isso que o projeto existe.

**Ler uma pasta não dá erro no `open`.** Dá no `read`: `open` de uma pasta com
`O_RDONLY` funciona em Linux, e o `read` devolve -1 com `EISDIR`. É um dos casos
que a moulinette testa.

**O fim e o erro não são a mesma coisa.** `0` é «acabou»; `-1` é «não consegui».
Um `while (read(...) > 0)` trata-os igual, e um programa que devolve «li o
ficheiro todo» quando o disco falhou está a mentir.

## exemplos

Contar as linhas de um ficheiro, que é o `wc -l` à mão:

    int		fd;
    char	buf[4096];
    ssize_t	lidos;
    int		linhas;
    ssize_t	i;

    fd = open(caminho, O_RDONLY);
    if (fd < 0)
    	return (-1);
    linhas = 0;
    lidos = read(fd, buf, 4096);
    while (lidos > 0)
    {
    	i = 0;
    	while (i < lidos)
    	{
    		if (buf[i] == '\n')
    			linhas++;
    		i++;
    	}
    	lidos = read(fd, buf, 4096);
    }
    close(fd);
    if (lidos < 0)
    	return (-1);
    return (linhas);

O coração do `get_next_line`: acumular até haver um `'\n'`:

    static char	*resto;            /* o que sobrou da chamada anterior */

    while (!tem_newline(resto))
    {
    	lidos = read(fd, buf, BUFFER_SIZE);
    	if (lidos <= 0)
    		break ;
    	buf[lidos] = '\0';
    	resto = junta_e_liberta(resto, buf);
    }

Abrir para escrever, que são outras flags:

    fd = open("saida.txt", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    /* O_APPEND em vez de O_TRUNC acrescenta ao fim */

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `if (fd)` | 0 é um descritor válido | `if (fd < 0)` |
| `while (read(fd, buf, n))` | o -1 parece dados | `while (lidos > 0)` |
| usar `buf` como string | o `read` não termina | `buf[lidos] = '\0'` |
| `char lidos` | -1 vira 255 | `ssize_t lidos` |
| esquecer o `close` | esgota os descritores | fechar sempre, mesmo no erro |
| `open` com `O_CREAT` sem modo | permissões ao calhas | `open(..., O_CREAT, 0644)` |
| guardar o resto numa local | perde-se entre chamadas | `static` ou passado por quem chama |

## ver também

- **descritores de ficheiro** — o que é o número que o `open` devolve
- **variáveis estáticas e estado entre chamadas** — onde vive o que sobra
- **memória dinâmica (malloc, free)** — a linha que se devolve é alocada
- **fugas de memória e como as encontrar** — o `get_next_line` é onde elas moram
- **escrever no ecrã com write** — a mesma ideia, ao contrário
