import json
from importlib.resources import files

from ryan_crossings.functions.culvert import assess_scenario

if not (callable(assess_scenario)):
    message = "Base API check failed"
    raise SystemExit(message)

# Run the published base-install examples from the isolated candidate wheel.
recipes = json.loads(files("ryan_crossings").joinpath("capabilities.json").read_text(encoding="utf-8"))
expected_ids = {
    "crossing.assess_scenario",
    "crossing.floodway_overtopping_velocity",
    "crossing.load_event_csv",
}
if {recipe["id"] for recipe in recipes} != expected_ids:
    message = "Unexpected installed recipes"
    raise SystemExit(message)
for recipe in recipes:
    exec(recipe["example"], {})  # noqa: S102 - trusted wheel smoke test only
