"""What comes next: one rule, and every door gives its answer.

With 40 solved, the menu said shell/031, `ft42 next` an exam exercise in C, and
each project something else. Here some learners go through every door, and the
same list has to give the same answer.
"""

from __future__ import annotations

import ast
import re
import time

import pytest
from terminal24 import desenha
from test_codigo import _python
from test_percurso_ecras import LINGUAS, abre_ctx, casa  # noqa: F401
from test_prova import relogio  # noqa: F401

from ft42 import cli, prova, rendu, respostas
from ft42.core import ordem, ranks
from ft42.core.a_seguir import Troco, a_seguir, por_ordem
from ft42.core.ordem import OrdemError
from ft42.core.trilhos import PACKS, TRILHOS
from ft42.ui import exercicio, keys, screens, temas
from ft42.ui.caminho import Percurso, ProjetoCaminho

# ---------------------------------------------------------------------------
#  The rule
# ---------------------------------------------------------------------------

PARTE, TRILHO = Troco("cde"), ("a", "b", "c", "d", "e", "f", "g")


@pytest.mark.parametrize("depois, feito, regras, vem", [
    ("", "", {}, "cdeabfg"),
    #: Solved: forward in the narrowest, then its start, then the wider one
    #: from the start.
    ("d", "d", {}, "ecabfg"),
    ("e", "cde", {}, "abfg"),
    #: Skipped: the whole list goes on from it, and the stretch does not count.
    ("d", "", {}, "efgabc"),
    ("d", "ce", {}, "fgab"),
    #: One that is in the wider list only.
    ("f", "f", {}, "cdegab"),
    ("f", "", {}, "gabcde"),
    ("z", "", {}, "cdeabfg"),
    ("", "", {"nunca": {"c", ""}}, "deabfg"),
    ("d", "d", {"evita": {"e"}}, "cabfge"),
    ("d", "d", {"repete": {"e": "d", "c": "a"}}, "cabfge"),
    ("", "abcfg", {"repete": {"d": "a", "e": "b"}}, "de"),
    ("", "abcdefg", {}, ""),
])
def test_a_regra(depois, feito, regras, vem):
    listas = [(), PARTE, TRILHO]
    ids = por_ordem(listas, depois, feito=set(feito), **regras)
    assert "".join(ids) == vem
    assert a_seguir(listas, depois, feito=set(feito), **regras) == (
        ids[0] if ids else None)


def test_o_que_repete_vem_no_fim_da_sua_lista():
    """A project ends with everything solved, and not after the whole track."""
    regras = {"feito": {"a"}, "repete": {"b": "a"}}
    assert por_ordem(["abc", "abcde"], "a", **regras) == list("cbde")
    assert por_ordem([Troco("abc"), "abcde"], "a", **regras) == list("cdeb")


@pytest.mark.parametrize("por_fazer", ["cef", "bcef", "ef", "abcdef"])
def test_saltar_da_a_volta_com_repetidos(por_fazer):
    """With one that repeats nothing and some that do, it went back and forth
    between the first of each."""
    regras = {"feito": set("abcdefgh") - set(por_fazer),
              "repete": {"b": "a", "e": "g", "f": "h"}}
    aqui, vistos = por_fazer[0], []
    for _ in por_fazer:
        vistos.append(aqui)
        aqui = a_seguir([Troco("abc"), tuple("abcdefgh")], aqui, **regras)
    assert sorted(vistos) == list(por_fazer) and aqui == por_fazer[0]


@pytest.mark.parametrize("feito", ["bdf", "f", ""])
def test_saltar_da_a_volta_a_tudo(feito):
    """With one or more left in each theme, skipping went round and round in
    the first ones."""
    partes = [Troco("ab"), Troco("cd"), Troco("ef")]
    por_fazer = [i for i in "abcdef" if i not in feito]
    aqui, vistos = "a", []
    for _ in por_fazer:
        vistos.append(aqui)
        parte = next(p for p in partes if aqui in p)
        aqui = a_seguir([parte, "abcdef"], aqui, feito=set(feito))
    assert vistos == por_fazer and aqui == "a"


def test_nada_mais_escolhe_o_primeiro_por_resolver():
    """Whoever adds a list asks `Context.propoe`, and does not go looking for
    the first one that is not solved."""
    def por_resolver(no) -> bool:
        if isinstance(no, ast.UnaryOp) and isinstance(no.op, ast.Not):
            alvo = no.operand
        elif isinstance(no, ast.Compare) and isinstance(no.ops[0], ast.NotIn):
            alvo = no.comparators[0]
        else:
            return False
        return bool(re.search(r"solved|resolvid|\bfeitos?\b", ast.unparse(alvo)))

    def escolhe_um(no) -> bool:
        if isinstance(no, ast.Call):
            return ast.unparse(no.func) in ("next", "min", "random.choice")
        if isinstance(no, ast.Subscript):
            return ast.unparse(no.slice) == "0"
        return isinstance(no, ast.For) and any(
            isinstance(n, (ast.Return, ast.Break)) for n in ast.walk(no))

    def passa_a_frente(no) -> bool:
        """`if solved: continue` says the same as `if not solved:`."""
        return isinstance(no, ast.If) and isinstance(no.body[0], ast.Continue) \
            and bool(re.search(r"solved|resolvid|\bfeitos?\b",
                               ast.unparse(no.test)))

    escolhem = {
        f"{ficheiro.as_posix()} {no.name}"
        for ficheiro, arvore in _python() if ficheiro.parts[0] != "packs"
        for no in ast.walk(arvore) if isinstance(no, ast.FunctionDef)
        and any(por_resolver(n) or passa_a_frente(n) for n in ast.walk(no))
        and any(map(escolhe_um, ast.walk(no)))}
    assert escolhem == {
        #: The rule.
        "core/a_seguir.py por_ordem",
        #: Weak points and at random: they answer something else.
        "sessao.py _escolhe",
    }


# ---------------------------------------------------------------------------
#  Learners against doors
# ---------------------------------------------------------------------------

ENTER = keys.Act.DEFAULT


def menu(ctx, *_):
    return screens.Home().on_key(ctx, ENTER).screen.exercise.id


def comando(ctx, *_, capsys):
    capsys.readouterr()
    assert cli.cmd_next(ctx) == 0
    return re.search(r"^   (\S+/\S+)  ", capsys.readouterr().out, re.M)[1]


def os_temas(ctx, lista, _):
    return temas.Temas(lista, "x").on_key(ctx, ENTER).screen.exercise.id


def lista_completa(ctx, lista, _):
    return screens.Track(lista, "x").on_key(ctx, ENTER).screen.exercise.id


def acertar(ctx, _, ultimo):
    return ctx.next_after(ctx.by_id[ultimo]).id


def drill(ctx, lista, ultimo):
    trilho, _, rank = lista.partition("/")
    conjunto = rendu._conjunto(ctx, trilho, rank)
    return rendu.proximo(ctx, respostas.Sessao(ctx.pasta), conjunto,
                         ctx.by_id[ultimo] if ultimo else None).id


def faz(ctx, ids, ultimo=""):
    for eid in ids:
        ctx.progress.record(eid, passed=True)
    ctx.reload_learner()
    if ultimo:
        #: What was opened last, whether or not it has a file.
        ctx.saltou = time.time(), ultimo


#: Each leaves the learner at a point of the list, and says the one that was
#: opened last and the one that comes.
def quarenta(ctx, ids):
    faz(ctx, ids[:40], ids[39])
    return ids[39], ids[40]


def tudo_menos_um(ctx, ids):
    faz(ctx, [i for i in ids if i != ids[10]], ids[-1])
    return ids[-1], ids[10]


def um_saltado(ctx, ids):
    faz(ctx, ids[:3])
    seguinte = ctx.next_after(ctx.by_id[ids[3]]).id
    ctx.saltou = time.time(), seguinte
    return ids[3], seguinte


def um_por_avaliar(ctx, ids):
    faz(ctx, ids[:3], ids[3])
    ctx.por_avaliar.add(ids[3])
    return ids[3], ids[4]


@pytest.mark.parametrize("lista", ["shell", "make", "exame/01", "python"])
@pytest.mark.parametrize("aluno", [quarenta, tudo_menos_um, um_saltado,
                                   um_por_avaliar])
def test_todas_as_portas_dizem_o_mesmo(abre_ctx, capsys,  # noqa: F811
                                       aluno, lista):
    ctx = abre_ctx()
    ids = [e.id for e in ctx.track(lista)]
    ultimo, vem = aluno(ctx, ids)
    portas = {
        "menu": menu(ctx), "next": comando(ctx, capsys=capsys),
        "temas": os_temas(ctx, lista, ultimo),
        "lista": lista_completa(ctx, lista, ultimo),
        "acertar": acertar(ctx, lista, ultimo),
    }
    if lista != "shell":  # the drill has only what is answered in a file
        portas["drill"] = drill(ctx, lista, ultimo)
    assert portas == dict.fromkeys(portas, vem)


def test_quem_comeca_do_zero(abre_ctx, capsys):  # noqa: F811
    ctx = abre_ctx()
    assert menu(ctx) == comando(ctx, capsys=capsys) == "shell/001"
    for lista in ("shell", "make", "exame/01", "python"):
        primeiro = ctx.track(lista)[0].id
        assert os_temas(ctx, lista, "") == primeiro
        assert lista_completa(ctx, lista, "") == primeiro
        assert lista == "shell" or drill(ctx, lista, "") == primeiro


def test_com_um_exame_a_meio(abre_ctx, relogio, capsys):  # noqa: F811
    """Where one goes on is the exam; and no list proposes what is in it."""
    ctx = abre_ctx()
    prova.Prova.comeca(ctx, ctx.pasta, "02", 180)
    no_exame = ctx.no_exame()
    assert no_exame and menu(ctx) == comando(ctx, capsys=capsys) == no_exame
    assert [e.id for e in ctx.proximos()] == [no_exame]
    ids = [e.id for e in ctx.track("exame/02") if e.id != no_exame]
    assert lista_completa(ctx, "exame/02", "") == ids[0] \
        == drill(ctx, "exame/02", "")
    faz(ctx, ids[1:], ids[-1])
    assert acertar(ctx, "", ids[-1]) == ids[0] \
        == lista_completa(ctx, "exame/02", "") \
        == drill(ctx, "exame/02", ids[-1])


@pytest.mark.parametrize("projeto", ["libft", "a_maze_ing", "growing_code"])
def test_as_portas_de_um_projeto(abre_ctx, capsys, projeto):  # noqa: F811
    """Its page, `ft42 path`, and a right answer inside it; what its themes
    start with comes before what goes deeper."""
    ctx = abre_ctx()
    alvo = next(p for p in ctx.projetos if p.id == projeto)
    plano = ctx.caminho(alvo)
    base, todos = ctx.filas_do(plano)
    resto = todos[len(base):]
    assert base and todos[:len(base)] == base
    assert sorted(todos) == sorted(plano.ids)
    aberto = ProjetoCaminho(alvo).on_key(ctx, ENTER).screen
    repetidos = 0
    for vem in base[:12]:
        if ctx._repete.get(vem) in ctx.progress.tried(solved=True):
            repetidos += 1
            continue
        capsys.readouterr()
        cli.cmd_percurso(ctx, projeto)
        assert re.search(r"a seguir: (\S+)", capsys.readouterr().out)[1] == vem
        assert ProjetoCaminho(alvo).on_key(ctx, ENTER).screen.exercise.id \
            == aberto.exercise.id == vem
        ctx.progress.record(vem, passed=True)
        aberto = aberto._ao_seguinte(ctx).screen
    assert repetidos < 3
    #: Solved in what goes deeper, with something to start with left.
    fundo = exercicio.abre(ctx, ctx.by_id[resto[3]], filas=ctx.filas_do(plano))
    ctx.progress.record(resto[3], passed=True)
    assert fundo._ao_seguinte(ctx).screen.exercise.id == aberto.exercise.id


@pytest.mark.parametrize("projeto", ["libft", "born2beroot", "growing_code"])
def test_num_projeto_chega_se_a_todos(abre_ctx, projeto):  # noqa: F811
    """Skipping, it went round in what the themes start with; solving, it left
    with six to do, the ones that repeat another."""
    ctx = abre_ctx()
    plano = ctx.caminho(next(p for p in ctx.projetos if p.id == projeto))
    filas = ctx.filas_do(plano)
    aqui = primeiro = ctx.no_projeto(plano)
    saltados = []
    for _ in plano.ids:
        saltados.append(aqui.id)
        aqui = ctx.next_after(aqui, filas)
    assert sorted(saltados) == sorted(plano.ids) and aqui is primeiro
    for quantos in range(1, len(plano.ids) + 1):
        assert aqui.id in plano.ids, f"left after {quantos - 1}"
        ctx.progress.record(aqui.id, passed=True)
        aqui = ctx.next_after(aqui, filas)
    assert ctx.no_projeto(plano) is None and aqui.id not in plano.ids


def test_saltar_no_rank_chega_aos_do_exame(abre_ctx):  # noqa: F811
    """Who knows the language skips the 17 that prepare for it."""
    ctx = abre_ctx()
    filas = ctx.filas(ranks.do("03"))
    conjunto = rendu._conjunto(ctx, "exame", "03")
    assert [e.id for e in conjunto] == list(filas[-1])
    um = dois = conjunto[0]
    sessao, vistos = respostas.Sessao(ctx.pasta), []
    sessao.trilho, sessao.rank = "exame", "03"
    for _ in conjunto:
        vistos.append(um.id)
        um = ctx.next_after(um, filas)
        dois = rendu.proximo(ctx, sessao, conjunto, dois)
        assert um is dois
    assert vistos == list(filas[-1]) and um is conjunto[0]


def test_o_drill_acaba_o_tema_como_o_menu(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    tema_1 = ctx.temas("make")[0]
    faz(ctx, tema_1.base[1:], tema_1.base[-1])
    assert drill(ctx, "make", tema_1.base[-1]) == menu(ctx) == tema_1.base[0]


def test_num_projeto_o_que_se_salta_nao_volta_logo(abre_ctx,  # noqa: F811
                                                   capsys):
    """Its page went back to the one that had just been skipped."""
    ctx = abre_ctx()
    alvo = next(p for p in ctx.projetos if p.id == "libft")
    aberto = ProjetoCaminho(alvo).on_key(ctx, ENTER).screen
    saltado = aberto.exercise.id
    vem = aberto.on_key(ctx, keys.Act.SKIP).screen.exercise.id
    assert vem != saltado
    assert ProjetoCaminho(alvo).on_key(ctx, ENTER).screen.exercise.id == vem \
        == menu(ctx) == comando(ctx, capsys=capsys)
    cli.cmd_percurso(ctx, "libft")
    assert f"a seguir: {vem}" in capsys.readouterr().out
    #: And solved from there, its page goes on where the exercise goes.
    ctx.progress.record(vem, passed=True)
    assert ProjetoCaminho(alvo).on_key(ctx, ENTER).screen.exercise.id \
        == ctx.next_after(ctx.by_id[vem], ctx.filas_do(
            ctx.caminho(alvo))).id


def test_o_percurso_abre_o_projeto_onde_se_esta(abre_ctx):  # noqa: F811
    ctx = abre_ctx()
    faz(ctx, ctx.caminho(ctx.projetos[0]).ids)
    onde = Percurso().on_key(ctx, ENTER).screen.projeto
    assert onde is ctx.onde_estou() is not ctx.projetos[0]


def test_next_mostra_cinco_da_mesma_lista(abre_ctx):  # noqa: F811
    """It mixed the shell with C and make, by the level of the concepts."""
    ctx = abre_ctx()
    ids = [e.id for e in ctx.track("make")]
    faz(ctx, ids[:3], ids[2])
    vistos = [e.id for e in ctx.proximos()]
    assert vistos == ids[3:8]
    #: Solving them one by one goes the same way.
    for antes, depois in zip(vistos, vistos[1:]):
        ctx.progress.record(antes, passed=True)
        assert ctx.next_after(ctx.by_id[antes]).id == depois


# ---------------------------------------------------------------------------
#  The ones that repeat another
# ---------------------------------------------------------------------------

PARES = [(t.nome, a, b) for t in TRILHOS for a, b in t.repete().items()]


def test_os_pares_seguem_a_ordem():
    """What is left to propose is the one that comes first."""
    assert {nome for nome, *_ in PARES} == {"shell", "make", "python"}
    for nome, repetido, primeiro in PARES:
        ids = ordem.le(PACKS, nome).ids
        assert ids.index(primeiro) < ids.index(repetido), (primeiro, repetido)


@pytest.mark.parametrize("nome, repetido, primeiro", PARES)
def test_um_repetido_so_vem_no_fim(abre_ctx, nome, repetido,  # noqa: F811
                                   primeiro):
    ctx = abre_ctx()
    outro = next(e.id for e in reversed(ctx.track(nome))
                 if e.id not in (repetido, primeiro))
    todos = {e.id for e in ctx.exercises}
    faz(ctx, todos - {repetido, primeiro, outro})
    assert ctx.next_exercise(nome).id == primeiro
    ctx.progress.record(primeiro, passed=True)
    assert ctx.next_after(ctx.by_id[primeiro]).id == outro
    #: Only the pair is left: it is proposed, and the list still has it.
    ctx.progress.record(outro, passed=True)
    assert ctx.next_after(ctx.by_id[outro]).id == repetido
    assert ctx.by_id[repetido] in ctx.track(nome)


UM = 'ordem = ["x/1", "x/2", "x/3"]\narquivados = []\n[repete]\n'


@pytest.mark.parametrize("texto, porque", [
    ('"x/2" = "x/9"', "em 'repete' e fora da ordem: x/9"),
    ('"x/9" = "x/1"', "em 'repete' e fora da ordem: x/9"),
    ('"x/2" = "x/1"\n"x/3" = "x/2"', "um que não repita outro"),
    ('"x/2" = "x/2"', "um que não repita outro"),
    ('"x/2" = 1', "um que não repita outro"),
])
def test_um_par_mal_escrito_diz_o_que_tem(tmp_path, texto, porque):
    (tmp_path / "ordem").mkdir()
    (tmp_path / "ordem" / "x.toml").write_text(UM + texto, encoding="utf-8")
    with pytest.raises(OrdemError, match=re.escape(porque)):
        ordem.le(tmp_path, "x")


def test_o_ficheiro_le_se_uma_vez_enquanto_for_o_mesmo(tmp_path):
    (tmp_path / "ordem").mkdir()
    ficheiro = tmp_path / "ordem" / "x.toml"
    ficheiro.write_text(UM, encoding="utf-8")
    antes = ordem.le(tmp_path, "x")
    assert ordem.le(tmp_path, "x") is antes
    ficheiro.write_text(UM + '"x/2" = "x/1"', encoding="utf-8")
    assert ordem.le(tmp_path, "x").repete == {"x/2": "x/1"}


# ---------------------------------------------------------------------------
#  The screens
# ---------------------------------------------------------------------------


def test_um_tema_com_um_id_que_nao_se_carregou_abre(abre_ctx):  # noqa: F811
    """It was a KeyError: only the list passed over it."""
    ctx = abre_ctx()
    tema = ctx.temas("shell")[0]
    for eid in tema.base[:2]:
        del ctx.by_id[eid]
    ecra = temas.UmTema("shell", tema)
    vt = desenha(ctx, ecra)[0]
    assert vt.onde(ctx.by_id[tema.base[2]].title)
    assert ecra.on_key(ctx, ENTER).screen.exercise.id == tema.base[2]


@pytest.mark.parametrize("cols", [40, 80, 120])
@pytest.mark.parametrize("lang", LINGUAS)
def test_a_lista_completa_tem_os_titulos_dos_temas(abre_ctx, lang,  # noqa: F811
                                                   cols):
    ctx = abre_ctx(lang)
    vistos = []
    for vt in desenha(ctx, screens.Track("shell", "x"), ["n"] * 40, cols=cols):
        assert max(map(len, vt.linhas())) <= cols and vt.rolou == 0
        vistos += re.findall(r"^ +— (.+? · \d+\.) ", "\n".join(vt.linhas()), re.M)
    #: Each theme twice, told apart, and not a level that comes and goes.
    assert list(dict.fromkeys(vistos)) == [
        f"{ctx.t(parte)} · {n}." for parte in ("tema.base", "tema.fundo")
        for n in range(1, 13)]
    if cols > 40:
        primeiro = ctx.temas("shell")[0].nome
        vt = desenha(ctx, screens.Track("shell", "x"))[0]
        assert vt.onde(f"— {ctx.t('tema.base')} · 1. {primeiro}")


def test_os_ranks_sem_temas_ficam_com_os_niveis(abre_ctx):  # noqa: F811
    vt = desenha(abre_ctx(), screens.Track("exame/02", "x"))[0]
    assert vt.onde("— nível ")
