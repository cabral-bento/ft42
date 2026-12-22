"""The TOML reader, whichever Python runs ft42.

`tomllib` came into the standard library in Python 3.11, and there are school
machines with 3.10. There, the copy of `tomli` that ships inside the package
takes its place: it is the code `tomllib` was made from, with the same `load`,
`loads` and `TOMLDecodeError`.

The modules that read packs say `from .toml import tomllib`, never
`import tomllib`: that one line would stop the menu from opening on 3.10.

Write the packs in TOML 1.0. The included reader also takes TOML 1.1 (an inline
table over several lines, `\\e` in a string), which `tomllib` refuses in Python
3.11 to 3.14: such a pack would open on 3.10 and fail on those.
"""

from __future__ import annotations

try:
    import tomllib
except ModuleNotFoundError:
    from ..vendor import tomli as tomllib

__all__ = ["tomllib"]
