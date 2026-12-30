import json
from importlib.resources import files

from ryan_crossings.functions.culvert import assess_scenario

if not (callable(assess_scenario)):
    message = "Base API check failed"
    raise SystemExit(message)

# Run only this project's reviewed example from the isolated candidate wheel.
recipes = json.loads(files("ryan_crossings").joinpath("capabilities.json").read_text(encoding="utf-8"))
(recipe,) = recipes
if recipe["id"] != "crossing.assess_scenario":
    message = "Unexpected installed recipe"
    raise SystemExit(message)
exec(recipe["example"], {})  # noqa: S102 - trusted wheel smoke test only
