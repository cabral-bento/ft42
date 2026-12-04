# Descritores de ficheiro

## o que é

Um número inteiro que o kernel te dá para te referires a algo que se lê ou
escreve: um ficheiro, o terminal, um pipe, uma ligação de rede. Em Unix é tudo
a mesma coisa, e é por isso que o `write` serve para o ecrã e para um ficheiro.

## como se escreve

    0    STDIN_FILENO    a entrada  — o que te escrevem
    1    STDOUT_FILENO   a saída    — o resultado
    2    STDERR_FILENO   os erros   — as mensagens

    int	fd = open("dados.txt", O_RDONLY);
    if (fd < 0)
    	return (1);                  /* -1 é o único sinal de erro */

    char	buf[64];
    ssize_t	lidos = read(fd, buf, 64);   /* 0 = fim, -1 = erro */

    write(2, "erro\n", 5);               /* para o stderr */
    close(fd);

## como funciona

**É um índice, não um ponteiro.** O kernel guarda uma tabela por processo; o
número é a posição nela. É por isso que um `fd` de um processo não significa
nada noutro, e é por isso que ele atravessa um `fork` (a tabela é copiada).

**Os três primeiros vêm abertos.** Qualquer programa começa com 0, 1 e 2
prontos. Um `open` novo recebe o **menor número livre** — depois de fechar o 3,
o próximo `open` dá 3 outra vez. É isso que faz os truques de redirecção
funcionarem.

**O `read` devolve três coisas diferentes.** Um número positivo (quantos bytes
leu, **podendo ser menos** do que pediste), `0` (fim do ficheiro) ou `-1`
(erro). Tratar os três é o que distingue código que funciona de código que
funciona no teu ficheiro de teste.

**Uma leitura parcial não é um erro.** De um ficheiro, o `read` costuma dar o
que pediste; de um pipe, de um terminal ou de uma socket, dá o que havia. Quem
assume que `read(fd, buf, 100)` devolve 100 escreveu um bug que aparece em
produção.

**Não há buffer.** `read` e `write` são chamadas ao sistema: cada uma é uma
viagem ao kernel. O `printf` da libc junta tudo num buffer e escreve de uma vez
— é por isso que misturar `printf` e `write(1, ...)` sai desordenado.

**Fechar devolve o número.** Um processo tem um limite (tipicamente 1024 ou
mais); esquecer o `close` num ciclo esgota-o e o `open` passa a devolver -1.

**O terminador não existe.** O `read` não põe `'\0'` no fim: escreve os bytes
que leu, e nada mais. Usar o buffer como string sem o terminar lê o que estava
na memória depois.

## exemplos

Ler um ficheiro inteiro, tratando os três retornos:

    int		fd;
    char	buf[1024];
    ssize_t	lidos;

    fd = open("dados.txt", O_RDONLY);
    if (fd < 0)
    	return (1);
    lidos = read(fd, buf, 1023);
    while (lidos > 0)
    {
    	buf[lidos] = '\0';          /* o read não termina nada */
    	write(1, buf, (size_t)lidos);
    	lidos = read(fd, buf, 1023);
    }
    close(fd);
    if (lidos < 0)
    	return (1);

Escrever para o stderr, que é o que uma mensagem de erro merece:

    write(2, "push_swap: Error\n", 17);

Ler do stdin, que é só o descritor 0:

    lidos = read(0, buf, 64);

O que o `get_next_line` tem de aguentar, e porque:

    /* BUFFER_SIZE = 1       → uma chamada por byte            */
    /* BUFFER_SIZE = 42      → o caso normal                   */
    /* BUFFER_SIZE = 9999999 → o ficheiro inteiro numa chamada */
    /* fd inválido           → read devolve -1, e não se mente */

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `if (fd)` para testar o `open` | 0 é um fd válido | `if (fd < 0)` |
| `if (read(...))` só | confunde erro com fim | distinguir `0` de `-1` |
| assumir que leu tudo | falha em pipes e sockets | ciclo até `0` |
| usar o buffer como string | lê memória a seguir | `buf[lidos] = '\0'` |
| `char lidos = read(...)` | -1 e 255 confundem-se | `ssize_t` |
| esquecer o `close` num ciclo | esgota os descritores | fechar sempre |
| misturar `printf` e `write` | sai desordenado | um dos dois |

## ver também

- **ler de um ficheiro (open, read, close)** — a sequência completa
- **escrever no ecrã com write** — o outro lado
- **variáveis estáticas e estado entre chamadas** — como o get_next_line se lembra
- **pipes ao nível do sistema** — descritores que ligam processos
- **processos e fork** — o que acontece à tabela de descritores
