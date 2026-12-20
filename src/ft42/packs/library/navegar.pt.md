# Navegar entre pastas

## Os três comandos

    pwd     onde estou
    ls      o que há aqui
    cd      ir para outro sítio

São os primeiros que se aprendem e os mais usados de todos.

## pwd — onde estou

`pwd` significa **p**rint **w**orking **d**irectory. Imprime o caminho absoluto
da pasta onde estás:

    $ pwd
    /home/cabral/Desktop

A "pasta de trabalho" é uma propriedade da tua sessão. Todos os comandos
relativos partem dela.

## ls — o que há aqui

`ls` lista o conteúdo. Sem argumentos, lista a pasta actual.

As opções que valem a pena:

| opção | o que faz |
|---|---|
| `-a` | mostra também os nomes escondidos (os que começam por ponto) |
| `-l` | uma linha por ficheiro, com permissões, dono, tamanho e data |
| `-h` | tamanhos legíveis (`4.0K` em vez de `4096`) — usa-se com `-l` |
| `-t` | ordena pelos mais recentes primeiro |
| `-R` | desce às subpastas |

Combinam-se: `ls -lah` é a forma mais comum de todas.

Com um argumento, lista outra pasta sem lá ir: `ls /usr/bin`.

## cd — mudar de pasta

| comando | efeito |
|---|---|
| `cd Desktop` | entra na subpasta `Desktop` |
| `cd ..` | sobe um nível |
| `cd` | volta à tua pasta pessoal |
| `cd ~` | o mesmo |
| `cd /usr/bin` | vai para um caminho absoluto |
| `cd -` | volta à pasta onde estavas antes |

O `cd -` é mais útil do que parece: salta entre dois sítios sem escrever os
caminhos.

## O silêncio quer dizer sucesso

`cd` não imprime nada quando funciona. Isso não é falta de informação — é a
convenção do Unix: um comando que correu bem cala-se, e só fala quando há um
problema.

Isso é o que permite encadear comandos sem que o ecrã fique inundado. Se queres
confirmar que o `cd` funcionou, corre `pwd`.

## Quando te perdes

Dois comandos resolvem qualquer desorientação:

    pwd     para saber onde estás
    cd      para voltar ao princípio

E se um caminho não funciona, `ls` da pasta acima mostra-te os nomes certos.
Quase sempre é um nome mal escrito ou uma maiúscula trocada.
