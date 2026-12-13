# A travessia

Os scripts com que se percorreu a aplicação inteira antes da versão 1.12. Os
testes dizem se o que se previu funciona; isto procura o que ninguém previu.
Cada um corre numa casa temporária e nunca toca no progresso de ninguém.

| script | o que faz | quanto demora |
|---|---|---|
| `crawl.py LANG LARGURA SAIDA` | abre todos os ecrãs alcançáveis do início, carrega em todas as teclas, e regista rebentamentos, linhas largas demais e português fora do sítio | ~1 min |
| `avalia.py LANG SAIDA [prefixo]` | submete a cada exercício a solução (tem de passar) e respostas erradas (têm de falhar com um relatório legível) | ~10 min |
| `mutantes.py SAIDA prefixo` | muda um operador na referência (`<=` → `<`, `+ 1` → nada…) e vê se os testes dão por isso | ~10 min por trilho |
| `fronteira.py SAIDA/mutantes.json…` | para cada mutante vivo, procura uma entrada de fronteira que o mate, e grava os casos em `fronteira.json` | ~15 min |
| `estatico.py` | procura frases em português fora do `L(...)` | segundos |
| `cli.sh LANG` | corre cada comando da linha de comandos | ~2 min |

Um mutante vivo é um buraco no teste ou uma alteração equivalente (que não
muda o comportamento): é preciso olhar para cada um.

Por exemplo:

    python3 tools/travessia/crawl.py en 80 /tmp/crawl-en
    python3 tools/travessia/mutantes.py /tmp/mut exame/02
    python3 tools/travessia/fronteira.py /tmp/mut/mutantes.json
