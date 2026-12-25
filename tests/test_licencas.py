"""Every crate of the Rust binaries is in NOTICE, with its licence.

The licences ask for their text to go with each copy, and a release is one.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from ft42.core.toml import tomllib

RAIZ = Path(__file__).resolve().parent.parent
NOSSOS = {"ft42-jail", "ft42-packs"}
#: "  name  version  licence  who", and without the last two if not shipped.
LINHA = re.compile(r"  ([a-z][\w-]*) +(\d+\.\d+\.\d+\S*)(?: +(\S.*?)  +(\S.*))?")


def _do_notice() -> dict[tuple[str, str], tuple[str | None, str | None]]:
    texto = (RAIZ / "NOTICE").read_text(encoding="utf-8")
    return {(m[1], m[2]): (m[3], m[4])
            for linha in texto.splitlines() if (m := LINHA.fullmatch(linha))}


def _do_lock(binario: str) -> set[tuple[str, str]]:
    with open(RAIZ / "rust" / binario / "Cargo.lock", "rb") as f:
        return {(p["name"], p["version"]) for p in tomllib.load(f)["package"]
                if p["name"] not in NOSSOS}


def test_o_notice_tem_os_crates_dos_cargo_lock():
    """Both ways, and with the version: an update may change the licence."""
    lock = set().union(*map(_do_lock, NOSSOS))
    notice = set(_do_notice())
    faltam, sobram = sorted(lock - notice), sorted(notice - lock)
    assert not faltam, f"in a Cargo.lock and not in NOTICE: {faltam}"
    assert not sobram, f"in NOTICE and in no Cargo.lock: {sobram}"


def test_os_que_nao_vao_nos_binarios_sao_so_os_do_serde_derive():
    """Whoever adds a crate cannot just call it "not shipped"."""
    sem_licenca = {nome for (nome, _), (licenca, _) in _do_notice().items()
                   if licenca is None}
    assert sem_licenca == {"serde_derive", "proc-macro2", "quote", "syn",
                           "unicode-ident"}


def test_o_texto_da_licenca_serve_a_todos():
    """One text is enough while every crate can be used under MIT."""
    for crate, (licenca, _) in _do_notice().items():
        assert licenca is None or "MIT" in licenca.split(" OR "), crate
    texto = (RAIZ / "NOTICE").read_text(encoding="utf-8")
    assert "Permission is hereby granted, free of charge" in texto
    assert 'THE SOFTWARE IS PROVIDED "AS IS"' in texto


@pytest.mark.parametrize("nome", ["NOTICE", "LICENSE",
                                  "COPYRIGHT-rust-library.html"])
def test_a_versao_publica_as_licencas_ao_lado_dos_binarios(nome):
    texto = (RAIZ / ".github/workflows/release.yml").read_text(encoding="utf-8")
    comandos = [x for x in texto.replace("\\\n", " ").splitlines()
                if x.strip().startswith("cp ") and x.split()[-1].startswith(
                    "native/") and nome in x]
    assert comandos, f"{nome} is not among the files of a release"
