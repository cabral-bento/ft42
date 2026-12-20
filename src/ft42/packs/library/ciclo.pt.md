# Ciclos

## while

    while (condicao)
    {
        corpo();
    }

Testa, corre, repete. Se a condição for falsa à primeira, o corpo nunca corre.

É o ciclo que a Norma da 42 favorece, e o que verás em quase todo o código do
curso.

## O ciclo mais comum de C

    i = 0;
    while (s[i] != '\0')
        i++;

Percorrer uma string até ao terminador. É literalmente o `strlen`, e o padrão
repete-se dezenas de vezes num projeto.

Escreve-se também `while (s[i])`, porque `'\0'` vale zero e zero é falso. As
duas formas são equivalentes; a segunda é mais curta e mais usada.

## for

    for (i = 0; i < n; i++)
        corpo();

Junta as três partes — inicialização, condição, avanço — numa linha. É o mesmo
que:

    i = 0;
    while (i < n)
    {
        corpo();
        i++;
    }

A Norma da 42 **proíbe o `for`** nos projetos de C. Não é por ser pior: é para
te obrigar a ver a estrutura do ciclo em separado. Usa `while`.

## do while

    do
    {
        corpo();
    } while (condicao);

Corre o corpo **antes** de testar, por isso executa pelo menos uma vez. Raro, e
também fora da Norma.

## break e continue

    while (s[i])
    {
        if (s[i] == c)
            break;          sai do ciclo
        if (s[i] == ' ')
        {
            i++;
            continue;       salta para a próxima volta
        }
        i++;
    }

Cuidado com o `continue` num `while`: se o avanço do índice estiver no fim do
corpo, o `continue` salta-o e o ciclo nunca termina. É uma causa comum de ciclo
infinito.

## Ciclos infinitos

Três causas, por ordem de frequência:

**Esquecer o avanço.**

    while (i < n)
        soma += a[i];       i nunca muda

**Avançar na condição errada.** Um `continue` que salta o `i++`.

**A condição nunca ficar falsa.** Um `while (i != n)` em que o `i` salta de dois
em dois e o `n` é ímpar.

Se um programa ficou pendurado, Ctrl+C mata-o. Depois procura a variável que
controla o ciclo e confirma que ela muda em **todos** os caminhos.

## Ciclos aninhados

    i = 0;
    while (i < linhas)
    {
        j = 0;
        while (j < colunas)
        {
            tabela[i][j] = 0;
            j++;
        }
        i++;
    }

**O `j = 0` tem de estar dentro do ciclo de fora.** Se estiver fora, o ciclo
interior só corre na primeira volta. É um erro que custa muito tempo a ver,
porque o código parece certo.

## Não leias fora dos limites

    while (i < len && s[i] != c)

A ordem importa: testa o limite **antes** de acessar. Pelo curto-circuito do
`&&`, se `i >= len` o `s[i]` nunca é lido.

Invertido, lias um byte fora do array antes de descobrir que não devias.
