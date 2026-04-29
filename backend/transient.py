from __future__ import annotations

from typing import Any

import numpy as np

from .models import AnalysisRequest, Probe, as_float
from .spice_builder import EPSILON, build_circuit_for_spice


MAX_TRANSIENT_SAMPLES = 160


def build_transient_preview(
    request: AnalysisRequest,
    probes: list[Probe],
    netlist: dict[str, Any],
    solution: dict[str, Any],
) -> dict[str, Any]:
    dynamic_elements = [element for element in netlist.get("elements", []) if element.get("model") == "capacitor"]
    pulse_sources = [element for element in netlist.get("elements", []) if element.get("model") == "pulse_voltage_source"]

    if request.mode != "transient_preview":
        return planned_payload(request, probes, netlist, solution, dynamic_elements, pulse_sources)
    if not dynamic_elements and not pulse_sources:
        payload = planned_payload(request, probes, netlist, solution, dynamic_elements, pulse_sources)
        payload["summary"] = "Transient mode is selected, but the circuit has no capacitor or pulse source yet."
        return payload

    try:
        return run_transient(request, probes, netlist, solution, dynamic_elements, pulse_sources)
    except Exception as error:
        payload = planned_payload(request, probes, netlist, solution, dynamic_elements, pulse_sources)
        payload["status"] = "fallback"
        payload["summary"] = f"Transient framework is ready, but ngspice transient execution failed: {error}"
        return payload


def run_transient(
    request: AnalysisRequest,
    probes: list[Probe],
    netlist: dict[str, Any],
    solution: dict[str, Any],
    dynamic_elements: list[dict[str, Any]],
    pulse_sources: list[dict[str, Any]],
) -> dict[str, Any]:
    context = build_circuit_for_spice(netlist, include_dynamic=True)
    simulator = context["circuit"].simulator()
    analysis = simulator.transient(
        step_time=request.transient_step_time,
        end_time=request.transient_stop_time,
    )

    time_axis = analysis.time.as_ndarray()
    indices = sample_indices(len(time_axis), MAX_TRANSIENT_SAMPLES)
    sampled_time = [float(time_axis[index]) for index in indices]

    traces: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    node_map = netlist.get("originalNodesToNet", {})
    source_branch_lookup = context["sourceBranchLookup"]
    branch_map = {element["instanceId"]: element for element in netlist.get("elements", [])}

    for probe in probes:
        if probe.probe_type == "node_voltage":
            net_id = node_map.get(probe.target_id)
            if not net_id:
                unresolved.append({"probeId": probe.probe_id, "reason": "Node is not mapped to a net."})
                continue
            if net_id == context["groundNet"]:
                values = [0.0 for _ in sampled_time]
            else:
                waveform = analysis.nodes[str(net_id.lower())].as_ndarray()
                values = [float(waveform[index]) for index in indices]
            traces.append(
                {
                    "probeId": probe.probe_id,
                    "label": probe.label,
                    "probeType": probe.probe_type,
                    "unit": "V",
                    "targetId": probe.target_id,
                    "time": sampled_time,
                    "values": values,
                    "sampleCount": len(values),
                    "firstValue": values[0] if values else None,
                    "lastValue": values[-1] if values else None,
                }
            )
        elif probe.probe_type == "branch_current":
            branch = branch_map.get(probe.target_id)
            if branch is None:
                unresolved.append({"probeId": probe.probe_id, "reason": "Component was not found."})
                continue
            values = branch_current_trace(branch, analysis, source_branch_lookup, indices, context["groundNet"])
            if values is None:
                unresolved.append({"probeId": probe.probe_id, "reason": "This branch current probe type is not solved yet."})
                continue
            traces.append(
                {
                    "probeId": probe.probe_id,
                    "label": probe.label,
                    "probeType": probe.probe_type,
                    "unit": "A",
                    "targetId": probe.target_id,
                    "time": sampled_time,
                    "values": values,
                    "sampleCount": len(values),
                    "firstValue": values[0] if values else None,
                    "lastValue": values[-1] if values else None,
                }
            )
        else:
            unresolved.append({"probeId": probe.probe_id, "reason": f"Unsupported probe type: {probe.probe_type}"})

    return {
        "mode": "transient_preview",
        "ready": True,
        "status": "simulated",
        "summary": "Transient simulation completed with sampled waveform data.",
        "nextSteps": [
            "Plot the sampled traces in the frontend.",
            "Expand current probes for capacitors and switches.",
            "Add trigger-based and saved analysis presets.",
        ],
        "requestedStopTime": request.transient_stop_time,
        "requestedStepTime": request.transient_step_time,
        "activeProbeLabels": [probe.label for probe in probes] or ["No probes selected yet."],
        "biasPointEngine": solution.get("engine"),
        "netCount": len(netlist.get("nets", [])),
        "dynamicElementCount": len(dynamic_elements),
        "dynamicElementIds": [element["instanceId"] for element in dynamic_elements],
        "pulseSourceCount": len(pulse_sources),
        "waveform": {
            "sampleCount": len(sampled_time),
            "time": sampled_time,
            "traces": traces,
            "unresolved": unresolved,
        },
    }


def planned_payload(
    request: AnalysisRequest,
    probes: list[Probe],
    netlist: dict[str, Any],
    solution: dict[str, Any],
    dynamic_elements: list[dict[str, Any]],
    pulse_sources: list[dict[str, Any]],
) -> dict[str, Any]:
    active_probe_targets = [probe.label for probe in probes] or ["No probes selected yet."]
    return {
        "mode": "transient_preview",
        "ready": False,
        "status": "planned",
        "summary": "Transient simulation framework is wired, but waveform solving is not implemented yet.",
        "nextSteps": [
            "Translate workbench elements into time-domain SPICE elements.",
            "Run transient analysis with ngspice using the requested stop time and step time.",
            "Bind resolved waveform samples back to the selected probes.",
        ],
        "requestedStopTime": request.transient_stop_time,
        "requestedStepTime": request.transient_step_time,
        "activeProbeLabels": active_probe_targets,
        "biasPointEngine": solution.get("engine"),
        "netCount": len(netlist.get("nets", [])),
        "dynamicElementCount": len(dynamic_elements),
        "dynamicElementIds": [element["instanceId"] for element in dynamic_elements],
        "pulseSourceCount": len(pulse_sources),
        "waveform": {
            "sampleCount": 0,
            "time": [],
            "traces": [],
            "unresolved": [],
        },
    }


def sample_indices(total: int, limit: int) -> list[int]:
    if total <= 0:
        return []
    if total <= limit:
        return list(range(total))
    step = (total - 1) / (limit - 1)
    indices = [round(position * step) for position in range(limit)]
    return sorted(set(max(0, min(total - 1, index)) for index in indices))


def branch_current_trace(
    branch: dict[str, Any],
    analysis: Any,
    source_branch_lookup: dict[str, str],
    indices: list[int],
    ground_net: str,
) -> list[float] | None:
    if branch["model"] in {"resistor", "led"}:
        voltage_a = analysis.nodes[str(branch["nodeA"].lower())].as_ndarray() if branch["nodeA"] != ground_net else None
        voltage_b = analysis.nodes[str(branch["nodeB"].lower())].as_ndarray() if branch["nodeB"] != ground_net else None
        resistance = max(as_float(branch["parameters"].get("resistance"), 1.0), EPSILON)
        values: list[float] = []
        for index in indices:
            va = 0.0 if voltage_a is None else float(voltage_a[index])
            vb = 0.0 if voltage_b is None else float(voltage_b[index])
            values.append((va - vb) / resistance)
        return values
    if branch["model"] in {"voltage_source", "pulse_voltage_source"}:
        branch_name = source_branch_lookup.get(branch["instanceId"])
        if not branch_name:
            return None
        waveform = analysis.branches[branch_name].as_ndarray()
        return [float(waveform[index]) for index in indices]
    if branch["model"] == "capacitor":
        voltage_a = analysis.nodes[str(branch["nodeA"].lower())].as_ndarray() if branch["nodeA"] != ground_net else None
        voltage_b = analysis.nodes[str(branch["nodeB"].lower())].as_ndarray() if branch["nodeB"] != ground_net else None
        capacitance = max(as_float(branch["parameters"].get("capacitance"), 1e-6), EPSILON)
        time_axis = analysis.time.as_ndarray()

        if voltage_a is None:
            va = np.zeros_like(time_axis)
        else:
            va = voltage_a
        if voltage_b is None:
            vb = np.zeros_like(time_axis)
        else:
            vb = voltage_b

        v_cap = va - vb
        dv_dt = np.gradient(v_cap, time_axis)
        i_cap = capacitance * dv_dt

        return [float(i_cap[index]) for index in indices]
    return None
