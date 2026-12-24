from openscope.planning.domain.models import Lever


def lever(id: str, text: str, reduction: float, **kw: object) -> Lever:
    base: dict[str, object] = {
        "id": id,
        "name": id,
        "selector": {"text": text},
        "reduction": reduction,
        "start_year": 2025,
    }
    return Lever.model_validate(base | kw)
