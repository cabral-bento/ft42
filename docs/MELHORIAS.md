# Ideias de melhoria

Uma lista para escolher, não um plano. Cada ideia vem com o que a motivou —
quase todas saíram da travessia completa da aplicação (922 ecrãs × 3 línguas,
788 exercícios com respostas certas e erradas, testes de mutação aos exames).

## Para quem pratica

1. **`ft42 rendu --watch`: corrigir ao gravar.** O modo de pasta já existe;
   falta o passo seguinte do examshell moderno: vigiar o ficheiro (só `stat`,
   sem dependências) e corrigir sozinho a cada gravação no editor. Quem usa o
   vim deixa de alternar janelas.

2. **Exame a sério no `rendu`: níveis, sorteio e relógio.** O examshell sorteia
   um exercício por nível e só sobe de nível quando passa; uma falha custa
   tempo. Juntar `--minutos` ao `rendu` (o `ft42 exame` já tem o relógio) e a
   regra «um por nível» tornava-o um simulador fiel.

3. **Ficheiros de partida no `rendu`.** O `broken_gnl` é «repara este ficheiro»
   e o `tsp` dá «as partes aborrecidas»: hoje a pessoa começa de um ficheiro
   vazio. Guardar no pack um `starter` (o ficheiro partido, o esqueleto) e
   pô-lo em `rendu/` na primeira vez — nunca por cima do que já lá está.

4. **Revisão espaçada.** Os exercícios resolvidos há uma semana voltam a
   aparecer, um ou dois por sessão, começando pelos que custaram mais
   tentativas. É o que fixa o que se aprendeu para o dia do exame.

5. **O que mais te custa, como sessão.** O `progress` já sabe onde se tropeça
   mais; falta um `ft42 rendu --fraquezas` que monte uma sessão só com
   exercícios desses conceitos.

## A qualidade dos testes

6. **Os limites dos ranks 01 e 02.** Os testes de mutação mostraram ~60
   exercícios onde trocar `c <= 'z'` por `c < 'z'`, ou `argc >= 2` por
   `argc > 2`, passa despercebido: ninguém testa o `z`, o `9`, nem o número
   exacto de argumentos. Um caso por fronteira fecha quase todos.

7. **Tornar a travessia permanente.** Os três scripts desta revisão (abrir
   todos os ecrãs, submeter certo/errado a todos os exercícios, mutar as
   referências) podiam viver em `tools/` e correr no `doctor --ci`. Foi assim
   que se encontraram o `chmod` que passava com `echo`, os Makefiles partidos
   que «falhavam certo» e onze exames sem teste.

8. **Mostrar o stderr no shell.** Um `127` diz «comando não encontrado», mas o
   relatório só diz «código de saída errado». Mostrar a primeira linha do
   stderr — e dizer o que significam o 127 e o 126 — poupa uma volta.

## A língua

9. **Nomes ingleses para os comandos e opções.** `project` já mudou; ficaram
   `percurso`, `ler`, `lingua`, `declarar`, `exame` e `--nivel`, `--esquecer`,
   `--tudo`, `--minutos`, `--versao`. Aliases ingleses (`path`, `read`,
   `language`, `declare`, `exam`, `--level`…) sem tirar os portugueses.

10. **Traduções que não envelhecem.** Quando um enunciado português muda, a
    tradução inglesa fica velha sem ninguém saber. Guardar na tradução um hash
    do original e fazer o `test_traducao` avisar quando não bate.

11. **Francês nos exercícios.** A interface e a biblioteca estão em francês;
    os enunciados recuam para o inglês. São os mesmos ficheiros de
    `packs/i18n/`, com `fr/` ao lado de `en/`.

## O resto

12. **Levar o progresso entre máquinas.** Quem pratica no cluster e em casa tem
    duas bases. `ft42 progress --export` / `--import` (um JSON) resolve sem
    servidor.

13. **`ft42 next` mais claro.** Mostra `001 Where am I?` e `001 The first
    target` lado a lado: falta o trilho (`shell/001`, `make/001`).

14. **Um aspecto sem Unicode.** Alguns terminais das máquinas da 42 (e o
    `screen` antigo) desenham mal `═`, `✔`, `↑`. Um terceiro aspecto só ASCII
    completa os dois que já existem.
