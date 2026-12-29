"""Compare the public SI contracts at the two engine boundaries."""

from culvert_solver import CulvertBarrel, field_units
from run_hy8 import CulvertBarrel as Hy8Barrel
from run_hy8 import FlowDefinition, HydraulicsResult, UnitSystem
from run_hy8 import field_units as hy8_units
from ryan_core.functions.engineering_units import Quantity


def test_engine_barrel_units() -> None:
    solver = field_units(CulvertBarrel)
    native = hy8_units(Hy8Barrel, project_units=UnitSystem.SI)
    assert solver["length"] == native["outlet_invert_station"] == "m"
    assert solver["inlet_invert"] == native["inlet_invert_elevation"] == "m"
    assert solver["outlet_invert"] == native["outlet_invert_elevation"] == "m"
    assert solver["roughness"] == native["manning_n_top"] == native["manning_n_bottom"] == "s/m^(1/3)"
    source = Quantity(1200, "mm")
    converted = source.to(native["span"])
    assert converted.value == 1.2
    assert converted.supplied is source


def test_project_flow_and_report_units_are_distinct() -> None:
    for system, label in ((UnitSystem.SI, "m3/s"), (UnitSystem.ENGLISH, "ft3/s")):
        authored = hy8_units(FlowDefinition, project_units=system)
        result = hy8_units(HydraulicsResult, project_units=system)
        assert authored["design"] == result["requested_flow"] == label
        assert result["computed_flow"] == "m3/s"
        assert Quantity(6000, "L/s").to(result["computed_flow"]).value == 6.0
        assert Quantity(6, "m2/s").value_in(result["computed_flow"]) is None
