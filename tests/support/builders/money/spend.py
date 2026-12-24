from openscope import (
    ActivityRecord,
    CalculationMethod,
    Scope,
    Scope3Category,
)


def spend(**kw: object) -> ActivityRecord:
    base: dict[str, object] = {
        "activity_id": "s",
        "quantity": 1000,
        "unit": "EUR",
        "scope": Scope.SCOPE_3,
        "scope3_category": Scope3Category.PURCHASED_GOODS_AND_SERVICES,
        "method": CalculationMethod.SPEND_BASED,
        "price_year": 2025,
    }
    return ActivityRecord.model_validate(base | kw)
