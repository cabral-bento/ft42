# Permissões de ficheiros

## Ler o que o ls -l mostra

    -rwxr-xr-x  1 cabral cabral  8976 Nov 30 10:00 programa
    │└┬┘└┬┘└┬┘
    │ │  │  └── outros:  r-x  ler e executar
    │ │  └───── grupo:   r-x  ler e executar
    │ └──────── dono:    rwx  ler, escrever e executar
    └────────── tipo:    -    ficheiro normal (d seria pasta)

Três permissões — ler (`r`), escrever (`w`), executar (`x`) — para três grupos:
o dono, o grupo, e todos os outros.

## chmod — mudar permissões

Há duas notações e vale a pena saber as duas.

**Simbólica**, para alterações pontuais:

    chmod +x script.sh      acrescenta execução a todos
    chmod u+x script.sh     só ao dono
    chmod -w ficheiro       tira a escrita
    chmod g+rw ficheiro     dá leitura e escrita ao grupo

**Octal**, para definir tudo de uma vez:

    chmod 755 programa
    chmod 644 dados.txt

Cada dígito é a soma de: 4 para ler, 2 para escrever, 1 para executar.

| dígito | permissões |
|---|---|
| 7 | rwx (4+2+1) |
| 6 | rw- (4+2) |
| 5 | r-x (4+1) |
| 4 | r-- |
| 0 | --- |

`755` significa dono 7 (rwx), grupo 5 (r-x), outros 5 (r-x).

**Duas combinações cobrem quase tudo:** `755` para programas e pastas, `644`
para ficheiros de dados.

## O que o x significa numa pasta

Num ficheiro, `x` é "pode ser executado". Numa pasta, `x` é "pode entrar".

Uma pasta com `r` mas sem `x` deixa-te listar os nomes e não deixa aceder ao que
está dentro. Uma pasta com `x` mas sem `r` deixa-te entrar se souberes o nome,
mas não listar. Isto é usado a sério em servidores.

## Porque é que um script precisa de +x

Um ficheiro de texto não é executável por omissão, mesmo que tenha um shebang.
Escrever o script é um passo; dar-lhe permissão é outro:

    chmod +x correr.sh
    ./correr.sh

Sem o `chmod`, recebes `Permission denied`.

Alternativa sem permissões: `bash correr.sh` — aqui o executável é o `bash`, e o
teu script é só um argumento que ele lê.

## O ./ é obrigatório

    ./correr.sh      funciona
    correr.sh        command not found

A shell só procura programas nas pastas listadas na variável `PATH`, e a pasta
actual **não** está lá — de propósito, por segurança: senão, um ficheiro chamado
`ls` numa pasta qualquer passaria a correr em vez do `ls` verdadeiro.

O `./` diz explicitamente "este ficheiro, aqui".
