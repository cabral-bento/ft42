# Condições

## if, else if, else

    if (n > 0)
        positivo();
    else if (n < 0)
        negativo();
    else
        zero();

As chaves são opcionais quando o corpo tem uma instrução só — mas põe-nas
sempre que houver mais de uma, e muita gente põe sempre.

## O erro das chaves em falta

    if (n > 0)
        a();
        b();        ← corre SEMPRE, não faz parte do if

A indentação engana; o compilador só olha para a instrução seguinte. Com chaves,
não há dúvida:

    if (n > 0)
    {
        a();
        b();
    }

## O ponto e vírgula a mais

    if (n > 0);
        a();        ← corre sempre

O `;` fecha o `if` com um corpo vazio. O compilador avisa com `-Wall`, e é mais
uma razão para o `-Werror`.

## O operador ternário

    max = (a > b) ? a : b;

Lê-se: se `a > b`, então `a`, senão `b`. É uma **expressão**, por isso pode estar
do lado direito de uma atribuição ou dentro de um `return`:

    return (n < 0 ? -n : n);

Usa-o quando a alternativa é um `if` de quatro linhas para escolher entre dois
valores. Não o aninhes: dois ternários encaixados são ilegíveis.

A Norma da 42 permite-o.

## switch

    switch (c)
    {
        case 'a':
            fazer_a();
            break;
        case 'b':
            fazer_b();
            break;
        default:
            outro();
    }

**O `break` não é opcional.** Sem ele, a execução continua para o caso seguinte
— chama-se *fall-through* e é quase sempre um bug.

O `switch` só funciona com inteiros e caracteres, não com strings. Para despachar
por string, é uma cadeia de `if` com `strcmp`.

## Verificar antes de usar

O idioma mais importante de C:

    if (s == NULL)
        return (NULL);

Uma função que recebe um ponteiro verifica-o antes de o seguir. Seguir um
ponteiro nulo é um segfault imediato.

Com o curto-circuito do `&&`, isso escreve-se numa linha:

    if (!s || !s[0])
        return (0);

`!s` é verdadeiro quando `s` é NULL. Se for, o lado direito nunca é avaliado.

## Comparar com uma constante

Há quem escreva `if (0 == n)` em vez de `if (n == 0)`, para que um `=` escrito
por engano dê erro de compilação em vez de atribuir. Chama-se condição de Yoda.

Com `-Wall -Werror`, o compilador já te avisa, por isso escreve a forma natural.
