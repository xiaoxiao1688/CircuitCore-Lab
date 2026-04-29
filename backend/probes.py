from __future__ import annotations

from typing import Any

from .models import Probe


def summarize_probes(
    probes: list[Probe],
    netlist: dict[str, Any],
    solution: dict[str, Any],
) -> dict[str, Any]:
    node_map = netlist.get("originalNodesToNet", {})
    node_voltage_map = {item["netId"]: item["voltage"] for item in solution.get("nodeVoltages", [])}
    branch_map = {item["instanceId"]: item for item in solution.get("branchResults", [])}

    results: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []

    for probe in probes:
        if probe.probe_type == "node_voltage":
            net_id = node_map.get(probe.target_id)
            voltage = node_voltage_map.get(net_id) if net_id else None
            results.append(
                {
                    "probeId": probe.probe_id,
                    "label": probe.label,
                    "probeType": probe.probe_type,
                    "targetId": probe.target_id,
                    "targetNet": net_id,
                    "value": voltage,
                    "unit": "V",
                    "status": "ready" if voltage is not None else "unresolved",
                }
            )
            if voltage is None:
                unresolved.append({"probeId": probe.probe_id, "reason": "No solved voltage is available for this node."})
        elif probe.probe_type == "branch_current":
            branch = branch_map.get(probe.target_id)
            current = None if branch is None else branch.get("current")
            results.append(
                {
                    "probeId": probe.probe_id,
                    "label": probe.label,
                    "probeType": probe.probe_type,
                    "targetId": probe.target_id,
                    "targetNet": None,
                    "value": current,
                    "unit": "A",
                    "status": "ready" if current is not None else "unresolved",
                }
            )
            if current is None:
                unresolved.append({"probeId": probe.probe_id, "reason": "No solved branch current is available for this component."})
        else:
            results.append(
                {
                    "probeId": probe.probe_id,
                    "label": probe.label,
                    "probeType": probe.probe_type,
                    "targetId": probe.target_id,
                    "targetNet": None,
                    "value": None,
                    "unit": "",
                    "status": "unsupported",
                }
            )
            unresolved.append({"probeId": probe.probe_id, "reason": f"Probe type {probe.probe_type} is not wired into the backend yet."})

    return {
        "count": len(probes),
        "results": results,
        "unresolved": unresolved,
    }
