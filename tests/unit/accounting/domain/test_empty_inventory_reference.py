from openscope import Inventory


def test_empty_inventory() -> None:
    inv = Inventory([])
    assert inv.total_t() == 0
    assert inv.data_quality() is None
