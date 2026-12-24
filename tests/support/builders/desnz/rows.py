from tests.support.builders.desnz.constants import HEADER, PREAMBLE


def rows(*body: tuple[object, ...]) -> list[tuple[object, ...]]:
    return [*PREAMBLE, HEADER, *body, ("END",) + (None,) * 9]
