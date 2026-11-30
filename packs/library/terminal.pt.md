# O que é um terminal

## A ideia

O terminal é uma forma de dar ordens ao computador escrevendo em vez de clicar.

Tudo o que fazes com o rato — abrir pastas, copiar ficheiros, instalar programas —
também se faz escrevendo. E muita coisa que **não** se faz com o rato só se faz
assim.

Quando abres um terminal, vês algo como:

    cabral@maquina:~$

Isso chama-se a **prompt**. Significa "estou à espera". Escreves um comando,
carregas Enter, e o computador faz o que lhe pediste.

## Porque é que vale a pena

Três razões concretas, não filosóficas.

**É repetível.** Um comando pode ser guardado num ficheiro e corrido mil vezes.
Uma sequência de cliques não.

**É combinável.** Podes ligar comandos uns aos outros e construir coisas que
ninguém escreveu. É o que vais aprender nos pipes.

**É o que existe nos servidores.** Uma máquina que serve páginas web não tem
ecrã. Tudo o que se faz nela, faz-se por terminal.

## A anatomia de um comando

    ls -l /home
    │  │   │
    │  │   └── argumento: em que é que ele trabalha
    │  └────── opção: como é que ele trabalha
    └───────── o comando: o que fazer

As opções começam por `-` e mudam o comportamento. Os argumentos dizem sobre o
quê. Muitos comandos funcionam sem nenhum dos dois.

## Coisas que te vão salvar tempo

**Tab completa.** Escreve `dow` e carrega Tab: fica `Downloads/`. Usa-o sempre.
Além de ser mais rápido, evita erros de escrita — e um nome mal escrito num
comando que apaga ficheiros é um problema a sério.

**Setas percorrem o histórico.** Seta para cima traz o comando anterior. Não
voltes a escrever o que já escreveste.

**Ctrl+C interrompe.** Se um comando ficou pendurado ou está a imprimir sem
parar, Ctrl+C mata-o.

**Ctrl+L limpa o ecrã.** O mesmo que o comando `clear`, mas mais rápido.

## O que não é

O terminal não é mais perigoso do que o gestor de ficheiros. É mais **directo**:
faz exactamente o que dizes, sem perguntar "tem a certeza?". A diferença está aí,
e é por isso que vale a pena ler um comando antes de carregar Enter.
