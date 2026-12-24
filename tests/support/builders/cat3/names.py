from __future__ import annotations

from openscope.factors import FactorRegistry


def _names(reg: FactorRegistry, fid: str) -> list[str]:
    return [reg.get(x).name for x in reg.get(fid).cat3_factor_ids]
