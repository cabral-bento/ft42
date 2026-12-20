# Pedir ajuda ao sistema

## Ninguém decora isto

Nenhum programador decora as opções de todos os comandos. O que se aprende é
**onde procurar**, e o sistema traz a documentação consigo — sem internet.

## man — o manual completo

    man ls

Abre a página de manual. Navega-se com as setas, procura-se com `/palavra`, e
sai-se com **`q`**.

A estrutura de uma página de `man` é sempre a mesma:

| secção | o que diz |
|---|---|
| NAME | o nome e uma linha |
| SYNOPSIS | a forma de o invocar |
| DESCRIPTION | o que faz, e as opções uma a uma |
| EXAMPLES | exemplos, quando existem |
| SEE ALSO | comandos relacionados |

O **SYNOPSIS** é a parte que vale aprender a ler:

    ls [OPTION]... [FILE]...

Os parêntesis rectos marcam o que é opcional. Os `...` significam "um ou mais".

## --help — o resumo

    ls --help

Imprime um resumo e devolve a prompt. Mais curto que o `man`, e funciona em
comandos que não têm página de manual.

Quando o resumo é longo, combina com o `less`:

    ls --help | less

## Procurar quando não sabes o nome do comando

    man -k copiar
    apropos ficheiros

Procuram nas descrições de todas as páginas. Útil quando sabes o que queres
fazer mas não como se chama.

## As secções do manual

Alguns nomes existem em mais de um sítio. `man printf` dá-te o **comando**
`printf`; a **função** C chama-se igual e está na secção 3:

    man 3 printf

As secções que te interessam:

| secção | o que contém |
|---|---|
| 1 | comandos do terminal |
| 2 | chamadas ao sistema (`open`, `read`, `write`) |
| 3 | funções de biblioteca (`malloc`, `printf`, `strlen`) |

Isto vai ser essencial no libft: `man 3 strlen` dá-te exactamente o
comportamento que tens de reproduzir, incluindo o que acontece nos casos
estranhos.

## Ler o `man` é a competência

A diferença entre decorar comandos e perceber o sistema está aqui. Um `man` bem
lido responde a perguntas que uma pesquisa na internet responde mal — porque o
manual descreve **a versão que tens instalada**, e não uma qualquer.
