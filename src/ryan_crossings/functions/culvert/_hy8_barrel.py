"""SI barrel properties shared by the TUFLOW project and solver adapters."""

from run_hy8 import CulvertBarrel


def set_profile(
    barrel: CulvertBarrel, *, length_m: float, inlet_m: float, outlet_m: float, roughness: float | None
) -> None:
    """Apply the longitudinal profile, leaving native defaults intact for missing roughness."""
    barrel.inlet_invert_station = 0.0
    barrel.outlet_invert_station = length_m
    barrel.inlet_invert_elevation = inlet_m
    barrel.outlet_invert_elevation = outlet_m
    if roughness is not None:
        barrel.manning_n_top = roughness
        barrel.manning_n_bottom = roughness
