from __future__ import annotations

from typing import Any

from .catalog import ANALYSIS_MODES, APP_DESCRIPTION, APP_TITLE, PROBE_LIBRARY, SOLVER_NOTES, board_payload, component_payload
from .diagnostics import build_diagnostics
from .netlist import compile_netlist, normalize_placements
from .project import summarize_project
from .probes import summarize_probes
from .solver import solve_dc
from .transient import build_transient_preview
from .workbench import normalize_analysis_request, normalize_probes


def bootstrap_payload() -> dict[str, Any]:
    return {
        "ok": True,
        "title": APP_TITLE,
        "description": APP_DESCRIPTION,
        "solverNotes": SOLVER_NOTES,
        "nodes": board_payload(),
        "components": component_payload(),
        "analysisModes": ANALYSIS_MODES,
        "probeLibrary": PROBE_LIBRARY,
        "defaults": {
            "analysisMode": "dc_operating_point",
            "transientStopTime": 0.01,
            "transientStepTime": 0.001,
        },
    }


def analyze_payload(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        placements = normalize_placements(payload.get("placements") or [])
        probes = normalize_probes(payload.get("probes") or [])
        analysis_request = normalize_analysis_request(payload.get("analysis") or {})
    except ValueError as error:
        return {"ok": False, "error": str(error)}

    netlist = compile_netlist(placements)
    solution = solve_dc(netlist)
    diagnostics = build_diagnostics(netlist, solution)
    probe_summary = summarize_probes(probes, netlist, solution)
    transient = build_transient_preview(analysis_request, probes, netlist, solution)
    project = summarize_project(placements, probes, analysis_request, netlist)

    return {
        "ok": True,
        "analysisMode": analysis_request.mode,
        "project": project,
        "netlist": netlist,
        "solution": solution,
        "diagnostics": diagnostics,
        "probes": probe_summary,
        "transient": transient,
    }
