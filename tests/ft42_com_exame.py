"""The real command, with the test pack as the Python exams' one.

    python3 tests/ft42_com_exame.py exam --rank 03

Shipped, ft42 has no way to choose the pack: this is only for the tests.
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from ft42.core import exames  # noqa: E402

PACK = RAIZ / "tests" / "dados" / "exames-py"

if __name__ == "__main__":
    exames.PASTA_PY = PACK
    from ft42 import cli

    sys.exit(cli.main())
