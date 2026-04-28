from __future__ import annotations

from typing import Any

from .models import AnalysisRequest, Placement, Probe


def summarize_project(
    placements: list[Placement],
    probes: list[Probe],
    request: AnalysisRequest,
    netlist: dict[str, Any],
) -> dict[str, Any]:
    component_counts: dict[str, int] = {}
    dynamic_components = 0
    closed_switches = 0
    open_switches = 0

    for placement in placements:
        component_counts[placement.component_id] = component_counts.get(placement.component_id, 0) + 1
        if placement.component_id == "switch":
            if bool(placement.state.get("closed", True)):
                closed_switches += 1
            else:
                open_switches += 1
        if placement.component_id == "capacitor":
            dynamic_components += 1

    return {
        "placementCount": len(placements),
        "probeCount": len(probes),
        "netCount": len(netlist.get("nets", [])),
        "analysisMode": request.mode,
        "transientStopTime": request.transient_stop_time,
        "transientStepTime": request.transient_step_time,
        "dynamicComponentCount": dynamic_components,
        "switchStateSummary": {
            "closed": closed_switches,
            "open": open_switches,
        },
        "componentCounts": component_counts,
    }
