from openscope.planning.domain.models import Lever, Scenario


def scenario(levers: list[Lever], **kw: object) -> Scenario:
    base: dict[str, object] = {
        "base_year": 2025,
        "target_year": 2030,
        "levers": [lv.model_dump() for lv in levers],
        "bau_growth_uncertainty": 0,
        "simulations": 50,
    }
    return Scenario.model_validate(base | kw)
