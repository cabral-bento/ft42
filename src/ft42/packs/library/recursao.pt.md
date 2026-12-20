# Recursão

## o que é

Uma função que se chama a si própria. Serve para problemas que contêm uma
versão menor de si mesmos: percorrer uma lista, descer uma árvore, imprimir um
número dígito a dígito.

## como se escreve

    int	factorial(int n)
    {
    	if (n <= 1)
    		return (1);              /* o caso base: para aqui */
    	return (n * factorial(n - 1));   /* o caso recursivo */
    }

    void	ft_putnbr(int n)
    {
    	if (n >= 10)
    		ft_putnbr(n / 10);       /* primeiro os dígitos de cima */
    	ft_putchar(n % 10 + '0');    /* depois este */
    }

    int	tamanho(t_list *lst)
    {
    	if (!lst)
    		return (0);
    	return (1 + tamanho(lst->next));
    }

## como funciona

**Toda a recursão precisa de um caso base.** É a condição que não se chama a si
própria. Sem ele, a função desce para sempre — até a stack acabar.

**Cada chamada tem as suas variáveis.** Um `int i` numa função recursiva existe
uma vez por chamada, numa moldura própria na stack. É isso que torna a recursão
possível, e é isso que a torna caixa.

**O limite é a stack, não a paciência.** A stack de um processo tem alguns
megabytes (8 MB é o normal no Linux). Cada chamada ocupa algumas dezenas de
bytes, por isso a profundidade máxima é na ordem das centenas de milhares. Ao
passar disso, o programa morre com `SIGSEGV` — um *stack overflow*.

**O trabalho antes ou depois da chamada muda a ordem.** No `ft_putnbr`, a
chamada vem antes do `ft_putchar`, e é isso que faz os dígitos sairem pela ordem
certa. Trocar as duas linhas imprime o número ao contrário.

**Recursão de cauda não é optimizada em C — não com garantias.** Em linguagens
funcionais, uma chamada que é a última coisa que a função faz é transformada
num ciclo. O GCC fá-lo com `-O2`, às vezes. Não se pode contar com isso.

**Qualquer recursão se pode escrever como ciclo.** Com uma pilha explícita,
sempre. A recursão não é mais poderosa — é mais curta quando o problema tem a
forma certa, e mais confusa quando não tem.

## exemplos

A soma de uma lista ligada, que é recursão natural:

    int	soma(t_list *lst)
    {
    	if (!lst)
    		return (0);
    	return (*(int *)lst->content + soma(lst->next));
    }

Procurar numa árvore binária — o caso onde a recursão é claramente melhor:

    t_no	*procura(t_no *raiz, int valor)
    {
    	if (!raiz || raiz->valor == valor)
    		return (raiz);
    	if (valor < raiz->valor)
    		return (procura(raiz->esquerda, valor));
    	return (procura(raiz->direita, valor));
    }

Fibonacci recursivo — o exemplo que mostra o perigo:

    int	fib(int n)
    {
    	if (n < 2)
    		return (n);
    	return (fib(n - 1) + fib(n - 2));
    }
    /* fib(40) faz mais de 300 milhões de chamadas */

O mesmo, iterativo, em `n` passos:

    int	fib(int n)
    {
    	int	a = 0;
    	int	b = 1;
    	int	t;

    	while (n-- > 0)
    	{
    		t = a + b;
    		a = b;
    		b = t;
    	}
    	return (a);
    }

## erros comuns

| o que se escreve | o que acontece | o que se queria |
|---|---|---|
| recursão sem caso base | *stack overflow* e `SIGSEGV` | um `if` que devolve sem se chamar |
| o caso base depois da chamada | nunca é alcançado | testar **antes** de descer |
| `f(n)` em vez de `f(n - 1)` | chamada infinita com o mesmo valor | aproximar-se do caso base |
| `fib` recursivo para `n` grande | minutos ou horas | versão iterativa, ou memorização |
| recursão sobre um array grande | stack esgotada | ciclo |
| esquecer o `return` antes da chamada | devolve lixo | `return (f(...));` |
| alocar antes do caso de erro recursivo | fuga em cada nível | libertar ao subir |

## ver também

- **listas ligadas** — a estrutura onde a recursão se lê melhor
- **stack e heap** — onde ficam as molduras das chamadas
- **árvores sintáticas** — recursão a sério, no minishell
- **ciclos (while, for)** — a alternativa, sempre possível
- **declarar e chamar funções** — o que acontece numa chamada
