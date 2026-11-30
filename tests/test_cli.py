"""Testes do comando e do laço de navegação.

O laço é o mesmo para qualquer ecrã, por isso testá-lo uma vez cobre as teclas
globais em todos: `v`, `i`, `/`, `?` e `q` não são reimplementadas por ecrã
nenhum.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ft42.cli import main  # noqa: E402


@pytest.fixture()
def db(tmp_path) -> Path:
    return tmp_path / "progresso.db"


def run(db: Path, *args: str) -> int:
    return main(["--db", str(db), "--no-color", "--no-clear", *args])


def unlock(db: Path, upto: int) -> None:
    """Marca os exercícios anteriores como resolvidos, para destrancar o alvo.

    Sem isto, `shell 22` abre o ecrã de trancado em vez do exercício — o que é
    o comportamento certo para quem acaba de chegar, mas não é o que se quer
    testar aqui.
    """
    from ft42.core.progress import Progress

    with Progress(db) as progress:
        for number in range(1, upto):
            progress.record(f"shell/{number:03d}", passed=True, seconds=1)


def typing(monkeypatch, *respostas: str) -> None:
    """Encadeia respostas ao `input`, acabando sempre em sair."""
    fila = iter([*respostas, "q"])

    def fake(_prompt=""):
        try:
            return next(fila)
        except StopIteration:  # pragma: no cover
            raise EOFError
    monkeypatch.setattr("builtins.input", fake)


# ===========================================================================
#  Comandos de consulta
# ===========================================================================


def test_doctor(db, capsys):
    code = run(db, "doctor")
    out = capsys.readouterr().out
    assert code == 0, "faltam ferramentas nesta máquina"
    assert "50 de Shell + 50 de Makefile" in out
    assert "87 conceitos" in out
    assert "SEGURANÇA" in out


def test_list_mostra_os_dois_trilhos(db, capsys):
    run(db, "list")
    out = capsys.readouterr().out
    assert "001  Onde estou?" in out
    assert "050  Um script robusto" in out
    assert "050  O Makefile completo" in out
    assert "0/180" in out


def test_list_marca_trancados(db, capsys):
    run(db, "list")
    assert "🔒" in capsys.readouterr().out


def test_next(db, capsys):
    run(db, "next")
    out = capsys.readouterr().out
    assert "nível 0" in out
    assert "Onde estou?" in out


def test_reset_de_exercicio_inexistente(db, capsys):
    assert run(db, "reset", "999") == 1
    assert "não encontrei" in capsys.readouterr().out


def test_shell_com_exercicio_inexistente(db, capsys):
    assert run(db, "shell", "999") == 1
    assert "não encontrei" in capsys.readouterr().out


# ===========================================================================
#  O laço: as teclas globais
# ===========================================================================


def test_inicio_desenha_e_sai(db, capsys, monkeypatch):
    typing(monkeypatch)
    assert run(db) == 0
    out = capsys.readouterr().out
    assert "A SEGUIR" in out
    assert "Onde estou?" in out
    assert "q sair" in out


def test_enter_no_inicio_abre_o_proximo_exercicio(db, capsys, monkeypatch):
    """N9: o caso comum não exige uma única decisão."""
    typing(monkeypatch, "")
    run(db)
    out = capsys.readouterr().out
    assert "001 Onde estou?" in out, "o enter devia abrir o exercício 001"


def test_voltar_regressa_ao_inicio(db, capsys, monkeypatch):
    typing(monkeypatch, "", "v")
    run(db)
    out = capsys.readouterr().out
    # O último ecrã desenhado antes de sair é o início outra vez.
    assert out.count("A SEGUIR") >= 2


def test_voltar_no_inicio_sai(db, monkeypatch):
    fila = iter(["v"])
    monkeypatch.setattr("builtins.input", lambda _p="": next(fila))
    assert run(db) == 0


def test_inicio_esvazia_a_pilha(db, capsys, monkeypatch):
    typing(monkeypatch, "t", "1", "i")
    run(db)
    out = capsys.readouterr().out
    assert out.count("A SEGUIR") >= 2


def test_ajuda_lista_as_teclas_do_ecra(db, capsys, monkeypatch):
    typing(monkeypatch, "?")
    run(db)
    out = capsys.readouterr().out
    assert "ajuda" in out
    assert "voltar um nível" in out
    assert "procurar exercícios" in out


def test_tecla_desconhecida_explica(db, capsys, monkeypatch):
    typing(monkeypatch, "zzz")
    run(db)
    assert "Não conheço" in capsys.readouterr().out


def test_interrupcao_sai_limpo(db, monkeypatch):
    def interromper(_p=""):
        raise KeyboardInterrupt
    monkeypatch.setattr("builtins.input", interromper)
    assert run(db) == 0


# ===========================================================================
#  Procura
# ===========================================================================


def test_procura_a_partir_de_qualquer_ecra(db, capsys, monkeypatch):
    typing(monkeypatch, "/", "pipe")
    run(db)
    out = capsys.readouterr().out
    assert "procura: pipe" in out
    assert "exercício" in out


def test_procura_sem_resultados_explica(db, capsys, monkeypatch):
    typing(monkeypatch, "/", "xyzqwerty")
    run(db)
    out = capsys.readouterr().out
    assert "Nada encontrado" in out
    assert "ignora" in out


def test_resultado_da_procura_abre_o_exercicio(db, capsys, monkeypatch):
    typing(monkeypatch, "/", "Onde estou", "1")
    run(db)
    out = capsys.readouterr().out
    assert "001 Onde estou?" in out


# ===========================================================================
#  Trilhos e listas
# ===========================================================================


def test_os_trilhos_aparecem_todos(db, capsys, monkeypatch):
    typing(monkeypatch, "t")
    run(db)
    out = capsys.readouterr().out
    for nome in ("Shell", "Makefile", "Exames", "Python", "Biblioteca",
                 "Projetos"):
        assert nome in out, nome


def test_o_que_falta_aparece_marcado_como_tal(db, capsys, monkeypatch):
    """Esconder o que falta faz a ferramenta parecer menor do que é e deixa a
    pessoa sem saber o que vem.

    A lista `PLANNED` está vazia hoje, por isso o teste injecta uma entrada: o
    que se verifica é o mecanismo, não o conteúdo de agora.
    """
    from ft42.ui import screens

    monkeypatch.setattr(
        screens, "PLANNED", [("futuro", "Futuro", "ainda nada")]
    )
    typing(monkeypatch, "t")
    run(db)
    out = capsys.readouterr().out
    assert "Futuro" in out
    assert "por construir" in out


def test_biblioteca_abre_dos_trilhos(db, capsys, monkeypatch):
    """A biblioteca vem logo depois dos trilhos.

    O número era escrito à mão, e ao entrar um quarto trilho este teste passou a
    abrir o trilho de Python em vez da biblioteca.
    """
    from ft42 import app

    typing(monkeypatch, "t", str(len(app.TRACK_SPECS) + 1))
    run(db)
    out = capsys.readouterr().out
    assert "biblioteca" in out
    assert "traduzidas" in out


def test_trilho_de_exames_abre(db, capsys, monkeypatch):
    typing(monkeypatch, "t", "3")
    run(db)
    out = capsys.readouterr().out
    assert "trilhos › exames" in out
    assert "de 70" in out


def test_tecla_b_salta_do_exercicio_para_a_pagina(db, capsys, monkeypatch):
    typing(monkeypatch, "b")
    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "Navegar entre pastas" in out
    assert "conceito: navegar" in out


def test_ler_uma_pagina_pelo_nome(db, capsys, monkeypatch):
    typing(monkeypatch)
    run(db, "ler", "pipe")
    out = capsys.readouterr().out
    assert "Ligar comandos com pipes" in out


def test_ler_conceito_inexistente(db, capsys, monkeypatch):
    typing(monkeypatch)
    assert run(db, "ler", "telepatia") == 1
    assert "não encontrei" in capsys.readouterr().out


def test_um_trilho_por_construir_avisa(db, capsys, monkeypatch):
    """A lista `PLANNED` está vazia — os projetos deixaram de estar por
    construir quando os cinco contratos ficaram prontos, e o menu continuou a
    dizer que faltavam.

    O mecanismo tem de continuar a funcionar para a próxima coisa a anunciar,
    por isso o teste injecta uma.
    """
    from ft42.ui import screens

    monkeypatch.setattr(
        screens, "PLANNED", [("futuro", "Futuro", "ainda nada")]
    )
    typing(monkeypatch, "t", "7")
    run(db)
    assert "ainda não existe" in capsys.readouterr().out


def test_os_projetos_sao_alcancaveis_pelo_menu(db, capsys, monkeypatch):
    """Os cinco contratos existiam e só eram alcançáveis pelo comando.

    Numa ferramenta cuja primeira prioridade é a navegação, uma parte que só
    existe se já souberes que existe não conta.
    """
    from ft42 import app

    typing(monkeypatch, "t", str(len(app.TRACK_SPECS) + 2))
    run(db)
    out = capsys.readouterr().out
    assert "projetos" in out
    assert "CONTRATOS" in out
    # As cinco formas diferentes que os projetos do Common Core têm.
    for nome in ("Libft", "ft_printf", "push_swap", "get_next_line",
                 "Born2beroot"):
        assert nome in out, nome
    assert "cópia isolada" in out
    assert "auditoria dentro de uma VM" in out
    assert "sem Makefile" in out


def test_o_menu_nao_diz_que_os_projetos_faltam(db, capsys, monkeypatch):
    typing(monkeypatch, "t")
    run(db)
    out = capsys.readouterr().out
    linha = next(l for l in out.splitlines() if "Projetos" in l)
    assert "por construir" not in linha, linha


def test_lista_de_shell_pagina(db, capsys, monkeypatch):
    typing(monkeypatch, "t", "1")
    run(db)
    out = capsys.readouterr().out
    assert "página 1/" in out
    assert "n próxima" in out


def test_proxima_pagina(db, capsys, monkeypatch):
    typing(monkeypatch, "t", "1", "n")
    run(db)
    assert "página 2/" in capsys.readouterr().out


def test_filtro_roda(db, capsys, monkeypatch):
    typing(monkeypatch, "t", "1", "f")
    run(db)
    out = capsys.readouterr().out
    assert "por fazer" in out


def test_exercicio_trancado_explica_e_oferece_saida(db, capsys, monkeypatch):
    typing(monkeypatch, "t", "1", "n", "n", "1")
    run(db)
    out = capsys.readouterr().out
    assert "Falta dominar" in out
    assert "POR ONDE COMEÇAR" in out


# ===========================================================================
#  Resolver um exercício
# ===========================================================================


def test_resposta_certa(db, capsys, monkeypatch):
    typing(monkeypatch, "", "pwd", "")
    run(db, "shell", "1")
    assert "correcto" in capsys.readouterr().out


def test_resposta_certa_fica_registada(db, capsys, monkeypatch):
    typing(monkeypatch, "", "pwd", "")
    run(db, "shell", "1")
    capsys.readouterr()
    run(db, "list")
    assert "✔ 001" in capsys.readouterr().out


def test_resposta_errada_mostra_o_diff(db, capsys, monkeypatch):
    typing(monkeypatch, "", "ls", "")
    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "esperado" in out and "obtido" in out


def test_pista_nao_da_a_resposta(db, capsys, monkeypatch):
    typing(monkeypatch, "p")
    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "pista:" in out
    depois = out.split("pista:")[1][:60]
    assert "pwd" not in depois


def test_pedir_solucao_cedo_e_recusado(db, capsys, monkeypatch):
    typing(monkeypatch, "s")
    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "depois de" in out and "tentativa" in out


def test_solucao_a_terceira_falha(db, capsys, monkeypatch):
    unlock(db, 22)
    typing(
        monkeypatch,
        "", "uniq votos.txt", "",
        "", "sort votos.txt", "",
        "", "cat votos.txt", "",
    )
    run(db, "shell", "22")
    out = capsys.readouterr().out
    assert "SOLUÇÃO" in out
    assert "sort votos.txt | uniq" in out
    assert "pegadilha" in out


def test_resposta_vazia_avisa(db, capsys, monkeypatch):
    typing(monkeypatch, "", "")
    run(db, "shell", "1")
    assert "Não escreveste nada" in capsys.readouterr().out


def test_saltar_volta_a_lista(db, monkeypatch):
    typing(monkeypatch, "l")
    assert run(db, "shell", "1") == 0


def test_resposta_de_varias_linhas(db, capsys, monkeypatch):
    """Os exercícios 043 em diante precisam de várias linhas."""
    unlock(db, 43)
    typing(
        monkeypatch,
        "",
        "cat > ola.sh <<'FIM'",
        "#!/bin/bash",
        "echo 'Ola do script'",
        "FIM",
        "chmod +x ola.sh",
        "./ola.sh",
        "",
    )
    run(db, "shell", "43")
    assert "correcto" in capsys.readouterr().out


def test_cancelar_a_resposta_nao_conta_tentativa(db, capsys, monkeypatch):
    chamadas = {"n": 0}

    def fake(_p=""):
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            return ""          # enter: começa a responder
        if chamadas["n"] == 2:
            raise KeyboardInterrupt  # cancela a resposta
        return "q"

    monkeypatch.setattr("builtins.input", fake)
    run(db, "shell", "1")

    from ft42.core.progress import Progress
    with Progress(db) as progress:
        assert progress.stats("shell/001").attempts == 0


# ===========================================================================
#  Conceitos
# ===========================================================================


def test_conceito_mostra_o_caminho_de_estudo(db, capsys, monkeypatch):
    typing(monkeypatch, "/", "ponteiros", "1")
    run(db)
    out = capsys.readouterr().out
    assert "CAMINHO DE ESTUDO" in out or "PRECISA DE" in out


def test_progress_desenha_a_escada(db, capsys, monkeypatch):
    typing(monkeypatch)
    run(db, "progress")
    out = capsys.readouterr().out
    assert "ESCADA DE CONCEITOS" in out
    assert "perito" in out


# ===========================================================================
#  Escrever a resposta sem mudar de modo
# ===========================================================================


def test_resposta_de_uma_linha_submete_logo(db, capsys, monkeypatch):
    """Quem escreve `pwd` e carrega enter espera que algo aconteça.

    A primeira versão exigia carregar enter primeiro e só depois escrever, o
    que criava dois modos invisíveis: numa travessia de teste, `ls` — resposta
    válida ao exercício 002 — foi lido como tecla desconhecida.
    """
    typing(monkeypatch, "pwd")
    run(db, "shell", "1")
    assert "correcto" in capsys.readouterr().out


def test_resposta_de_duas_letras_nao_e_lida_como_tecla(db, capsys, monkeypatch):
    unlock(db, 2)
    typing(monkeypatch, "ls")
    run(db, "shell", "2")
    out = capsys.readouterr().out
    assert "Não conheço" not in out
    assert "correcto" in out


def test_tecla_de_uma_letra_continua_a_ser_tecla(db, capsys, monkeypatch):
    """Nenhum comando de shell tem uma letra só, por isso `p` é sempre pista."""
    typing(monkeypatch, "p")
    run(db, "shell", "1")
    assert "pista:" in capsys.readouterr().out


def test_heredoc_continua_a_ler_linhas(db, capsys, monkeypatch):
    unlock(db, 43)
    typing(
        monkeypatch,
        "cat > ola.sh <<'FIM'",
        "#!/bin/bash",
        "echo 'Ola do script'",
        "FIM",
        "chmod +x ola.sh",
        "./ola.sh",
        "",
    )
    run(db, "shell", "43")
    assert "correcto" in capsys.readouterr().out


def test_linha_que_acaba_em_pipe_continua(db, monkeypatch):
    from ft42.ui.screens import _wants_more

    assert _wants_more("sort f |")
    assert _wants_more("cat > f <<'FIM'")
    assert _wants_more("gcc a.c \\")
    assert _wants_more("if [ -f x ]; then")
    assert not _wants_more("pwd")
    assert not _wants_more("sort votos.txt | uniq")


# ===========================================================================
#  Exercícios que são um ficheiro inteiro
# ===========================================================================


def unlock_all_but_exams(db: Path) -> None:
    from ft42.core.progress import Progress

    with Progress(db) as progress:
        for n in range(1, 51):
            progress.record(f"shell/{n:03d}", passed=True, seconds=1)
            progress.record(f"make/{n:03d}", passed=True, seconds=1)


def test_ficheiro_de_c_aceita_linhas_em_branco(db, capsys, monkeypatch):
    """A Norma da 42 exige uma linha em branco depois das declarações.

    A primeira versão usava a linha vazia para submeter, e por isso submetia
    três linhas de uma função de oito — e dizia que o código não compilava.
    """
    unlock_all_but_exams(db)
    typing(
        monkeypatch,
        "int\tft_strlen(char *str)",
        "{",
        "\tint\ti;",
        "",                       # a linha em branco faz parte do ficheiro
        "\ti = 0;",
        "\twhile (str[i])",
        "\t\ti++;",
        "\treturn (i);",
        "}",
        ".",                      # o ponto sozinho é que submete
    )
    run(db, "shell", "exame/020-ft_strlen")
    out = capsys.readouterr().out
    assert "correcto" in out
    assert "17/17" in out


def test_funcao_proibida_num_exame(db, capsys, monkeypatch):
    unlock_all_but_exams(db)
    typing(
        monkeypatch,
        "#include <string.h>",
        "int\tft_strlen(char *s)",
        "{",
        "\treturn ((int)strlen(s));",
        "}",
        ".",
    )
    run(db, "shell", "exame/020-ft_strlen")
    out = capsys.readouterr().out
    assert "não permitida" in out
    assert "strlen" in out


def test_exame_diz_que_ficheiro_escrever(db, capsys, monkeypatch):
    unlock_all_but_exams(db)
    typing(monkeypatch)
    run(db, "shell", "exame/020-ft_strlen")
    out = capsys.readouterr().out
    assert "escreve o ficheiro ft_strlen.c" in out
    assert "submete" in out


# ===========================================================================
#  Versão, validação de conteúdo e instalador
# ===========================================================================


def test_versao(db, capsys):
    from ft42.version import VERSION

    assert main(["--db", str(db), "--no-color", "--versao"]) == 0
    out = capsys.readouterr().out
    assert VERSION in out
    assert "O QUE MUDOU" in out


def test_changelog_esta_ordenado():
    from ft42.version import CHANGELOG, VERSION

    versoes = [v for v, _ in CHANGELOG]
    assert versoes[0] == VERSION, "a primeira linha é a versão actual"
    chaves = [tuple(int(p) for p in v.split(".")) for v in versoes]
    assert chaves == sorted(chaves, reverse=True), "do mais recente ao mais antigo"


def test_doctor_ci_valida_o_conteudo(db, capsys):
    """É o que uma máquina corre antes de confiar numa versão nova."""
    code = main(["--db", str(db), "--no-color", "--ci", "doctor"])
    out = capsys.readouterr().out
    assert "VALIDAÇÃO DO CONTEÚDO" in out
    assert "50/50" in out
    assert "70/70" in out
    assert code == 0, out


def test_instalador_existe_e_e_executavel():
    raiz = Path(__file__).resolve().parents[1]
    script = raiz / "instalar.sh"
    assert script.exists()
    assert script.stat().st_mode & 0o111


def test_instalador_tem_sintaxe_valida():
    import subprocess

    raiz = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        ["bash", "-n", str(raiz / "instalar.sh")],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr


def test_instalador_nao_copia_nada():
    """Cria um alias para onde o repositório está, para um `git pull`
    actualizar a ferramenta e não haver duas cópias a divergir."""
    raiz = Path(__file__).resolve().parents[1]
    texto = (raiz / "instalar.sh").read_text()
    assert "alias ft42=" in texto
    assert "cp -r" not in texto


# ===========================================================================
#  Sessão de exame cronometrada
# ===========================================================================


def test_exame_cronometrado_mostra_o_relogio(db, capsys, monkeypatch):
    """O exame real é cronometrado, e praticar sem relógio treina a parte
    errada: saber resolver um exercício em vinte minutos é diferente de saber
    resolvê-lo."""
    unlock_all_but_exams(db)
    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear",
          "exame", "--minutos", "180", "--rank", "02"])
    out = capsys.readouterr().out
    assert "Exame rank 02" in out
    assert "180 minutos" in out
    assert "⏱" in out


def test_fim_do_tempo_encerra_a_sessao(db, capsys, monkeypatch):
    unlock_all_but_exams(db)
    typing(monkeypatch, "")
    code = main(["--db", str(db), "--no-color", "--no-clear",
                 "exame", "--minutos", "0", "--rank", "02"])
    out = capsys.readouterr().out
    assert code == 0
    assert "O tempo acabou" in out
    assert "progresso ficou guardado" in out


def test_rank_inexistente_lista_os_que_ha(db, capsys):
    assert main(["--db", str(db), "--no-color", "exame", "--rank", "99"]) == 1
    out = capsys.readouterr().out
    assert "não há exercícios do rank 99" in out
    assert "disponíveis" in out


def test_exame_trancado_explica(db, capsys):
    """Sem os trilhos de shell e Makefile feitos, os exames estão trancados."""
    assert main(["--db", str(db), "--no-color", "exame", "--rank", "02"]) == 1
    out = capsys.readouterr().out
    assert "trancados" in out
    assert "ft42 next" in out


def test_sem_cronometro_nao_ha_relogio(db, capsys, monkeypatch):
    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear"])
    assert "⏱" not in capsys.readouterr().out


def test_o_relogio_conta_para_baixo(tmp_path):
    from ft42 import app
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        assert ctx.clock() == ""
        assert not ctx.expired
        ctx.start_clock(2)
        assert ctx.clock().startswith("⏱ 01:5")
        assert not ctx.expired
        ctx.start_clock(0)
        assert ctx.expired


def test_o_trilho_aceita_um_prefixo_de_rank(tmp_path):
    """`exame/02` dá só os do rank 02, que é o que a sessão cronometrada usa."""
    from ft42 import app
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        todos = ctx.track("exame")
        rank02 = ctx.track("exame/02")
        assert len(rank02) < len(todos)
        assert all(e.id.startswith("exame/02") for e in rank02)


# ===========================================================================
#  `ft42 ler` tem de ser tolerante
# ===========================================================================


def _resolver(db, pedido):
    from ft42 import app
    from ft42.cli import resolver_conceito
    from ft42.ui.screen import Palette

    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        return resolver_conceito(ctx, pedido)


@pytest.mark.parametrize(
    "pedido,esperado",
    [
        ("ponteiro", "ponteiro"),
        # O nome do conceito `ponteiro` é literalmente "ponteiros". Sem a
        # passagem pelo nome exacto, isto dava três candidatos -- e o README
        # deste projeto dava `ft42 ler ponteiros` como exemplo.
        ("ponteiros", "ponteiro"),
        ("  ponteiro  ", "ponteiro"),
        ("PONTEIRO", "ponteiro"),
        ("aritmetica", "aritmetica-ponteiros"),
        ("aritmética", "aritmetica-ponteiros"),
        ("ponteiros para ponteiros", "ponteiro-ponteiro"),
        ("malloc", "malloc"),
        ("ciclos", "ciclo"),
        ("strings", "string"),
        ("tipos", "tipos"),
        ("makefile", "makefile"),
        ("phony", "make-phony"),
    ],
)
def test_ler_resolve(db, pedido, esperado):
    alvo, varias = _resolver(db, pedido)
    assert alvo == esperado, f"{pedido!r} deu {alvo!r} (ou {varias})"


def test_ler_ambiguo_mostra_as_opcoes(db, capsys):
    """`make` dá para dez páginas. Mostrar a lista é a resposta certa;
    recusar sem dizer nada não é."""
    alvo, varias = _resolver(db, "make")
    assert alvo is None
    assert len(varias) > 5

    assert main(["--db", str(db), "--no-color", "ler", "make"]) == 1
    out = capsys.readouterr().out
    assert "dá para várias páginas" in out
    assert "ft42 ler makefile" in out


def test_ler_inexistente_aponta_para_o_indice(db, capsys):
    assert main(["--db", str(db), "--no-color", "ler", "xyzzy"]) == 1
    out = capsys.readouterr().out
    assert "não encontrei" in out
    assert "índice" in out
