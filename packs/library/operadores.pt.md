# Operadores aritméticos e lógicos

## Aritméticos

| operador | faz |
|---|---|
| `+` `-` `*` | somar, subtrair, multiplicar |
| `/` | dividir |
| `%` | resto da divisão |

## A divisão de inteiros corta

    7 / 2       dá 3, não 3.5

Com dois inteiros, a divisão é inteira e a parte decimal é **descartada**, não
arredondada.

Para obter decimais, pelo menos um lado tem de ser `double`:

    7 / 2.0         3.5
    (double)7 / 2   3.5

Isto é causa frequente de resultados errados em médias e percentagens.

## O resto é mais útil do que parece

    n % 2 == 0      n é par
    n % 10          o último dígito de n
    n / 10          n sem o último dígito

As duas últimas linhas são o motor de qualquer função que imprima um número
dígito a dígito — o `ft_putnbr`, o `ft_itoa`, o `%d` do `ft_printf`.

**Com negativos, o sinal do resto segue o dividendo:** `-7 % 2` dá `-1`. É por
isso que estas funções tratam o sinal em separado antes de começar a dividir.

## Comparação

| operador | testa |
|---|---|
| `==` | igual |
| `!=` | diferente |
| `<` `>` `<=` `>=` | ordem |

**`=` atribui, `==` compara.** `if (n = 0)` atribui zero a `n` e é sempre falso;
`if (n == 0)` compara. O compilador avisa com `-Wall`, e é por isso que o
`-Werror` é teu amigo.

## Lógicos

| operador | é verdadeiro quando |
|---|---|
| `&&` | ambos os lados são verdadeiros |
| `\|\|` | pelo menos um é |
| `!` | o lado é falso |

## Curto-circuito: isto protege-te

O `&&` e o `||` **param assim que o resultado é conhecido**.

    if (p != NULL && p->valor == 1)

Se `p` for NULL, o lado direito nunca é avaliado, e o programa não rebenta. Se
a ordem fosse invertida, rebentava.

É o idioma mais usado em C para verificar antes de usar:

    if (s && s[0])              s existe e não está vazio
    if (i < len && str[i])      não lê fora dos limites

## Em C não há tipo booleano (nos projetos da 42)

Zero é falso; **qualquer outro valor** é verdadeiro.

    if (strcmp(a, b))           verdadeiro quando são DIFERENTES

É a pegadilha clássica: o `strcmp` devolve `0` quando as strings são iguais, por
isso `if (strcmp(a, b))` entra quando são diferentes. Escreve
`if (strcmp(a, b) == 0)` quando queres "iguais".

## Incremento

    i++     usa o valor, depois incrementa
    ++i     incrementa, depois usa o valor

    s[i++] = c;     escreve em s[i] e depois avança
    s[++i] = c;     avança e depois escreve

Os dois aparecem em código de C real. Quando a diferença não importa, escolhe o
mais legível; quando importa, escreve em duas linhas em vez de ser esperto.
