from ryan_crossings.functions.culvert import assess_scenario

if not (callable(assess_scenario)):
    message = "Base API check failed"
    raise SystemExit(message)
