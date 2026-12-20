# Criar, copiar, mover e apagar

## Os cinco comandos

    mkdir   criar pasta
    touch   criar ficheiro vazio
    cp      copiar
    mv      mover ou renomear
    rm      apagar

## mkdir — criar pastas

    mkdir trabalhos

Duas opções que valem a pena:

`mkdir -p a/b/c` cria a cadeia toda. Sem o `-p`, falha se o `a` não existir,
porque não se pode criar o `b` dentro de uma pasta que não existe.

O `-p` também **não se queixa** se a pasta já existir, o que o torna seguro em
scripts: `mkdir -p obj` pode correr mil vezes sem erro.

## touch — criar ficheiros

    touch diario.txt

Cria o ficheiro se não existir. Se já existir, **não apaga nada** — só actualiza
a data de modificação, como se o tivesses "tocado". Usar `touch` num ficheiro
com conteúdo é seguro.

Para criar um ficheiro já com texto, usa-se redireção: `echo ola > f.txt`.

## cp e mv — a ordem é sempre a mesma

    cp origem destino
    mv origem destino

**De onde** primeiro, **para onde** depois. Em todos os comandos deste género.

O `cp` deixa o original; o `mv` não.

Para pastas, o `cp` precisa de `-r` (*recursive*): `cp -r pasta copia`. O `mv`
não precisa, porque mover uma pasta é só mudar uma entrada.

Renomear e mover são a mesma operação:

    mv a.txt b.txt          renomeia
    mv a.txt pasta/         move
    mv a.txt pasta/b.txt    as duas coisas

Faz sentido quando percebes que o nome de um ficheiro é apenas uma entrada numa
pasta.

## rm — não há reciclagem

    rm lixo.txt
    rm -r pasta

**O que o `rm` apaga desaparece.** Não há Ctrl+Z, não há pasta de lixo. É a
diferença mais importante entre o terminal e um gestor de ficheiros gráfico.

Três hábitos que te vão salvar:

**Usa o Tab para completar nomes.** Um nome mal escrito num `rm` é um problema a
sério.

**Antes de apagar com um padrão, lista primeiro.** Corre `ls *.txt` e olha para
o que apareceu. Só depois troca o `ls` por `rm`.

**Desconfia de espaços.** `rm -r / casa` não é `rm -r /casa`. O primeiro tenta
apagar a raiz do sistema.

O `rm -i` pergunta antes de cada ficheiro. É lento e, enquanto estás a aprender,
vale a pena.

## Sobrescrever sem avisar

`cp` e `mv` escrevem por cima do destino **sem perguntar**. Se `copia.txt` já
existia com trabalho teu, perdeu-se.

Os dois aceitam `-i`, que pergunta antes. E `cp -n` nunca sobrescreve.
