# Caracteres e a tabela ASCII

## o que é

Em C, um caractere **é** um número. `'A'` vale 65, `'0'` vale 48, e a tabela
ASCII é o mapa entre os dois. Perceber isso resolve metade dos exercícios de
exame do rank 02.

## como se escreve

    char    c = 'A';          65
    int     n = c + 1;        66, que é 'B'
    write(1, &c, 1);          escreve um caractere

    '0'  48      '9'  57      os dígitos, seguidos
    'A'  65      'Z'  90      as maiúsculas, seguidas
    'a'  97      'z'  122     as minúsculas, seguidas
    ' '  32      '\t' 9       '\n' 10      o espaço e os brancos

    c - '0'                   de caractere para dígito: '7' -> 7
    n + '0'                   de dígito para caractere: 7 -> '7'
    c - 'a' + 'A'             de minúscula para maiúscula
    c + 32                    o mesmo, pela distância fixa

## como funciona

**As três faixas são contíguas.** `'0'` a `'9'`, `'A'` a `'Z'` e `'a'` a `'z'`
são blocos de códigos consecutivos. É isso que faz `c >= '0' && c <= '9'`
funcionar como teste de dígito, e `c - '0'` dar o valor.

**A distância entre maiúscula e minúscula é 32 — uma potência de dois.** `'a'`
é `'A'` com o bit 5 ligado, o que explica porque é que `c | 32` passa a
minúscula e `c & ~32` passa a maiúscula. É um truque com história e hoje
escreve-se `c + 32`, que se lê.

**O `char` tem sinal (na maior parte dos sistemas).** `char` com valores acima
de 127 é negativo, e é por isso que as funções da libc recebem `int` e não
`char`: `isdigit(c)` com um `char` negativo é comportamento **indefinido**.

**O `'\0'` é o número 0 e é o fim de uma string.** `'0'` (48) e `'\0'` (0) são
coisas diferentes, e confundi-los é o erro mais clássico do C.

**Um caractere entre aspas simples é um `int` em C.** `sizeof('A')` é 4, não 1 —
ao contrário de C++, onde é 1. Nunca importa na prática, e explica avisos
estranhos.

**Os 32 primeiros códigos não se vêem.** São controlo: `\0`, `\t` (9),
`\n` (10), `\r` (13), e o `ESC` (27) que começa as sequências de cor do
terminal. O 127 é o `DEL`.

## exemplos

Testar um dígito e converter, sem nenhuma função da libc:

    int	e_digito(char c)
    {
    	return (c >= '0' && c <= '9');
    }

    int	valor(char c)
    {
    	return (c - '0');
    }

Converter uma string em número — o `atoi` à mão:

    int	ft_atoi(char *s)
    {
    	int	n;

    	n = 0;
    	while (*s >= '0' && *s <= '9')
    	{
    		n = n * 10 + (*s - '0');
    		s++;
    	}
    	return (n);
    }

Imprimir um número sem o `printf`, que é o exercício de exame mais comum:

    void	ft_putnbr(int n)
    {
    	char	c;

    	if (n >= 10)
    		ft_putnbr(n / 10);
    	c = n % 10 + '0';
    	write(1, &c, 1);
    }

Maiúsculas e minúsculas, das duas formas:

    if (c >= 'a' && c <= 'z')
    	c = c - 'a' + 'A';       /* ou c - 32 */

Contar letras, dígitos e o resto:

    while (*s)
    {
    	if ((*s >= 'a' && *s <= 'z') || (*s >= 'A' && *s <= 'Z'))
    		letras++;
    	else if (*s >= '0' && *s <= '9')
    		digitos++;
    	else
    		outros++;
    	s++;
    }

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| `if (c == 0)` para um dígito zero | compara com `'\0'` | `if (c == '0')` |
| `n = c` para o valor de um dígito | fica com 55 em vez de 7 | `n = c - '0'` |
| `write(1, c, 1)` | passa o valor como endereço: crash | `write(1, &c, 1)` |
| `isdigit(c)` com `char` negativo | comportamento indefinido | converter para `unsigned char` |
| `c + 32` sem testar se é letra | estraga dígitos e pontuação | testar a faixa primeiro |
| `'0' + 10` esperando `'10'` | dá o caractere `:` | imprimir dígito a dígito |
| `char` para guardar o retorno de `read` | não distingue `0` de erro | `int` |

## ver também

- **strings em C e o terminador nulo** — o `'\0'` e o que ele significa
- **escrever no ecrã com write** — a única saída permitida nos exames
- **tipos e variáveis em C** — porque é que o `char` tem sinal
- **bases numéricas e conversão** — o mesmo problema, noutras bases
- **ciclos (while, for)** — o que percorre a string
