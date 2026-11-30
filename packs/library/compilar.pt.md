# O que um compilador faz

## De texto a programa

Escreves texto num ficheiro `.c`. O processador não entende texto: entende
instruções binárias. O compilador é o tradutor.

    cc main.c -o programa
    ./programa

## As quatro etapas

Uma compilação passa por quatro fases, e vale a pena saber porque é que isso
importa quando algo falha.

**1. Pré-processamento.** Resolve as linhas que começam por `#`: substitui cada
`#include` pelo conteúdo do ficheiro, expande os `#define`, decide os `#ifdef`.
O resultado é um ficheiro `.c` gigante, só com código C.

    cc -E main.c        mostra o resultado desta fase

**2. Compilação.** Traduz o C para assembly.

**3. Montagem.** Traduz o assembly para código máquina, num ficheiro objecto
`.o`. Este ainda não corre: tem buracos onde as funções de outros ficheiros
deviam estar.

    cc -c main.c        para aqui, e dá-te o main.o

**4. Ligação.** Junta os `.o` e as bibliotecas, preenche os buracos, e produz o
executável.

## Porque é que saber isto ajuda

Porque as mensagens de erro são diferentes em cada fase, e dizem-te onde
procurar.

| mensagem | fase | causa típica |
|---|---|---|
| `No such file or directory` num include | 1 | caminho errado, falta `-I` |
| `expected ';' before` | 2 | erro de sintaxe teu |
| `implicit declaration of function` | 2 | falta um `#include` ou um protótipo |
| `undefined reference to` | 4 | a função não existe em nenhum `.o` nem biblioteca |

O `undefined reference` é o que mais confunde, porque o código compila e só falha
no fim. Significa: "sei que esta função existe (viste o protótipo), mas não
encontro o corpo dela".

## As flags da 42

    cc -Wall -Wextra -Werror main.c -o programa

| flag | faz |
|---|---|
| `-Wall` | liga os avisos comuns |
| `-Wextra` | liga mais alguns |
| `-Werror` | transforma qualquer aviso em erro |

São obrigatórias em todos os projetos. A moulinette compila com elas, e um
projeto que só compila sem elas está reprovado.

O `-Werror` parece hostil e é a melhor coisa das três: um aviso do compilador é
quase sempre um bug a avisar-te com antecedência.

## Outras que vais usar

| flag | para que serve |
|---|---|
| `-o nome` | como se chama o resultado |
| `-c` | para na fase 3, produz um `.o` |
| `-I pasta` | onde procurar headers |
| `-g` | guarda informação para o depurador |
| `-fsanitize=address` | deteta erros de memória em execução |

O `cc` e o `gcc` são praticamente o mesmo na maioria dos sistemas Linux; o `cc`
é o nome genérico e é o que os subjects usam.
