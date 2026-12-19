# Política de segurança

O ft42 corre código — respostas de exercícios e projetos que podem ser de
outra pessoa — por isso o isolamento é levado a sério. Esta página diz como
reportar um problema e o que já se sabe.

## Reportar uma vulnerabilidade

Se encontrares uma forma de o ft42 escrever, ler ou correr algo fora da pasta
de trabalho, ou de manipular o terminal de quem avalia, **não abras uma issue
pública**. Usa antes o canal privado do GitHub:

- **Security advisories** → *Report a vulnerability*, em
  <https://github.com/cabral-bento/ft42/security/advisories/new>

Inclui, se puderes:

- o que conseguiste fazer (ler um ficheiro, escrever fora da pasta, etc.);
- o modo em que aconteceu (`ft42 doctor` diz se estás em **JAILED** com
  `bwrap` ou em **REDIRECTED** sem ele);
- um exemplo mínimo que o reproduza, com ficheiros-isco fictícios — **nunca
  segredos reais**.

Resposta esperada: um reconhecimento em poucos dias e uma correção ou
explicação assim que o problema estiver confirmado.

## Modelo de ameaça, em duas linhas

- **Com `bwrap` (JAILED):** o sistema entra só de leitura, só a pasta de
  trabalho é escrevível, sem rede. É isolamento garantido pelo kernel.
- **Sem `bwrap` (REDIRECTED):** há uma rede de segurança por padrões, mas
  **não é uma fronteira** — quem quiser escapar, escapa. Instala o
  `bubblewrap` para ter isolamento a sério.

O registo dos ataques já feitos ao próprio ft42, e do que foi corrigido, está
em [`docs/ACHADOS-SEGURANCA.md`](docs/ACHADOS-SEGURANCA.md).

## O que o ft42 nunca faz

- Não envia nada para fora da tua máquina: não há telemetria nem rede.
- O teu progresso vive em `~/.ft42/`, nunca no repositório.
