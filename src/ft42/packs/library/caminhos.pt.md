# Caminhos, pastas e ficheiros

## A árvore

Os ficheiros do sistema estão organizados numa árvore. A raiz chama-se `/` — uma
só barra.

    /
    ├── home
    │   └── cabral          ← a tua pasta pessoal
    │       ├── Desktop
    │       └── Downloads
    ├── usr
    │   └── bin             ← onde vivem os programas
    └── tmp                 ← ficheiros temporários

Não há letras de unidade como em Windows. Tudo pende de `/`, incluindo discos
externos e pens.

## Caminho absoluto e caminho relativo

Um **caminho absoluto** começa em `/` e diz exactamente onde algo está:

    /home/cabral/Desktop/notas.txt

Funciona de qualquer sítio, como um endereço postal completo.

Um **caminho relativo** não começa por `/` e conta-se a partir de onde estás:

    Desktop/notas.txt

Se estiveres em `/home/cabral`, os dois apontam para o mesmo ficheiro. Se
estiveres noutro sítio, o segundo aponta para outra coisa ou para nada.

## Os três atalhos que vais usar sempre

| atalho | significa |
|---|---|
| `.` | a pasta onde estou |
| `..` | a pasta acima |
| `~` | a minha pasta pessoal |

Não são truques de escrita: `.` e `..` são entradas reais em todas as pastas, e
vês-las com `ls -a`.

Combinam-se: `../../Downloads` sobe dois níveis e entra em `Downloads`.
E `~/Desktop` é a tua pasta pessoal mais `Desktop`, de onde quer que estejas.

## Nomes: o que o Unix faz diferente

**Maiúsculas contam.** `Notas.txt` e `notas.txt` são dois ficheiros diferentes.
Isto apanha quem vem de Windows, e apanha sobretudo em código: `#include
"Libft.h"` não encontra `libft.h`.

**A extensão não é obrigatória nem significa nada ao sistema.** Um ficheiro
chamado `programa` pode ser executável e um chamado `foto.png` pode ser texto. A
extensão é uma convenção para humanos e para programas, não uma regra.

**Nomes com espaços dão trabalho.** `meu ficheiro.txt` tem de ser escrito
`"meu ficheiro.txt"` ou `meu\ ficheiro.txt`, senão o comando vê dois
argumentos. Por isso quase todo o mundo evita espaços em nomes de ficheiros de
trabalho.

**Um ponto no início esconde.** `.bashrc` não aparece no `ls` normal. É onde os
programas guardam configurações.
