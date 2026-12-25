"""Where the tests find `ft42-jail`: `FT42_JAIL`, or the one built here."""

from __future__ import annotations

import os
from pathlib import Path

AJUDANTE = Path(os.environ.get("FT42_JAIL") or Path(__file__).resolve()
                .parents[1] / "rust/ft42-jail/target/release/ft42-jail")
