"""Tests for the command and the navigation loop.

The loop is the same for any screen, so testing it once covers the global keys
on all of them: `v`, `i`, `/`, `?` and `q` are not reimplemented by any screen.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ft42.core.idioma import t as texto
from ft42.cli import main  # noqa: E402


@pytest.fixture()
def db(tmp_path) -> Path:
    return tmp_path / "progresso.db"


@pytest.fixture(autouse=True)
def lingua_ja_escolhida(tmp_path, monkeypatch) -> Path:
    """By default, the tests run as someone who has already chosen the language.

    The first screen for a newcomer is the language choice, and without this
    each test depended on the **machine's** `~/.ft42/lang` file: half the suite
    passed or failed depending on who ran it. And no test writes to the real
    config.
    """
    from ft42 import contexto

    config = tmp_path / "lang-escolhida"
    config.write_text("pt\n")
    monkeypatch.setattr(contexto, "CONFIG", config)
    return config


def run(db: Path, *args: str) -> int:
    return main(["--db", str(db), "--no-color", "--no-clear", *args])


def unlock(db: Path, upto: int) -> None:
    """Marks the earlier exercises as solved, to unlock the target.

    Without this, `shell 22` opens the locked screen instead of the exercise —
    which is the right behaviour for a newcomer, but not what we want to test
    here.
    """
    from ft42.core.progress import Progress

    with Progress(db) as progress:
        for number in range(1, upto):
            progress.record(f"shell/{number:03d}", passed=True, seconds=1)


def typing(monkeypatch, *respostas: str) -> None:
    """Chains answers to `input`, always ending in quit."""
    fila = iter([*respostas, "q"])

    def fake(_prompt=""):
        try:
            return next(fila)
        except StopIteration:  # pragma: no cover
            raise EOFError
    monkeypatch.setattr("builtins.input", fake)


def menu(db: Path, chave: str) -> str:
    """The number of a start option, derived from the menu.

    Writing the number by hand ties the test to the position: when the fourth
    track came in, a hand-written number started opening something else. The
    menu is data, so it is asked.
    """
    from ft42 import app
    from ft42.ui import screens
    from ft42.ui.screen import Palette

    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        linhas = screens.Home()._rows(ctx)
    for numero, linha in enumerate(linhas, 1):
        if linha[0] == chave:
            return str(numero)
    raise AssertionError(f"o início não tem a opção {chave!r}")


# ===========================================================================
#  Query commands
# ===========================================================================


def test_doctor(db, capsys):
    code = run(db, "doctor")
    out = capsys.readouterr().out
    assert code == 0, "faltam ferramentas nesta máquina"
    #: Derived from the tracks: the doctor's summary is built from them, and the
    #: numbers grow with each batch of content.
    from ft42 import app, contexto
    from ft42.ui.screen import Palette
    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        esperado = " + ".join(
            f"{len(ctx.track(nome))} de {ctx.t(rotulo)}"
            for nome, rotulo, _ in contexto.TRACK_SPECS
        )
    assert esperado in out
    #: Derived from the ladder: a new concept comes in with each batch of
    #: content, and a hand-written 87 forced editing the test instead of checking.
    from ft42.core.content import load_concepts
    from ft42.core.content import DEFAULT_PACKS
    quantos = len(load_concepts(DEFAULT_PACKS / "curriculum.toml"))
    assert f"{quantos} conceitos" in out
    assert "SEGURANÇA" in out


def test_list_mostra_os_dois_trilhos(db, capsys):
    run(db, "list")
    out = capsys.readouterr().out
    assert "001  Onde estou?" in out
    assert "050  Um script robusto" in out
    assert "050  O Makefile completo" in out
    from ft42 import app
    from ft42.ui.screen import Palette
    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        assert f"0/{ctx.total}" in out


def test_list_marca_o_que_vem_acima_do_nivel(db, capsys):
    """No padlock: nothing is locked, and a padlock said the opposite.

    The arrow says what is true — this comes above where you are — and stops
    nothing.
    """
    run(db, "list")
    out = capsys.readouterr().out
    assert "↑" in out
    assert "\U0001F512" not in out


def test_next(db, capsys):
    run(db, "next")
    out = capsys.readouterr().out
    assert "nível 0" in out
    assert "Onde estou?" in out


def test_reset_de_exercicio_inexistente(db, capsys):
    assert run(db, "reset", "999") == 1
    assert "não encontrei" in capsys.readouterr().out


def test_reset_de_um_algarismo_que_o_int_nao_le(db, capsys):
    # "²".isdigit() is True, but int("²") raises: it is a wrong name, not a crash
    assert run(db, "reset", "²") == 1
    assert "não encontrei" in capsys.readouterr().out


TRES = ("shell/001", "make/001", "python/001")
PERGUNTA = {
    ("pt", 3): "Apagar as 3 tentativas de make/001? Não dá para voltar atrás. "
               "y apaga, enter deixa ficar:",
    ("en", 3): "Erase the 3 attempts at make/001? This cannot be undone. "
               "y erases, enter keeps them:",
    ("fr", 3): "Effacer les 3 tentatives de make/001 ? C'est irréversible. "
               "y efface, entrée les garde :",
    ("pt", 1): "Apagar a tentativa de make/001? Não dá para voltar atrás. "
               "y apaga, enter deixa ficar:",
    ("en", 1): "Erase the attempt at make/001? This cannot be undone. "
               "y erases, enter keeps it:",
    ("fr", 1): "Effacer la tentative de make/001 ? C'est irréversible. "
               "y efface, entrée la garde :",
}
VARIOS = {
    "pt": "Há mais de um exercício 001: shell/001, make/001, python/001. Não "
          "apaguei nada. Escreve qual: ft42 reset make/001",
    "en": "There is more than one exercise 001: shell/001, make/001, "
          "python/001. I erased nothing. Say which: ft42 reset make/001",
    "fr": "Il y a plusieurs exercices 001 : shell/001, make/001, python/001. "
          "Je n'ai rien effacé. Précise lequel : ft42 reset make/001",
}
NADA = {"pt": "Não apaguei nada.", "en": "I erased nothing.",
        "fr": "Je n'ai rien effacé."}
SEM_HISTORICO = {"pt": "make/001 ainda não tem tentativas.",
                 "en": "make/001 has no attempts yet.",
                 "fr": "make/001 n'a pas encore de tentatives."}


def _tenta(db: Path, vezes: int = 3) -> None:
    from ft42.core.progress import Progress

    with Progress(db) as progress:
        for ident in TRES * vezes:
            progress.record(ident, passed=False, seconds=1)


def _contas(db: Path) -> list[int]:
    from ft42.core.progress import Progress

    with Progress(db) as progress:
        return [progress.stats(i).attempts for i in TRES]


def _reset(db: Path, qual: str, entrada, *antes: str, lang: str = "pt"):
    """In a process: what is read from a closed or silent input is the point."""
    import subprocess

    return subprocess.run(
        [sys.executable, ROOT / "bin" / "ft42", "--db", db, "--no-color",
         "--lang", lang, *antes, "reset", qual],
        capture_output=True, text=True, timeout=30,
        **({"input": entrada} if isinstance(entrada, str)
           else {"stdin": entrada}))


@pytest.mark.parametrize("lang", VARIOS)
def test_reset_de_um_numero_de_varios_trilhos_nao_apaga(db, lang):
    _tenta(db)
    for numero in ("001", "1"):
        r = _reset(db, numero, "y\n", lang=lang)
        assert r.returncode == 1
        assert " ".join(r.stdout.split()) == VARIOS[lang]
    assert _contas(db) == [3, 3, 3]


@pytest.mark.parametrize("lang, vezes", PERGUNTA)
def test_reset_pergunta_e_so_y_apaga(db, lang, vezes):
    _tenta(db, vezes)
    todas = ("\n", "", "n\n", "yes\n", "s\n")
    for resposta in todas if (lang, vezes) == ("pt", 3) else todas[:1]:
        r = _reset(db, "make/001", resposta, lang=lang)
        assert r.returncode == 1, resposta
        dito = " ".join(r.stdout.split())
        assert dito == f"{PERGUNTA[lang, vezes]} {NADA[lang]}"
    assert _contas(db) == [vezes] * 3
    assert _reset(db, "make/001", "y\n", lang=lang).returncode == 0
    assert _contas(db) == [vezes, 0, vezes]
    r = _reset(db, "make/001", "y\n", lang=lang)
    assert (r.returncode, r.stdout.strip()) == (0, SEM_HISTORICO[lang])


SO_AJUDA = {
    "pt": "Não há tentativas em make/001, mas já viste uma pista ou a solução. "
          "Apagar esse registo? Não dá para voltar atrás. y apaga, enter deixa "
          "ficar:",
    "en": "There are no attempts at make/001, but you have seen a hint or the "
          "solution. Erase that record? This cannot be undone. y erases, enter "
          "keeps it:",
    "fr": "Aucune tentative pour make/001, mais tu as déjà vu un indice ou la "
          "solution. Effacer cette trace ? C'est irréversible. y efface, "
          "entrée la garde :"}


@pytest.mark.parametrize("lang", SO_AJUDA)
@pytest.mark.parametrize("ajuda", ["mark_revealed", "mark_hint"])
def test_reset_limpa_a_ajuda_vista_sem_tentativas(db, lang, ajuda):
    from ft42.core.progress import Progress

    with Progress(db) as progress:
        getattr(progress, ajuda)("make/001",
                                 *(1,) * (ajuda == "mark_hint"))
    for resposta, sobra, codigo in (("\n", True, 1), ("y\n", False, 0)):
        r = _reset(db, "make/001", resposta, lang=lang)
        assert r.returncode == codigo
        assert " ".join(r.stdout.split()).startswith(SO_AJUDA[lang])
        with Progress(db) as progress:
            assert progress.viu_ajuda("make/001") == sobra
    assert _reset(db, "make/001", "y\n", lang=lang).stdout.strip() \
        == SEM_HISTORICO[lang]


@pytest.mark.parametrize("antes, dito", [
    ((), b""), (("--ci",), b""), ((), b"ye")])
def test_reset_nao_espera_por_quem_nao_esta(db, antes, dito):
    """An input that stays open and says nothing, as in a CI job, or that stops
    in the middle of a line."""
    import os

    _tenta(db)
    le, escreve = os.pipe()
    try:
        os.write(escreve, dito)
        r = _reset(db, "make/001", le, *antes)
    finally:
        os.close(le)
        os.close(escreve)
    assert r.returncode == 1 and "Não apaguei nada." in r.stdout
    assert _contas(db) == [3, 3, 3]


@pytest.mark.parametrize("cols", [40, 80])
def test_reset_num_terminal(db, tmp_path, cols):
    """Enter, Ctrl-C and Ctrl-D keep them, and `--ci` does not even wait."""
    from terminal24 import ft42

    def corre(resposta, *antes):
        with ft42("--db", db, "--lang", "pt", *antes, "reset", "make/001",
                  home=tmp_path, cols=cols) as s:
            if resposta is not None:
                s.le(lambda vt: vt.linha_do_cursor().endswith("ficar:"))
                visto = " ".join(" ".join(s.vt.linhas()).split())
                assert visto == PERGUNTA["pt", 3], "a word cut in two"
                s.envia(resposta)
            while s.le(lambda vt: False):
                pass
            return s.fecha(), " ".join(s.bruto.split())

    _tenta(db)
    nao = [("\r", ()), ("\x03", ()), ("\x04", ()), (None, ("--ci",))]
    for resposta, antes in nao if cols == 80 else nao[:1]:
        codigo, dito = corre(resposta, *antes)
        assert codigo == 1 and dito.endswith("Não apaguei nada."), dito
    assert _contas(db) == [3, 3, 3]
    assert corre("y\r")[0] == 0
    assert _contas(db) == [3, 0, 3]


def test_shell_com_exercicio_inexistente(db, capsys):
    assert run(db, "shell", "999") == 1
    assert "não encontrei" in capsys.readouterr().out


# ===========================================================================
#  The loop: the global keys
# ===========================================================================


def test_inicio_desenha_e_sai(db, capsys, monkeypatch):
    typing(monkeypatch)
    assert run(db) == 0
    out = capsys.readouterr().out
    assert "O QUE QUERES FAZER" in out
    assert "q sair" in out


def test_enter_no_inicio_abre_o_proximo_exercicio(db, capsys, monkeypatch):
    """N9: the common case does not require a single decision."""
    typing(monkeypatch, "")
    run(db)
    out = capsys.readouterr().out
    assert "001 Onde estou?" in out, "o enter devia abrir o exercício 001"


def test_voltar_regressa_ao_inicio(db, capsys, monkeypatch):
    typing(monkeypatch, "", "b")
    run(db)
    out = capsys.readouterr().out
    # The last screen drawn before quitting is the start again.
    assert out.count("O QUE QUERES FAZER") >= 2


def test_voltar_no_menu_diz_como_se_sai(db, capsys, monkeypatch):
    """It closed ft42, on whoever pressed it once too often."""
    fila = iter(["b", "m", "v", "q"])
    monkeypatch.setattr("builtins.input", lambda _p="": next(fila))
    assert run(db) == 0
    assert next(fila, None) is None, "saiu antes do `q`"
    out = capsys.readouterr().out
    assert out.count("Este é o primeiro ecrã: q sai do ft42.") == 3


def test_inicio_esvazia_a_pilha(db, capsys, monkeypatch):
    typing(monkeypatch, "1", "m")
    run(db)
    out = capsys.readouterr().out
    assert out.count("O QUE QUERES FAZER") >= 2


def test_ajuda_lista_as_teclas_do_ecra(db, capsys, monkeypatch):
    typing(monkeypatch, "2", "?")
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
#  Search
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
#  Tracks and lists
# ===========================================================================


def test_os_trilhos_aparecem_todos(db, capsys, monkeypatch):
    """And they appear **at the start**, without pressing anything.

    Derived from `TRACK_SPECS`: a new track enters the menu by adding a line
    there, and this test covers it without touching here.
    """
    from ft42 import contexto

    typing(monkeypatch)
    run(db)
    out = capsys.readouterr().out
    #: The labels are catalogue keys since the interface started speaking three
    #: languages; what appears on screen is the translation.
    for _, rotulo, _ in contexto.TRACK_SPECS:
        assert texto(rotulo, "pt") in out, rotulo
    for nome in ("Biblioteca", "Projetos", "Progresso"):
        assert nome in out, nome


def test_o_que_falta_aparece_marcado_como_tal(db, capsys, monkeypatch):
    """Hiding what is missing makes the tool look smaller than it is and leaves
    the person not knowing what comes.

    The `PLANNED` list is empty today, so the test injects an entry: what is
    checked is the mechanism, not today's content.
    """
    from ft42.ui import screens

    monkeypatch.setattr(
        screens, "PLANNED", [("futuro", "Futuro", "ainda nada")]
    )
    typing(monkeypatch)
    run(db)
    out = capsys.readouterr().out
    assert "Futuro" in out
    assert "por construir" in out


def test_biblioteca_abre_do_inicio(db, capsys, monkeypatch):
    """The library is one of the start options, like everything else.

    The number was hand-written, and when a fourth track came in this test
    started opening the Python track instead of the library.
    """
    typing(monkeypatch, menu(db, "biblioteca"))
    run(db)
    out = capsys.readouterr().out
    assert "biblioteca" in out
    assert "traduzidas" in out


def test_percurso_lista_os_milestones(db, capsys):
    assert run(db, "path") == 0
    out = capsys.readouterr().out
    assert "milestone 00" in out
    assert "libft" in out
    assert "growing_code" in out
    assert "avaliável" in out


def test_percurso_de_um_projeto_mostra_o_caminho(db, capsys):
    assert run(db, "path", "libft") == 0
    out = capsys.readouterr().out
    assert "Libft" in out
    assert "19.3" in out
    assert "O QUE PRESSUPÕE QUE SAIBAS" in out
    assert "a seguir:" in out


def test_percurso_aceita_a_pasta_do_subject(db, capsys):
    """`py00` is what the person calls the Growing Code."""
    assert run(db, "path", "py00") == 0
    out = capsys.readouterr().out
    assert "Growing Code" in out


def test_percurso_de_um_projeto_que_nao_existe(db, capsys):
    assert run(db, "path", "minishell") == 1
    out = capsys.readouterr().out
    assert "não conheço" in out
    assert "lista os que conheço" in out


def test_o_menu_abre_o_percurso(db, capsys, monkeypatch):
    """The first start option is the path, and it leads to the map."""
    typing(monkeypatch, menu(db, "path"))
    run(db)
    out = capsys.readouterr().out
    assert "menu › percurso" in out
    assert "projetos, do libft ao Agent Smith" in out


def test_do_percurso_entra_se_num_projeto(db, capsys, monkeypatch):
    typing(monkeypatch, menu(db, "path"), "1")
    run(db)
    out = capsys.readouterr().out
    assert "menu › percurso › libft" in out
    assert "O QUE ISTO PRESSUPÕE QUE SAIBAS" in out
    assert "produz" in out


def test_trilho_de_exames_abre(db, capsys, monkeypatch):
    from ft42.core.cpack import load_c_pack

    #: Six ranks and not one list of everything: who comes here comes for one.
    typing(monkeypatch, menu(db, "exame"))
    run(db)
    out = capsys.readouterr().out
    assert "menu › exames" in out
    for rank in {e.id[6:8] for e in load_c_pack()}:
        assert f"Rank {rank}" in out


def test_tecla_l_salta_do_exercicio_para_a_pagina(db, capsys, monkeypatch):
    typing(monkeypatch, "l")
    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "Navegar entre pastas" in out
    assert "conceito: navegar" in out


def test_ler_uma_pagina_pelo_nome(db, capsys, monkeypatch):
    typing(monkeypatch)
    run(db, "read", "pipe")
    out = capsys.readouterr().out
    assert "Ligar comandos com pipes" in out


def test_ler_conceito_inexistente(db, capsys, monkeypatch):
    typing(monkeypatch)
    assert run(db, "read", "telepatia") == 1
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
    typing(monkeypatch, menu(db, "futuro"))
    run(db)
    assert "ainda não existe" in capsys.readouterr().out


def test_os_projetos_sao_alcancaveis_pelo_menu(db, capsys, monkeypatch):
    """The five contracts existed and were only reachable by the command.

    In a tool whose first priority is navigation, a part that only exists if you
    already know it exists does not count.
    """
    typing(monkeypatch, menu(db, "projetos"))
    run(db)
    out = capsys.readouterr().out
    assert "projetos" in out
    assert "CONTRATOS" in out
    # The five different shapes the Common Core projects have.
    for nome in ("Libft", "ft_printf", "push_swap", "get_next_line",
                 "Born2beroot"):
        assert nome in out, nome
    assert "cópia isolada" in out
    assert "auditoria dentro de uma VM" in out
    assert "sem Makefile" in out


def test_o_menu_nao_diz_que_os_projetos_faltam(db, capsys, monkeypatch):
    typing(monkeypatch)
    run(db)
    out = capsys.readouterr().out
    linha = next(l for l in out.splitlines() if "Projetos" in l)
    assert "por construir" not in linha, linha


def test_lista_de_shell_pagina(db, capsys, monkeypatch):
    typing(monkeypatch, menu(db, "shell"), "f")
    run(db)
    out = capsys.readouterr().out
    assert "página 1/" in out
    assert "n próxima" in out


def test_proxima_pagina(db, capsys, monkeypatch):
    typing(monkeypatch, menu(db, "shell"), "f", "n")
    run(db)
    assert "página 2/" in capsys.readouterr().out


def test_filtro_roda(db, capsys, monkeypatch):
    typing(monkeypatch, menu(db, "shell"), "f", "f")
    run(db)
    out = capsys.readouterr().out
    assert "por fazer" in out


def test_um_exercicio_acima_do_nivel_abre_e_avisa(db, capsys, monkeypatch):
    """Choosing an exercise from the list **enters** it, always.

    There was a screen in front, and a screen in front is a door: whoever came
    in to do something else could not. The warning moved inside the exercise.
    """
    typing(monkeypatch, menu(db, "shell"), "f", "n", "n", "1")
    run(db)
    out = capsys.readouterr().out
    assert "aviso" in out
    assert "costuma vir depois de" in out
    assert "ninguém te impede" in out
    #: And the statement is there: it entered the exercise, not a wall.
    assert "Escreve a resposta" in out or "Escreve o ficheiro" in out


# ===========================================================================
#  Solving an exercise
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
    typing(monkeypatch, "h")
    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "pista:" in out
    depois = out.split("pista:")[1][:60]
    assert "pwd" not in depois


def test_pedir_solucao_cedo_e_recusado(db, capsys, monkeypatch):
    typing(monkeypatch, "h", "y")
    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "depois de" in out and "tentativa" in out
    assert "SOLUÇÃO" not in out


def test_solucao_a_terceira_falha(db, capsys, monkeypatch):
    unlock(db, 22)
    typing(
        monkeypatch,
        "", "uniq votos.txt", "",
        "", "sort votos.txt", "",
        "", "cat votos.txt",
        "h", "y",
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
    typing(monkeypatch, "s")
    assert run(db, "shell", "1") == 0


def test_resposta_de_varias_linhas(db, capsys, monkeypatch):
    """Exercises 043 onward need several lines."""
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
            return ""          # enter: starts answering
        if chamadas["n"] == 2:
            raise KeyboardInterrupt  # cancels the answer
        return "q"

    monkeypatch.setattr("builtins.input", fake)
    run(db, "shell", "1")

    from ft42.core.progress import Progress
    with Progress(db) as progress:
        assert progress.stats("shell/001").attempts == 0


# ===========================================================================
#  Concepts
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
#  Writing the answer without changing mode
# ===========================================================================


def test_resposta_de_uma_linha_submete_logo(db, capsys, monkeypatch):
    """Whoever types `pwd` and presses enter expects something to happen.

    The first version required pressing enter first and only then typing, which
    created two invisible modes: in a test traversal, `ls` — a valid answer to
    exercise 002 — was read as an unknown key.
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
    """No shell command has a single letter, so `h` is always a hint."""
    typing(monkeypatch, "h")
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
    from ft42.ui.exercicio import _wants_more

    assert _wants_more("sort f |")
    assert _wants_more("cat > f <<'FIM'")
    assert _wants_more("gcc a.c \\")
    assert _wants_more("if [ -f x ]; then")
    assert not _wants_more("pwd")
    assert not _wants_more("sort votos.txt | uniq")


# ===========================================================================
#  Exercises that are a whole file
# ===========================================================================


def unlock_all_but_exams(db: Path) -> None:
    from ft42.core.progress import Progress

    with Progress(db) as progress:
        for n in range(1, 51):
            progress.record(f"shell/{n:03d}", passed=True, seconds=1)
            progress.record(f"make/{n:03d}", passed=True, seconds=1)


def escreve_no_editor(eid: str, codigo: str) -> Path:
    """The answer to an exam, as whoever saves the file in their editor."""
    from ft42 import respostas, trabalho
    from ft42.core.cpack import load_c_pack

    alvo = respostas.resposta(
        trabalho.usual(), next(e for e in load_c_pack() if e.id == eid))
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(codigo)
    return alvo


STRLEN = ("int\tft_strlen(char *str)\n{\n\tint\ti;\n\n\ti = 0;\n"
          "\twhile (str[i])\n\t\ti++;\n\treturn (i);\n}\n")


def test_exame_no_menu_corrige_o_ficheiro_do_editor(db, capsys, monkeypatch):
    """Opened from the menu, an exam asked for the C program line by line and a
    lone `.`: whoever wanted to hand in a file had nowhere to do it."""
    unlock_all_but_exams(db)
    escreve_no_editor("exame/020-ft_strlen", STRLEN)
    typing(monkeypatch, "")
    run(db, "shell", "exame/020-ft_strlen")
    out = capsys.readouterr().out
    assert "correcto" in out
    assert "17/17" in out


def test_exame_no_menu_prepara_a_pasta_e_diz_onde_escrever(
        db, capsys, monkeypatch):
    from ft42 import trabalho
    from ft42.core.progress import Progress

    #: On opening, before any key: an editor cannot save in a folder that does
    #: not exist, and only says so at the end.
    typing(monkeypatch)
    run(db, "shell", "exame/020-ft_strlen")
    assert "ft_strlen/ft_strlen.c" in capsys.readouterr().out
    assert (trabalho.usual() / "rendu" / "ft_strlen").is_dir()

    typing(monkeypatch, "")
    run(db, "shell", "exame/020-ft_strlen")
    assert "Ainda não há resposta" in capsys.readouterr().out
    assert (trabalho.usual() / "subject" / "subject.txt").is_file()
    assert (trabalho.usual() / "subject" / "main.c").is_file()
    with Progress(db) as progress:
        assert progress.stats("exame/020-ft_strlen").attempts == 0


def test_escrever_num_exame_do_menu_diz_para_onde_vai_a_resposta(
        db, capsys, monkeypatch):
    """What someone really typed there: the path of the file to hand in."""
    typing(monkeypatch, "~/libft/ft_atoi.c")
    run(db, "shell", "exame/020-ft_strlen")
    out = capsys.readouterr().out
    assert "A resposta não se escreve aqui" in out
    assert "uma linha com só" not in out


def test_abrir_um_exame_no_menu_nao_estraga_a_sessao_do_drill(
        db, capsys, monkeypatch):
    """The two share `subject/`: resuming puts back the session's statement."""
    from ft42 import trabalho

    subject = trabalho.usual() / "subject" / "subject.txt"
    #: Nor the exam in progress, which is another file.
    #: The session opens at its exercise; the exam's screen asks for an enter,
    #: to start it and to go back to it.
    for args, ficheiro, passos in (
            (["drill", "--rank", "03"], ".sessao.json", ()),
            (["exam"], ".exame.json", ("",))):
        typing(monkeypatch, *passos)
        run(db, *args)
        guardado = (trabalho.usual() / ficheiro).read_text()
        do_antes = subject.read_text()
        typing(monkeypatch, "")
        run(db, "shell", "exame/020-ft_strlen")
        assert subject.read_text().startswith("ft_strlen")
        typing(monkeypatch, *passos)
        run(db, *args)
        assert (trabalho.usual() / ficheiro).read_text() == guardado
        assert subject.read_text() == do_antes


def test_o_enunciado_do_exame_guarda_as_linhas_dos_exemplos(
        db, capsys, monkeypatch):
    """`$> ./ascii_code "A" | cat -e 65$ $> …` came out on a single line."""
    typing(monkeypatch)
    run(db, "shell", "exame/011-ascii_code")
    linhas = [l.strip() for l in capsys.readouterr().out.splitlines()]
    i = linhas.index('$> ./ascii_code "A" | cat -e')
    assert linhas[i + 1] == "65$"
    assert "Expected files   : ascii_code.c" in linhas


def test_o_erro_do_compilador_aparece(db, capsys, monkeypatch):
    """«Lê o primeiro erro do compilador», and there was no error to read."""
    escreve_no_editor("exame/020-ft_strlen",
                      STRLEN.replace("return (i);", "return (j);"))
    typing(monkeypatch, "")
    run(db, "shell", "exame/020-ft_strlen")
    out = capsys.readouterr().out
    assert "O teu código não compila" in out
    assert "ft_strlen.c:8:" in out and "error:" in out
    assert "ft42-c-" not in out, "a pasta temporária é ruído"


def test_funcao_proibida_num_exame(db, capsys, monkeypatch):
    unlock_all_but_exams(db)
    escreve_no_editor(
        "exame/020-ft_strlen",
        "#include <string.h>\nint\tft_strlen(char *s)\n{\n"
        "\treturn ((int)strlen(s));\n}\n")
    typing(monkeypatch, "")
    run(db, "shell", "exame/020-ft_strlen")
    out = capsys.readouterr().out
    assert "não permitida" in out
    assert "strlen" in out


def test_exame_diz_que_ficheiro_escrever(db, capsys, monkeypatch):
    unlock_all_but_exams(db)
    typing(monkeypatch)
    run(db, "shell", "exame/020-ft_strlen")
    out = capsys.readouterr().out
    assert "/rendu/ft_strlen/ft_strlen.c\n" in out
    assert "carrega enter para corrigir" in " ".join(out.split())


# ===========================================================================
#  Version, content validation and installer
# ===========================================================================


def test_versao(db, capsys):
    from ft42.version import VERSION

    assert main(["--db", str(db), "--no-color", "--version"]) == 0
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
    """It is what a machine runs before trusting a new version."""
    code = main(["--db", str(db), "--no-color", "--ci", "doctor"])
    out = capsys.readouterr().out
    assert "VALIDAÇÃO DO CONTEÚDO" in out
    #: Derived from the tracks: `--ci` validates each pack and writes
    #: `done/total`, and the totals grow with each batch of content.
    from ft42 import app, contexto
    from ft42.ui.screen import Palette
    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        for nome, _, _ in contexto.TRACK_SPECS:
            quantos = len(ctx.track(nome))
            assert f"{quantos}/{quantos}" in out, nome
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


def test_instalador_liga_em_vez_de_copiar():
    """A link to where the repository is, not a copy nor an alias.

    It was an alias in `.bashrc`, and that failed in two ways at once: it does
    not exist in fish (nor in scripts, nor in a Makefile), and it **wins over
    PATH** — when the repository changed folder, the alias ended up pointing at
    a deleted path and the command stopped working with the correct link
    installed. So the installer links, and removes the old alias if it finds it.
    """
    raiz = Path(__file__).resolve().parents[1]
    texto = (raiz / "instalar.sh").read_text()
    assert "ln -s" in texto
    assert "cp -r" not in texto
    assert 'ALIAS=' not in texto, "não voltar a escrever um alias"
    assert "alias ft42=" in texto, "mas tem de o saber apagar"
    assert "fish_add_path" in texto


# ===========================================================================
#  Timed exam session
# ===========================================================================


def test_exame_arranca_na_pasta_com_relogio(db, capsys, monkeypatch, tmp_path):
    """`ft42 exam` opens the exam's screen: enter starts the clock and writes
    the subject to a folder — no typing a C file at a prompt."""
    unlock_all_but_exams(db)
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "exam"))
    pedido = ["--db", str(db), "--no-color", "--no-clear",
              "exam", "--minutes", "180", "--rank", "02"]
    typing(monkeypatch)  # only looking does not start it
    main(pedido)
    assert "⏱" not in capsys.readouterr().out
    assert not (tmp_path / "exam").exists()
    typing(monkeypatch, "")
    main(pedido)
    out = capsys.readouterr().out
    assert "⏱" in out
    assert "enter para corrigir" in " ".join(out.split())
    assert (tmp_path / "exam" / "subject" / "subject.txt").exists()


def test_exame_passa_o_limite_de_tempo_ao_relogio(db, capsys, monkeypatch, tmp_path):
    """`--minutes` sets the exam clock. Running the clock to zero is covered by
    test_exame_ecra."""
    unlock_all_but_exams(db)
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "exam"))
    typing(monkeypatch, "")
    main(["--db", str(db), "--no-color", "--no-clear",
          "exam", "--minutes", "5", "--rank", "02"])
    out = capsys.readouterr().out
    assert "Tens 5 minutos" in out
    assert "faltam 4 min" in out  # a fresh 5-minute clock has 4:59 left


@pytest.mark.parametrize("comando", [["exam"], ["drill", "--exam"]])
@pytest.mark.parametrize("minutos", ["0", "-5"])
def test_minutos_que_nao_sao_uma_duracao(db, capsys, comando, minutos):
    """`0` gave 180 minutes, and `-5` an exam that was over from the start."""
    with pytest.raises(SystemExit) as saida:
        run(db, *comando, "--minutes", minutos)
    assert saida.value.code == 2
    err = capsys.readouterr().err
    assert "--minutes" in err and "pelo menos 1 minuto" in err
    assert "argument" not in err


def test_retomar_um_exame_diz_que_o_tempo_nao_muda(db, capsys, monkeypatch):
    typing(monkeypatch, "")
    run(db, "exam", "--rank", "02", "--minutes", "30")
    assert "A DECORRER" not in capsys.readouterr().out
    typing(monkeypatch, "")
    run(db, "exam", "--rank", "02", "--minutes", "120")
    out = " ".join(capsys.readouterr().out.split())
    assert "JÁ TENS UM EXAME A DECORRER" in out and "Faltam 29 min" in out
    #: The minutes asked for are for another one, and enter goes back to this.
    assert "começar outro, de 120 minutos" in out
    assert "nível 1/4 · faltam 29 min" in out and "1h59" not in out

    #: And the way out that the screen gives does work.
    assert "finish termina-o" in out
    typing(monkeypatch, "finish", "y", "")
    run(db, "exam", "--rank", "02", "--minutes", "120")
    assert "nível 1/4 · faltam 1h59" in capsys.readouterr().out


def test_rank_inexistente_lista_os_que_ha(db, capsys):
    assert main(["--db", str(db), "--no-color", "exam", "--rank", "99"]) == 1
    out = capsys.readouterr().out
    assert "não há exercícios do rank 99" in out
    assert "disponíveis" in out


def test_exame_entra_mesmo_acima_do_nivel(db, capsys, monkeypatch, tmp_path):
    """Nothing is locked: the exam starts even with no progress at all."""
    monkeypatch.setenv("FT42_WORK", str(tmp_path / "exam"))
    typing(monkeypatch, "")
    assert main(["--db", str(db), "--no-color", "--no-clear",
                 "exam", "--rank", "02"]) == 0
    assert (tmp_path / "exam" / "subject" / "subject.txt").exists()


def test_sem_cronometro_nao_ha_relogio(db, capsys, monkeypatch):
    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear"])
    assert "⏱" not in capsys.readouterr().out


def test_o_relogio_conta_para_baixo(tmp_path):
    """There is one clock, and it is the exam's."""
    from ft42 import app
    from ft42.prova import Prova
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False),
                     width=80, lang="pt") as ctx:
        ctx.pasta = tmp_path / "exam"
        assert ctx.prova is None and "⏱" not in ctx.status()
        Prova.comeca(ctx, ctx.pasta, "02", 125)
        assert 124 * 60 < ctx.prova.restam <= 125 * 60
        assert "nível 1/4 · faltam 2h04 · acaba às " in ctx.status()
        Prova.comeca(ctx, ctx.pasta, "02", 0)
        assert ctx.prova is None and "⏱" not in ctx.status()


def test_o_trilho_aceita_um_prefixo_de_rank(tmp_path):
    """`exame/02` gives only the rank 02 ones, which is what the timed session uses."""
    from ft42 import app
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        todos = ctx.track("exame")
        rank02 = ctx.track("exame/02")
        assert len(rank02) < len(todos)
        assert all(e.id.startswith("exame/02") for e in rank02)


# ===========================================================================
#  `ft42 read` has to be tolerant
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
        # The `ponteiro` concept's name is literally "ponteiros". Without the
        # pass by exact name, this gave three candidates -- and this project's
        # README gave `ft42 read ponteiros` as an example.
        ("ponteiros", "ponteiro"),
        ("  ponteiro  ", "ponteiro"),
        ("PONTEIRO", "ponteiro"),
        ("aritmetica", "aritmetica-ponteiros"),
        ("aritmética", "aritmetica-ponteiros"),
        ("ponteiros para ponteiros", "ponteiro-ponteiro"),
        ("malloc", "malloc"),
        # The page **about** a subject wins over those that mention it: since
        # the Python track brought "Python: condições e ciclos", `ler ciclos`
        # had two candidates and resolved none.
        ("ciclos", "ciclo"),
        ("condicoes", "condicao"),
        ("strings", "string"),
        ("tipos", "tipos"),
        ("makefile", "makefile"),
        ("phony", "make-phony"),
        # The spelling of before 1990, which the names no longer have.
        ("excepções", "python-excecoes"),
    ],
)
def test_ler_resolve(db, pedido, esperado):
    alvo, varias = _resolver(db, pedido)
    assert alvo == esperado, f"{pedido!r} deu {alvo!r} (ou {varias})"


def test_a_escrita_antiga_propoe_as_mesmas_paginas(db):
    antiga, nova = (_resolver(db, p) for p in ("objectos", "objetos"))
    assert antiga == nova and len(nova[1]) > 1


@pytest.mark.parametrize("pedido", ["dict", "opt", "oct", "acting", "intact"])
def test_o_palpite_da_escrita_nao_inventa_um_conceito(db, pedido):
    """`dict` without its `c` is in the middle of "editor", and `declare` would
    write down as known what nobody asked for."""
    from ft42 import app
    from ft42.cli import resolver_conceito_qualquer
    from ft42.ui.screen import Palette

    assert _resolver(db, pedido) == (None, [])
    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        assert resolver_conceito_qualquer(ctx, pedido) is None
        assert resolver_conceito_qualquer(ctx, "arquitectura") == "arquitetura"


@pytest.mark.parametrize("pedido", ["object", "project"])
def test_o_que_da_para_varios_nao_passa_ao_palpite(db, pedido):
    """In English they are in many names; the guess found one, in Portuguese,
    and `declare` wrote down all that leads to it."""
    from ft42 import app
    from ft42.cli import resolver_conceito_qualquer
    from ft42.ui.screen import Palette

    with app.Context(db, palette=Palette(enabled=False), lang="en") as ctx:
        assert resolver_conceito_qualquer(ctx, pedido) is None


def test_ler_ambiguo_mostra_as_opcoes(db, capsys):
    """`make` maps to ten pages. Showing the list is the right answer; refusing
    without saying anything is not."""
    alvo, varias = _resolver(db, "make")
    assert alvo is None
    assert len(varias) > 5

    assert main(["--db", str(db), "--no-color", "read", "make"]) == 1
    out = capsys.readouterr().out
    assert "dá para várias páginas" in out
    assert "ft42 read makefile" in out


def test_ler_inexistente_aponta_para_o_indice(db, capsys):
    assert main(["--db", str(db), "--no-color", "read", "xyzzy"]) == 1
    out = capsys.readouterr().out
    assert "não encontrei" in out
    assert "índice" in out


# ===========================================================================
#  «only shell shows up» — the start is a menu of choices
# ===========================================================================


def test_o_inicio_oferece_todos_os_caminhos_desde_a_primeira_vez(
    db, capsys, monkeypatch
):
    """On an **empty** database, the start shows everything there is to do.

    The first version opened with «next» and **one** exercise: always the first
    unlocked one of the lowest level, which is shell. Whoever opened the tool
    saw shell and nothing else — and that was exactly the question.

    The patch of the time added a «you can also start» block below the
    exercise. It was still wrong at the root: the start decided, and the
    choices were the footnote. Now it is the other way round.
    """
    from ft42 import contexto

    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "O QUE QUERES FAZER" in out
    #: The labels are catalogue keys since the interface started speaking three
    #: languages; what appears on screen is the translation.
    for _, rotulo, _ in contexto.TRACK_SPECS:
        assert texto(rotulo, "pt") in out, rotulo
    for nome in ("Biblioteca", "Projetos"):
        assert nome in out, nome
    #: The guided path still exists — as **one** of the options.
    assert "continuar onde ficaste" in out


def test_o_enter_continua_de_onde_se_ficou(db, capsys, monkeypatch):
    """The enter line follows the progress instead of being the whole screen."""
    from ft42.core.progress import Progress

    with Progress(db) as progresso:
        for n in range(1, 4):
            progresso.record(f"shell/{n:03d}", passed=True, seconds=1)

    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "shell/004" in out


def test_o_menu_nao_muda_de_forma_com_o_progresso(db, capsys, monkeypatch):
    """With shell and Makefile fully done, the paths are the same.

    What changes are the counts. A menu that reorganizes with the progress
    forces relearning the navigation at every step, and navigation is the
    number one priority.
    """
    from ft42 import app, contexto
    from ft42.core.progress import Progress
    from ft42.ui.screen import Palette

    #: The two full tracks, derived from the content: a hand-written
    #: `range(1, 51)` solved 50 of 200 and the menu showed `50/200`.
    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        feitos = [e.id for e in ctx.track("shell") + ctx.track("make")]
        quantos = len(ctx.track("shell"))
    with Progress(db) as progresso:
        for ident in feitos:
            progresso.record(ident, passed=True, seconds=1)

    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    #: The labels are catalogue keys since the interface started speaking three
    #: languages; what appears on screen is the translation.
    for _, rotulo, _ in contexto.TRACK_SPECS:
        assert texto(rotulo, "pt") in out, rotulo
    #: And the counts show the whole track done.
    assert f"{quantos}/{quantos}" in out


def test_o_exame_no_menu_abre_o_ecra_do_exame(db, capsys, monkeypatch):
    """No command to copy to another terminal; and looking starts no clock."""
    typing(monkeypatch, menu(db, "exame"), "2", "2")
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "menu › exames › rank 02" in out
    assert "menu › rank 02 › exame" not in out
    assert "menu › exames › rank 02 › exame" in out
    assert "enter começar o exame" in out and "ft42 exam" not in out
    assert "⏱" not in out, "the clock starts with the enter on this screen"


def test_escolher_o_rank_no_menu_da_o_exame(db, capsys, monkeypatch):
    """And only in 02 and 03, the ones with an exam."""
    from ft42.core import ranks

    #: Derived from the table, so that it cannot test another rank without
    #: anyone noticing.
    for n, rank in enumerate(ranks.RANKS, 1):
        typing(monkeypatch, menu(db, "exame"), str(n), "2")
        main(["--db", str(db), "--no-color", "--no-clear"])
        out = capsys.readouterr().out
        #: Rank 01 has no exam, and opens the themes of C.
        onde = "c" if rank.numero == "01" else f"rank {rank.numero}"
        assert f"menu › exames › {onde}\n" in out
        assert ("enter começar o exame" in out) == (
            rank.numero in ("02", "03")), rank.numero
        assert "⏱" not in out


def test_um_numero_num_ecra_sem_lista_nao_rebenta(db, capsys, monkeypatch):
    """The projects screen returned `None` instead of a step, and the loop does
    `step.message` next: typing a number there crashed the tool."""
    typing(monkeypatch, menu(db, "projetos"), "1")
    assert main(["--db", str(db), "--no-color", "--no-clear"]) == 0


def test_o_python_nao_e_oferecido_antes_do_c(db, capsys, monkeypatch):
    """An exercise marked «level 4 advanced» offered to someone at level 0 is
    incoherent, and that is what happened: the start screen proposed
    `python/001` right after the first three shell exercises.

    Python only starts at milestone 2, after C.
    """
    from ft42.core.progress import Progress

    with Progress(db) as progresso:
        for n in range(1, 4):
            progresso.record(f"shell/{n:03d}", passed=True, seconds=1)

    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear"])
    assert "python/001" not in capsys.readouterr().out


# ===========================================================================
#  Freedom: the ladder guides, it does not imprison
# ===========================================================================


def test_qualquer_exercicio_abre_a_primeira_vez(db, capsys, monkeypatch):
    """Nothing is locked to begin with.

    `ft42 shell make/030` on an empty database opened a locked screen, and
    whoever came in to do that could not. Now it opens the exercise and warns.
    """
    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear", "shell", "make/030"])
    out = capsys.readouterr().out
    assert "A regra de padrão" in out, "o enunciado tem de estar lá"
    assert "aviso" in out, "e o aviso também"
    assert "ninguém te impede" in out


def test_k_declara_de_dentro_do_exercicio(db, monkeypatch, capsys):
    """The key survived the wall: it no longer unlocks anything (nothing is
    locked), it adjusts the ladder and removes the warning."""
    from ft42 import app
    from ft42.ui.screen import Palette

    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        assert not ctx.learner.can_do("make/030")

    typing(monkeypatch, "k", "n")
    main(["--db", str(db), "--no-color", "--no-clear", "shell", "make/030"])
    assert "Marcar como já sabido:" in capsys.readouterr().out
    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        assert not ctx.progress.declarations(), "marcou sem um sim"

    typing(monkeypatch, "k", "y")
    main(["--db", str(db), "--no-color", "--no-clear", "shell", "make/030"])
    out = capsys.readouterr().out
    assert "Marcado como sabido." in out
    assert "conquistado" in out
    #: The command is longer than a line, and breaks at one of its spaces.
    assert "ft42 declare --forget " in " ".join(out.split())

    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        assert ctx.learner.can_do("make/030")
        assert ctx.progress.declarations()


def test_as_declaracoes_sobrevivem_ao_fechar(tmp_path):
    """The engine always knew how to declare concepts; **nothing saved it**, so
    the declaration was lost on exit."""
    from ft42.core.progress import Progress

    base = tmp_path / "p.db"
    with Progress(base) as progresso:
        assert progresso.declare("makefile", "ponteiro") == 2
        assert progresso.declare("makefile") == 0, "não conta duas vezes"
    with Progress(base) as progresso:
        assert progresso.declarations() == {"makefile", "ponteiro"}
        assert progresso.forget("makefile") == 1
    with Progress(base) as progresso:
        assert progresso.declarations() == {"ponteiro"}
        assert progresso.forget_all() == 1
        assert progresso.declarations() == set()


def test_declarar_sem_argumentos_explica(db, capsys):
    assert main(["--db", str(db), "--no-color", "declare"]) == 0
    out = capsys.readouterr().out
    assert "Não declaraste nada" in out
    assert "ft42 declare --level 2" in out
    assert "não é batota" in out


def test_declarar_um_conceito_arrasta_os_prerequisitos(db, capsys):
    """Whoever says they know pointers knows variables, and forcing them to
    declare both things is bureaucracy."""
    from ft42 import app
    from ft42.ui.screen import Palette

    assert main(["--db", str(db), "--no-color", "declare", "makefile"]) == 0
    out = capsys.readouterr().out
    assert "conceitos declarados" in out
    assert "ao teu alcance" in out

    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        declaradas = ctx.progress.declarations()
        assert "makefile" in declaradas
        assert len(declaradas) > 1, "não arrastou os pré-requisitos"


def test_declarar_um_nivel(db, capsys):
    from ft42 import app
    from ft42.core.curriculum import Level
    from ft42.ui.screen import Palette

    assert main(["--db", str(db), "--no-color", "declare", "--level", "2"]) == 0
    capsys.readouterr()
    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        declaradas = ctx.progress.declarations()
        for conceito in ctx.curriculum.concepts.values():
            if conceito.level <= Level.BASE:
                assert conceito.id in declaradas, conceito.id


def test_declarar_um_nivel_que_nao_existe(db, capsys):
    assert main(["--db", str(db), "--no-color", "declare", "--level", "9"]) == 1
    assert "não existe" in capsys.readouterr().out


def test_declarar_um_conceito_que_nao_existe(db, capsys):
    assert main(["--db", str(db), "--no-color", "declare", "xyzzy"]) == 1
    out = capsys.readouterr().out
    assert "não reconheço o conceito" in out
    assert "ft42 progress" in out


def test_esquecer_uma_declaracao(db, capsys):
    main(["--db", str(db), "--no-color", "declare", "makefile"])
    capsys.readouterr()
    assert main(["--db", str(db), "--no-color", "declare",
                 "--forget", "makefile"]) == 0
    assert "já não estão declarados" in capsys.readouterr().out


def test_esquecer_um_conceito_que_ja_nao_existe(db, capsys):
    """It is saved, and it is not in the ladder any more: it could only be
    forgotten with all the others. And only that one goes: `ponteir` is
    also a part of the name of another concept."""
    from ft42.core.progress import Progress
    with Progress(db) as progresso:
        progresso.declare("telepatia", "ponteir", "ponteiro", "malloc")
    comando = ["--db", str(db), "--no-color", "declare"]
    assert main([*comando, "--forget", "telepatia"]) == 0
    assert "1 de 1" in capsys.readouterr().out
    assert main([*comando, "--forget", "Ponteir"]) == 0
    with Progress(db) as progresso:
        assert progresso.declarations() == {"ponteiro", "malloc"}
    #: Not saved any more, it is a name like any other that does not exist.
    assert main([*comando, "--forget", "telepatia"]) == 1
    assert main([*comando, "telepatia"]) == 1


def test_esquecer_tudo(db, capsys):
    main(["--db", str(db), "--no-color", "declare", "--level", "2"])
    capsys.readouterr()
    assert main(["--db", str(db), "--no-color", "declare",
                 "--forget", "--all"]) == 0
    assert "apagada" in capsys.readouterr().out

    from ft42.core.progress import Progress
    with Progress(db) as progresso:
        assert progresso.declarations() == set()


def test_declarar_por_nome_e_nao_so_por_id(db, capsys):
    """`ft42 declare "regras de padrão"` has to work like the id."""
    from ft42 import app
    from ft42.cli import resolver_conceito_qualquer
    from ft42.ui.screen import Palette

    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        assert resolver_conceito_qualquer(ctx, "make-padrao") == "make-padrao"
        #: And a concept **without** a library page too: declaring what you know
        #: does not depend on there being written theory.
        sem_pagina = next(
            c for c in ctx.curriculum.concepts
            if not ctx.library.has(c)
        )
        assert resolver_conceito_qualquer(ctx, sem_pagina) == sem_pagina


def test_a_biblioteca_e_sempre_livre(db, capsys, monkeypatch):
    """The 138 pages are always open — reading never depends on progress."""
    typing(monkeypatch)
    assert main(["--db", str(db), "--no-color", "--no-clear",
                 "read", "python-testes"]) == 0
    out = capsys.readouterr().out
    assert "Python: testes automáticos" in out
    assert "\U0001F512" not in out


def test_a_lingua_muda_no_menu_e_a_biblioteca_diz_onde(
        db, capsys, monkeypatch, lingua_ja_escolhida):
    """It was changed by a letter of the library, which is now the library's
    own. Whoever presses it there is told where the language is."""
    typing(monkeypatch, menu(db, "biblioteca"), "l")
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "l língua" not in out
    assert "A língua muda-se no menu (m), em Definições." in " ".join(out.split())
    assert lingua_ja_escolhida.read_text().strip() == "pt"
    typing(monkeypatch, menu(db, "definicoes"), "1", "2")
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    #: The confirmation already comes in the new language: the key changes the
    #: whole interface, not just the library, since the messages are in three languages.
    assert "Library in English" in out
    #: And it stays saved, like the `ft42 language` command.
    assert lingua_ja_escolhida.read_text().strip() == "en"


# ===========================================================================
#  The first question is the language
# ===========================================================================


def test_a_primeira_coisa_que_aparece_e_a_escolha_da_lingua(
    db, capsys, monkeypatch, tmp_path
):
    """The library exists in three languages and the choice was hidden."""
    from ft42 import contexto

    monkeypatch.setattr(contexto, "CONFIG", tmp_path / "nunca-escolhida")
    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "CHOOSE YOUR LANGUAGE" in out, "o rótulo é nas três línguas"
    for nome in ("português", "English", "français"):
        assert nome in out, nome
    assert "O QUE QUERES FAZER" not in out, "o menu vem depois"


def test_escolher_a_lingua_leva_ao_menu_e_fica_guardada(
    db, capsys, monkeypatch, tmp_path
):
    from ft42 import contexto

    config = tmp_path / "nunca-escolhida"
    monkeypatch.setattr(contexto, "CONFIG", config)
    typing(monkeypatch, "2")
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "English" in out
    #: And the menu comes **in English**. The language choice counted only for
    #: the library; now it counts for the interface, and that is what is checked here.
    assert texto("menu.titulo", "en").upper() in out
    assert "O QUE QUERES FAZER" not in out.split("English")[-1]
    assert config.read_text().strip() == "en"


def test_sem_escolher_a_interface_fica_em_ingles(
    db, capsys, monkeypatch, tmp_path
):
    """Enter on the first screen, without choosing: the menu comes in English,
    which is the default language. And the language screen already speaks English before the choice."""
    from ft42 import contexto

    monkeypatch.setattr(contexto, "CONFIG", tmp_path / "nunca-escolhida")
    typing(monkeypatch, "")
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert texto("lingua.nota", "en").split("**")[0] in out
    assert texto("menu.titulo", "en").upper() in out
    assert "O QUE QUERES FAZER" not in out


def test_o_inicio_nao_volta_a_escolha_da_lingua(
    db, capsys, monkeypatch, tmp_path
):
    """After choosing, the choice is **swapped** for the menu instead of staying
    beneath it: otherwise `m` came back here forever."""
    from ft42 import contexto

    monkeypatch.setattr(contexto, "CONFIG", tmp_path / "nunca-escolhida")
    typing(monkeypatch, "1", "m")
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert out.count("CHOOSE YOUR LANGUAGE") == 1
    assert out.count("O QUE QUERES FAZER") >= 2


def test_quem_ja_escolheu_cai_direito_no_menu(db, capsys, monkeypatch):
    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "O QUE QUERES FAZER" in out
    assert "CHOOSE YOUR LANGUAGE" not in out


def test_lang_na_linha_de_comandos_nao_pergunta(
    db, capsys, monkeypatch, tmp_path
):
    from ft42 import contexto

    monkeypatch.setattr(contexto, "CONFIG", tmp_path / "nunca-escolhida")
    typing(monkeypatch)
    main(["--db", str(db), "--no-color", "--no-clear", "--lang", "fr"])
    out = capsys.readouterr().out
    assert "CHOOSE YOUR LANGUAGE" not in out
    assert texto("menu.titulo", "fr").upper() in out


def test_a_lingua_muda_tambem_pelo_menu(db, capsys, monkeypatch,
                                        lingua_ja_escolhida):
    typing(monkeypatch, menu(db, "definicoes"), "1", "3", "b")
    main(["--db", str(db), "--no-color", "--no-clear"])
    out = capsys.readouterr().out
    assert "français" in out
    assert lingua_ja_escolhida.read_text().strip() == "fr"
    #: And going back is the menu, instead of staying on the choice — the first
    #: in Portuguese, the second already in French.
    assert "O QUE QUERES FAZER" in out
    assert texto("menu.titulo", "fr").upper() in out


# ===========================================================================
#  Getting it right moves to the next
# ===========================================================================


def test_acertar_abre_o_exercicio_seguinte(db, capsys, monkeypatch):
    """Before, a right answer showed «✔ correcto» and stayed there: to continue
    you had to go back to the list and choose the next one."""
    typing(monkeypatch, "", "pwd", "")
    run(db, "shell", "1")
    out = capsys.readouterr().out
    assert "correcto" in out
    #: And the next screen is 002, with its statement.
    assert "002 O que está aqui dentro?" in out
    assert "lista o conteúdo da pasta" in out


def test_a_explicacao_aparece_a_quem_acerta(db, capsys, monkeypatch):
    """The text that teaches the concept only appeared to those who failed three
    times. Whoever got it right the first time never read it."""
    typing(monkeypatch, "", "pwd", "")
    run(db, "shell", "1")
    #: The message wraps at the terminal width, so it is compared with
    #: normalized spaces — otherwise the test ties itself to the width.
    junto = " ".join(capsys.readouterr().out.split())
    assert "print working directory" in junto


def test_o_avanco_nao_empilha_ecras(db, capsys, monkeypatch):
    """Thirty exercises in a row should not leave thirty screens behind: the
    advance is a `replace`, so `v` returns to the list and not to the solved one."""
    from ft42.ui import exercicio, nav, screens
    from ft42 import app
    from ft42.ui.screen import Palette

    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        stack = nav.Stack(screens.Home())
        stack.push(screens.Track("shell", "Shell"))
        stack.push(exercicio.Exercise(ctx.track("shell")[0]))
        fundo = stack.depth
        passo = nav.replace(exercicio.Exercise(ctx.track("shell")[1]))
        stack.apply(passo)
        assert stack.depth == fundo, "o replace não pode crescer a pilha"
        assert stack.current.crumb.startswith("002")
        stack.pop()
        assert stack.current.crumb == "shell"


def test_o_seguinte_fica_no_mesmo_trilho(tmp_path):
    """And, in the exams, in the same rank: a timed rank 02 session should not
    throw the person into rank 05 midway."""
    from ft42 import app
    from ft42.ui.screen import Palette

    with app.Context(tmp_path / "p.db", palette=Palette(enabled=False)) as ctx:
        seguinte = ctx.next_after(ctx.track("shell")[0])
        assert seguinte.id == "shell/002"

        primeiro_make = ctx.track("make")[0]
        assert ctx.next_after(primeiro_make).id.startswith("make/")

        rank02 = ctx.track("exame/02")
        assert ctx.next_after(rank02[0]).id.startswith("exame/02")


def test_o_seguinte_da_a_volta_quando_falta_um_atras(tmp_path):
    """Whoever skips 003 and solves 004 should not be sent back on every
    success — but should also not be left without 003 when the track ends."""
    from ft42 import app
    from ft42.core.progress import Progress
    from ft42.ui.screen import Palette

    db = tmp_path / "p.db"
    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        trilho = [e.id for e in ctx.track("shell")]
    with Progress(db) as progresso:
        #: Everything solved except 003.
        for ident in trilho:
            if ident != "shell/003":
                progresso.record(ident, passed=True, seconds=1)

    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        ultimo = ctx.by_id[trilho[-1]]
        assert ctx.next_after(ultimo).id == "shell/003"


def test_resolver_o_ultimo_nao_rebenta(tmp_path, capsys, monkeypatch):
    """With everything solved, the advance has nowhere to go."""
    from ft42 import app
    from ft42.core.progress import Progress
    from ft42.ui.screen import Palette

    db = tmp_path / "p.db"
    with Progress(db) as progresso:
        for exercicio in ("shell", "make", "exame", "python"):
            pass
    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        todos = [e.id for e in ctx.exercises]
    with Progress(db) as progresso:
        for ident in todos:
            progresso.record(ident, passed=True, seconds=1)

    with app.Context(db, palette=Palette(enabled=False)) as ctx:
        assert ctx.next_after(ctx.track("shell")[0]) is None
