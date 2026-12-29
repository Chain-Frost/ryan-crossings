"""Explicit formation slope units, conversion, and retained provenance."""

import pytest

from ryan_core.functions.engineering_units import Quantity

from ryan_crossings.classes.floodway import FloodwayFormationZone, FloodwayZone


def test_canonical_slope_declaration_without_rescaling() -> None:
    zone = FloodwayFormationZone(FloodwayZone.PAVEMENT, slope_declaration=Quantity(0.03, "m/m"))
    assert zone.slope == 0.03
    assert zone.slope_declaration == Quantity(0.03, "m/m")
    assert FloodwayFormationZone(FloodwayZone.PAVEMENT, slope=0.03).slope_declaration is None


@pytest.mark.parametrize("unit", ["m³/s", "m", "m/s", "unknown"])
def test_incompatible_slope_declaration(unit: str) -> None:
    with pytest.raises(ValueError):
        FloodwayFormationZone(FloodwayZone.PAVEMENT, slope_declaration=Quantity(0.03, unit))


def test_contradictory_canonical_slope() -> None:
    with pytest.raises(ValueError, match="must agree"):
        FloodwayFormationZone(FloodwayZone.PAVEMENT, slope=0.04, slope_declaration=Quantity(0.03, "m/m"))


def test_typed_slope_rescaling() -> None:
    declaration = Quantity(30, "m/km")
    zone = FloodwayFormationZone(FloodwayZone.PAVEMENT, slope_declaration=declaration)
    assert zone.slope == 0.03
    assert zone.slope_declaration == Quantity(0.03, "m/m")
    assert zone.slope_declaration is not None
    assert zone.slope_declaration.supplied == declaration
