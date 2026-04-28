from __future__ import annotations

import re
from typing import Any

from PySpice.Spice.Netlist import Circuit

from .models import as_float


EPSILON = 1e-9


def build_circuit_for_spice(
    netlist: dict[str, Any],
    include_dynamic: bool = False,
) -> dict[str, Any]:
    allowed_roles = {"source", "load", "approx-load"}
    if include_dynamic:
        allowed_roles.add("dynamic")

    elements = [element for element in netlist["elements"] if element["solverRole"] in allowed_roles]
    voltage_sources = [element for element in elements if element["model"] in {"voltage_source", "pulse_voltage_source"}]
    if not voltage_sources:
        raise ValueError("No voltage source is present.")

    primary_source = voltage_sources[0]
    ground_net = primary_source["nodeB"]
    active_nets = nets_used_by_elements(elements)
    circuit = Circuit("CircuitCore Workbench")
    source_branch_lookup: dict[str, str] = {}

    for index, element in enumerate(elements, start=1):
        node_a = spice_node_name(element["nodeA"], ground_net)
        node_b = spice_node_name(element["nodeB"], ground_net)
        suffix = sanitize_token(element["instanceId"], f"e{index}")

        if element["model"] == "voltage_source":
            name = f"src_{suffix}"
            circuit.V(name, node_a, node_b, as_float(element["parameters"].get("voltage"), 5.0))
            source_branch_lookup[element["instanceId"]] = f"v{name}".lower()
        elif element["model"] == "pulse_voltage_source":
            name = f"pulse_{suffix}"
            circuit.PulseVoltageSource(
                name,
                node_a,
                node_b,
                initial_value=as_float(element["parameters"].get("initialVoltage"), 0.0),
                pulsed_value=as_float(element["parameters"].get("pulsedVoltage"), 5.0),
                delay_time=as_float(element["parameters"].get("delayTime"), 1e-3),
                rise_time=as_float(element["parameters"].get("riseTime"), 1e-6),
                fall_time=as_float(element["parameters"].get("fallTime"), 1e-6),
                pulse_width=as_float(element["parameters"].get("pulseWidth"), 5e-3),
                period=as_float(element["parameters"].get("period"), 10e-3),
            )
            source_branch_lookup[element["instanceId"]] = f"v{name}".lower()
        elif element["model"] in {"resistor", "led"}:
            resistance = max(as_float(element["parameters"].get("resistance"), 1.0), EPSILON)
            circuit.R(f"load_{suffix}", node_a, node_b, resistance)
        elif element["model"] == "capacitor" and include_dynamic:
            capacitance = max(as_float(element["parameters"].get("capacitance"), 1e-6), EPSILON)
            initial_voltage = as_float(element["parameters"].get("initialVoltage"), 0.0)
            circuit.C(f"cap_{suffix}", node_a, node_b, capacitance, ic=initial_voltage)

    return {
        "circuit": circuit,
        "elements": elements,
        "groundNet": ground_net,
        "activeNets": active_nets,
        "sourceBranchLookup": source_branch_lookup,
    }


def nets_used_by_elements(elements: list[dict[str, Any]]) -> set[str]:
    used: set[str] = set()
    for element in elements:
        used.add(element["nodeA"])
        used.add(element["nodeB"])
    return used


def spice_node_name(net_id: str, ground_net: str) -> str:
    if net_id == ground_net:
        return "0"
    return sanitize_token(net_id.lower(), "net")


def sanitize_token(value: str, default: str) -> str:
    token = re.sub(r"[^a-zA-Z0-9_]", "_", value)
    token = token.strip("_")
    return token or default


def waveform_scalar(waveform: Any) -> float:
    return float(waveform.as_ndarray()[0])
