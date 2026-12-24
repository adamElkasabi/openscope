import math


def _step(value: float, direction: float, count: int) -> float:
    for _ in range(count):
        value = math.nextafter(value, direction)
    return value
