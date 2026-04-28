from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from .models import as_float


EPSILON = 1e-6
SHORT_EQUIVALENT_RESISTANCE = 0.05


def build_diagnostics(netlist: dict[str, Any], solution: dict[str, Any]) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    highlighted_components: set[str] = set()
    highlighted_nodes: set[str] = set()
    net_to_members = {net["id"]: list(net["memberNodes"]) for net in netlist["nets"]}

    elements = netlist["elements"]
    sources = [element for element in elements if element["model"] in {"voltage_source", "pulse_voltage_source"}]
    if not elements:
        findings.append(finding("info", "Workbench is empty.", "Place components and run analysis again."))
    if not sources:
        findings.append(finding("error", "No source found.", "At least one battery is required to run a meaningful DC solve."))

    for element in elements:
        if element["model"] == "switch" and not bool(element.get("closed", False)):
            findings.append(
                finding(
                    "info",
                    f"{element['name']} is open.",
                    "This switch currently breaks continuity and is not part of the active electrical net.",
                    component_ids=[element["instanceId"]],
                    node_ids=[element["nodeA"], element["nodeB"]],
                )
            )
            highlighted_components.add(element["instanceId"])
            add_net_members(highlighted_nodes, net_to_members, element["nodeA"], element["nodeB"])

        if element["solverRole"] in {"load", "approx-load", "source"} and element["nodeA"] == element["nodeB"]:
            findings.append(
                finding(
                    "warning",
                    f"{element['name']} is bypassed.",
                    "Both ends collapsed into the same electrical net, so this component has no effective voltage across it.",
                    component_ids=[element["instanceId"]],
                    node_ids=[element["nodeA"]],
                )
            )
            highlighted_components.add(element["instanceId"])
            add_net_members(highlighted_nodes, net_to_members, element["nodeA"])

    if not solution["solved"]:
        findings.append(finding("error", "Solver failed.", solution["reason"]))
        return finalize(findings, highlighted_components, highlighted_nodes)

    branch_map = {branch["instanceId"]: branch for branch in solution["branchResults"]}
    reachable_nets = nets_reachable_from_sources(netlist)

    for element in elements:
        branch = branch_map.get(element["instanceId"])
        if element["solverRole"] in {"load", "approx-load"} and element["nodeA"] not in reachable_nets and element["nodeB"] not in reachable_nets:
            findings.append(
                finding(
                    "warning",
                    f"{element['name']} is floating.",
                    "This component is not connected to the source network at all.",
                    component_ids=[element["instanceId"]],
                    node_ids=[element["nodeA"], element["nodeB"]],
                )
            )
            highlighted_components.add(element["instanceId"])
            add_net_members(highlighted_nodes, net_to_members, element["nodeA"], element["nodeB"])
        elif branch and branch["current"] is not None and abs(branch["current"]) < EPSILON and element["solverRole"] in {"load", "approx-load"}:
            findings.append(
                finding(
                    "warning",
                    f"{element['name']} carries almost no current.",
                    "The branch exists in the model, but there is effectively no load current through it.",
                    component_ids=[element["instanceId"]],
                    node_ids=[element["nodeA"], element["nodeB"]],
                )
            )

    equivalent_text = next((metric["value"] for metric in solution["metrics"] if metric["label"] == "Equivalent resistance"), None)
    equivalent_value = parse_equivalent_resistance(equivalent_text)
    if equivalent_value is not None and equivalent_value < SHORT_EQUIVALENT_RESISTANCE:
        findings.append(
            finding(
                "error",
                "Source sees near-short resistance.",
                "The network equivalent resistance is extremely low. A real source would be stressed or shorted.",
                component_ids=[source["instanceId"] for source in sources],
                node_ids=[source["nodeA"] for source in sources] + [source["nodeB"] for source in sources],
            )
        )
        highlighted_components.update(source["instanceId"] for source in sources)
        for source in sources:
            add_net_members(highlighted_nodes, net_to_members, source["nodeA"], source["nodeB"])

    if not findings:
        findings.append(
            finding(
                "success",
                "DC solution completed cleanly.",
                "The backend found a solvable network without obvious continuity or short-circuit problems.",
            )
        )

    return finalize(findings, highlighted_components, highlighted_nodes)


def nets_reachable_from_sources(netlist: dict[str, Any]) -> set[str]:
    graph: dict[str, set[str]] = defaultdict(set)
    seeds: set[str] = set()

    for element in netlist["elements"]:
        if element["solverRole"] not in {"source", "load", "approx-load"}:
            continue
        graph[element["nodeA"]].add(element["nodeB"])
        graph[element["nodeB"]].add(element["nodeA"])
        if element["model"] == "voltage_source":
            seeds.update({element["nodeA"], element["nodeB"]})

    queue = deque(seeds)
    seen = set(seeds)
    while queue:
        node = queue.popleft()
        for neighbor in graph[node]:
            if neighbor in seen:
                continue
            seen.add(neighbor)
            queue.append(neighbor)
    return seen


def parse_equivalent_resistance(text: str | None) -> float | None:
    if not text or text == "n/a":
        return None
    return as_float(text.replace(" ohm", ""), 0.0)


def add_net_members(target: set[str], net_to_members: dict[str, list[str]], *net_ids: str) -> None:
    for net_id in net_ids:
        target.update(net_to_members.get(net_id, [net_id]))


def finding(
    severity: str,
    title: str,
    message: str,
    component_ids: list[str] | None = None,
    node_ids: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "severity": severity,
        "title": title,
        "message": message,
        "componentIds": component_ids or [],
        "nodeIds": node_ids or [],
    }


def finalize(findings: list[dict[str, Any]], components: set[str], nodes: set[str]) -> dict[str, Any]:
    severity_order = {"error": 3, "warning": 2, "info": 1, "success": 0}
    top = max(findings, key=lambda item: severity_order.get(item["severity"], 0))
    return {
        "status": top["severity"],
        "summary": top["message"],
        "findings": findings,
        "highlightedComponents": sorted(components),
        "highlightedNodes": sorted(nodes),
    }
