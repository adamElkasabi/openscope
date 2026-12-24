from openscope import (
    ActivityRecord,
    Scope,
)


def act(**kw: object) -> ActivityRecord:
    base: dict[str, object] = {"activity_id": "a1", "scope": Scope.SCOPE_1}
    return ActivityRecord.model_validate(base | kw)
