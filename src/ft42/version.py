"""Versão do ft42.

Uma só fonte de verdade: o `ft42 --versao`, o `doctor` e o README leem daqui.
"""

VERSION = "1.11.0"

#: O que mudou, do mais recente para o mais antigo. Cada linha é uma fase do
#: plano em docs/PLANO.md.
CHANGELOG = (
    ("1.11.0", "o trilho de Makefile esta completo: 200 exercicios, do "
               "primeiro alvo ao Makefile que se entrega"),
    ("1.10.0", "70 exercicios de Makefile: as funcoes de texto e as "
               "condicionais, com as dependencias automaticas explicadas "
               "peca por peca -- 120 de 200"),
    ("1.9.0", "o trilho de shell esta completo: 200 exercicios, do `pwd` a um "
              "doctor de projeto com codigo de saida"),
    ("1.8.0", "60 exercicios de shell: sed e awk, e encontrar/arquivar/"
              "comparar ficheiros -- 140 de 200"),
    ("1.7.0", "30 exercicios de filtros de texto no trilho de shell (80 de "
              "200), e a suite passou a verificar a referencia de TODOS os "
              "exercicios em vez dos primeiros dez"),
    ("1.6.0", "acertar segue para o exercicio seguinte, com a explicacao do "
              "que acabaste de resolver -- que antes so aparecia a quem "
              "falhasse tres vezes"),
    ("1.5.0", "o trilho de Python esta completo: 200 exercicios em 12 "
              "conceitos, do print a asyncio, com 36 paginas de biblioteca "
              "em formato de man"),
    ("1.4.0", "conteudo: o trilho de Python passou de 10 para 115 exercicios "
              "em quatro conceitos novos, e a biblioteca ganhou 12 paginas em "
              "formato de man simplificado"),
    ("1.3.0", "nada está trancado: qualquer exercício abre-se a qualquer "
              "momento e o aviso vai dentro dele; e a primeira pergunta de "
              "quem chega é a língua"),
    ("1.2.0", "o início é um menu de escolhas e não o exercício seguinte: "
              "trilhos, exame cronometrado, biblioteca, projetos e progresso "
              "num número cada; e a língua muda-se de dentro da biblioteca"),
    ("1.1.0", "liberdade: um item trancado faz-se mesmo assim (`f`), declara-se "
              "o que já se sabe (`j`, ou `ft42 declarar`), e o início mostra "
              "todos os trilhos abertos"),
    ("1.0.0", "memory safety ligado de facto (ASan com a culpa atribuída pela "
              "posse) e o benchmark do push_swap a dar a nota, não um aviso"),
    ("0.9.0", "trilho de Python: oráculo com análise estática por AST, 10 "
              "exercícios e 9 páginas — 180 exercícios em quatro trilhos"),
    ("0.8.0", "biblioteca completa nas três línguas: 129 páginas, e o `ler` "
              "passou a tolerar plurais, acentos e nomes parciais"),
    ("0.7.0", "cinco contratos de projeto, as cinco formas que os projetos do "
              "Common Core têm; bónus do libft e get_next_line"),
    ("0.6.0", "modo de exame cronometrado, e testes funcionais de ft_printf "
              "(70 casos) e push_swap (23 casos)"),
    ("0.5.0", "testers de projeto: pipeline de 7 fases, contrato do libft e "
              "harness de 15 funções"),
    ("0.4.0", "70 exercícios de exame importados do 42_examshell e corrigidos"),
    ("0.3.0", "biblioteca com 43 páginas em português, navegável por conceito"),
    ("0.2.0", "50 exercícios de Makefile, avaliados pelo efeito de correr make"),
    ("0.1.0", "navegação com pilha, barra de teclas, paginação e procura"),
    ("0.0.1", "motor: atribuição de culpa, sandbox, escada de conceitos, "
              "50 exercícios de shell"),
)
