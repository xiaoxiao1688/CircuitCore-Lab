from __future__ import annotations

from collections import defaultdict
from typing import Any

from .catalog import component_lookup, valid_node_ids
from .models import NetlistElement, Placement, as_float


class UnionFind:
    def __init__(self, items: set[str]):
        self.parent = {item: item for item in items}

    def find(self, item: str) -> str:
        parent = self.parent[item]
        if parent != item:
            self.parent[item] = self.find(parent)
        return self.parent[item]

    def union(self, left: str, right: str) -> None:
        left_root = self.find(left)
        right_root = self.find(right)
        if left_root != right_root:
            self.parent[right_root] = left_root


def normalize_placements(raw_placements: list[dict[str, Any]]) -> list[Placement]:
    components = component_lookup()
    node_ids = valid_node_ids()
    normalized: list[Placement] = []
    seen_ids: set[str] = set()

    for index, raw in enumerate(raw_placements):
        component_id = str(raw.get("componentId", ""))
        definition = components.get(component_id)
        if definition is None:
            raise ValueError(f"Unknown component type at position {index}.")

        instance_id = str(raw.get("instanceId") or f"{component_id}-{index + 1}")
        if instance_id in seen_ids:
            raise ValueError(f"Duplicate instance id: {instance_id}")
        seen_ids.add(instance_id)

        from_node = str(raw.get("fromNode", ""))
        to_node = str(raw.get("toNode", ""))
        if from_node not in node_ids or to_node not in node_ids:
            raise ValueError(f"Component {instance_id} uses an unknown node.")
        if from_node == to_node:
            raise ValueError(f"Component {instance_id} cannot connect the same node twice.")

        parameters = dict(definition.default_parameters)
        parameters.update(raw.get("parameters") or {})
        state = dict(raw.get("state") or {})
        if definition.model == "switch":
            state["closed"] = bool(state.get("closed", parameters.get("closed", True)))

        normalized.append(
            Placement(
                instance_id=instance_id,
                component_id=component_id,
                from_node=from_node,
                to_node=to_node,
                parameters=parameters,
                state=state,
            )
        )

    return normalized


def compile_netlist(placements: list[Placement]) -> dict[str, Any]:
    lookup = component_lookup()
    node_ids = valid_node_ids()
    uf = UnionFind(node_ids)

    for placement in placements:
        definition = lookup[placement.component_id]
        if definition.model == "wire":
            uf.union(placement.from_node, placement.to_node)
        elif definition.model == "switch" and bool(placement.state.get("closed", True)):
            uf.union(placement.from_node, placement.to_node)

    net_members: dict[str, list[str]] = defaultdict(list)
    for node_id in sorted(node_ids):
        net_members[uf.find(node_id)].append(node_id)

    net_labels: dict[str, str] = {}
    for index, root in enumerate(sorted(net_members), start=1):
        net_labels[root] = f"NET{index}"

    elements: list[NetlistElement] = []
    for placement in placements:
        definition = lookup[placement.component_id]
        element = NetlistElement(
            instance_id=placement.instance_id,
            component_id=placement.component_id,
            name=definition.name,
            model=definition.model,
            node_a=net_labels[uf.find(placement.from_node)],
            node_b=net_labels[uf.find(placement.to_node)],
            parameters=dict(placement.parameters),
            state=dict(placement.state),
        )
        elements.append(element)

    nets = [
        {"id": net_labels[root], "memberNodes": members}
        for root, members in sorted(net_members.items(), key=lambda item: net_labels[item[0]])
    ]

    return {
        "nets": nets,
        "elements": [element_to_payload(element) for element in elements],
        "originalNodesToNet": {node_id: net_labels[uf.find(node_id)] for node_id in sorted(node_ids)},
    }


def solver_elements(netlist: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        element
        for element in netlist["elements"]
        if is_active_solver_element(element)
    ]


def is_active_solver_element(element: dict[str, Any]) -> bool:
    model = element["model"]
    if model in {"resistor", "led", "voltage_source", "pulse_voltage_source"}:
        return True
    return False


def element_to_payload(element: NetlistElement) -> dict[str, Any]:
    payload = {
        "instanceId": element.instance_id,
        "componentId": element.component_id,
        "name": element.name,
        "model": element.model,
        "nodeA": element.node_a,
        "nodeB": element.node_b,
        "parameters": dict(element.parameters),
        "state": dict(element.state),
        "solverRole": solver_role(element),
    }
    if element.model == "switch":
        payload["closed"] = bool(element.state.get("closed", True))
    if element.model in {"resistor", "led"}:
        payload["resistance"] = as_float(element.parameters.get("resistance"), 1.0)
    if element.model == "voltage_source":
        payload["voltage"] = as_float(element.parameters.get("voltage"), 5.0)
    return payload


def solver_role(element: NetlistElement) -> str:
    if element.model == "wire":
        return "merged-into-net"
    if element.model == "switch":
        return "merged-into-net" if bool(element.state.get("closed", True)) else "open-break"
    if element.model in {"voltage_source", "pulse_voltage_source"}:
        return "source"
    if element.model == "capacitor":
        return "dynamic"
    if element.model == "led":
        return "approx-load"
    return "load"
