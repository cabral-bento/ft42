# Escrever num editor de texto

## Escolher um e saber sair dos outros

Vais precisar de editar ficheiros no terminal. Há vários editores e não importa
muito qual escolhes — importa saberes **sair** daquele em que caíste por acidente.

## nano — o simples

    nano ficheiro.txt

Escreves como num editor normal. As teclas aparecem no fundo do ecrã, onde `^`
significa Ctrl:

| tecla | faz |
|---|---|
| Ctrl+O | gravar |
| Ctrl+X | sair |
| Ctrl+W | procurar |
| Ctrl+K | cortar a linha |

É o editor a recomendar se nunca usaste nenhum. Não tem modos nem surpresas.

## vim — o que vais encontrar

    vim ficheiro.txt

O vim tem **modos**, e é isso que confunde todos à primeira. Quando abre, estás
em modo de comandos: as letras que escreves são ordens, não texto.

O mínimo para sobreviver:

| tecla | faz |
|---|---|
| `i` | entrar em modo de inserção (aí escreves texto) |
| Esc | voltar ao modo de comandos |
| `:w` | gravar |
| `:q` | sair |
| `:wq` | gravar e sair |
| `:q!` | sair **sem** gravar |

**Se ficaste preso no vim:** carrega Esc, depois escreve `:q!` e Enter. Sai sem
gravar nada.

Isto não é uma piada corrente por acaso — o vim é o editor por omissão em muitos
sistemas, e `git commit` sem mensagem abre-o.

## Porque é que o Esc é a tecla mais importante

Em modo de inserção, Esc volta aos comandos. Em modo de comandos, Esc não faz
mal nenhum. Logo: **quando não sabes onde estás, carrega Esc**.

## Não precisas de dominar um editor de terminal

Para escrever código, usa o editor gráfico que preferires — VS Code, o que for.
O que precisas do nano ou do vim é para edições rápidas: corrigir uma linha num
Makefile, escrever uma mensagem de commit, alterar uma configuração numa máquina
remota que não tem ambiente gráfico.

Aprende o nano a sério e o mínimo do vim. É suficiente.
