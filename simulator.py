from __future__ import annotations

from dataclasses import dataclass
from typing import Any


EPSILON = 1e-9
SHORT_RESISTANCE_THRESHOLD = 0.05


BOARD_NODES = [
    {"id": "N1", "label": "N1", "x": 90, "y": 90},
    {"id": "N2", "label": "N2", "x": 290, "y": 90},
    {"id": "N3", "label": "N3", "x": 490, "y": 90},
    {"id": "N4", "label": "N4", "x": 690, "y": 90},
    {"id": "N5", "label": "N5", "x": 90, "y": 320},
    {"id": "N6", "label": "N6", "x": 290, "y": 320},
    {"id": "N7", "label": "N7", "x": 490, "y": 320},
    {"id": "N8", "label": "N8", "x": 690, "y": 320},
]


COMPONENT_LIBRARY = [
    {
        "id": "battery",
        "name": "Battery",
        "symbol": "+/-",
        "category": "source",
        "description": "Source component. The first node is positive, the second node is negative.",
        "defaultParameters": {"voltage": 5.0},
    },
    {
        "id": "wire",
        "name": "Wire",
        "symbol": "W",
        "category": "link",
        "description": "Near-zero resistance conductive link.",
        "defaultParameters": {"resistance": 0.001},
    },
    {
        "id": "lamp",
        "name": "Lamp",
        "symbol": "L",
        "category": "load",
        "description": "Simple resistive load.",
        "defaultParameters": {"resistance": 120.0},
    },
    {
        "id": "led",
        "name": "LED",
        "symbol": "LED",
        "category": "load",
        "description": "Directional load. Current must flow from the first node to the second node.",
        "defaultParameters": {"resistance": 180.0, "forwardVoltage": 2.0},
    },
    {
        "id": "resistor",
        "name": "Resistor",
        "symbol": "R",
        "category": "protection",
        "description": "Current-limiting series resistor.",
        "defaultParameters": {"resistance": 220.0},
    },
    {
        "id": "switch",
        "name": "Switch",
        "symbol": "S",
        "category": "control",
        "description": "Open or close the main path.",
        "defaultParameters": {"closed": True},
    },
    {
        "id": "fuse",
        "name": "Fuse",
        "symbol": "F",
        "category": "protection",
        "description": "Protection component that should stay in series with the load.",
        "defaultParameters": {"resistance": 0.3},
    },
]


LEVELS = [
    {
        "id": "level-1",
        "title": "Level 1: Light A Lamp",
        "description": "Build the smallest closed loop that can power one lamp.",
        "objective": "closed-lamp-loop",
        "goals": [
            "Use one battery and one lamp",
            "Create a closed path from battery positive to battery negative",
            "Make sure the lamp sits on the powered path",
        ],
        "inventory": {"battery": 1, "lamp": 1, "wire": 3},
        "successText": "The lamp is now part of a valid powered loop.",
    },
    {
        "id": "level-2",
        "title": "Level 2: Protect The LED",
        "description": "Put a resistor in series before the LED so the LED is not bypassed.",
        "objective": "resistor-led-loop",
        "goals": [
            "Use one battery, one resistor and one LED",
            "The main path should be battery -> resistor -> LED",
            "The LED must return to battery negative",
            "No path may bypass the resistor and reach the LED directly",
        ],
        "inventory": {"battery": 1, "resistor": 1, "led": 1, "wire": 4},
        "successText": "The resistor is correctly placed in series with the LED.",
    },
    {
        "id": "level-3",
        "title": "Level 3: Switch Controls The LED",
        "description": "Place the switch and resistor on the main branch that powers the LED.",
        "objective": "switch-controls-resistor-led",
        "goals": [
            "Use one battery, one switch, one resistor and one LED",
            "The powered path should go through switch -> resistor -> LED",
            "The LED must return to battery negative",
            "Do not bypass either the switch or the resistor",
        ],
        "inventory": {"battery": 1, "switch": 1, "resistor": 1, "led": 1, "wire": 5},
        "successText": "The switch and resistor are both correctly placed on the LED branch.",
    },
    {
        "id": "level-4",
        "title": "Level 4: Parallel Loads",
        "description": "Build two independent load branches that share the same source.",
        "objective": "parallel-loads",
        "goals": [
            "Use one battery and two loads",
            "At least two powered branches should exist",
            "The two loads must not appear as one single series chain",
        ],
        "inventory": {"battery": 1, "lamp": 2, "wire": 6},
        "successText": "You built a valid parallel load structure.",
    },
    {
        "id": "level-5",
        "title": "Level 5: Fuse Protection",
        "description": "Put the switch and fuse in series with the lamp so both control and protection stay on the main path.",
        "objective": "fuse-protection",
        "goals": [
            "Use one battery, one switch, one fuse and one lamp",
            "The powered path should go through switch -> fuse -> lamp",
            "The lamp must return to battery negative",
            "Do not bypass the switch or the fuse",
        ],
        "inventory": {"battery": 1, "switch": 1, "fuse": 1, "lamp": 1, "wire": 6},
        "successText": "The fuse protection loop is complete and correctly ordered.",
    },
]


@dataclass
class Edge:
    component: dict[str, Any]
    definition: dict[str, Any]
    next_node: str
    direction: int


def bootstrap_payload() -> dict[str, Any]:
    return {
        "ok": True,
        "title": "Circuit Backend Lab",
        "description": "Minimal frontend, backend-owned analysis, diagnostics and level validation.",
        "nodes": BOARD_NODES,
        "components": COMPONENT_LIBRARY,
        "levels": LEVELS,
    }


def simulate_payload(payload: dict[str, Any]) -> dict[str, Any]:
    level_id = payload.get("levelId")
    level = find_level(level_id)
    if level is None:
        return {"ok": False, "error": f"Unknown level id: {level_id}"}

    try:
        placed_components = normalize_components(payload.get("placedComponents") or [])
    except ValueError as error:
        return {"ok": False, "error": str(error)}

    analysis = analyze_circuit(level, placed_components)
    validation = validate_level(level, placed_components, analysis)
    return {"ok": True, "analysis": analysis, "validation": validation}


def normalize_components(raw_components: list[dict[str, Any]]) -> list[dict[str, Any]]:
    node_ids = {node["id"] for node in BOARD_NODES}
    library = {item["id"]: item for item in COMPONENT_LIBRARY}
    normalized: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for index, raw in enumerate(raw_components):
        component_id = raw.get("componentId")
        definition = library.get(component_id)
        if definition is None:
            raise ValueError(f"Unknown component type at position {index}.")

        instance_id = str(raw.get("instanceId") or f"{component_id}-{index + 1}")
        if instance_id in seen_ids:
            raise ValueError(f"Duplicate component instance id: {instance_id}")
        seen_ids.add(instance_id)

        from_node = raw.get("fromNode")
        to_node = raw.get("toNode")
        if from_node not in node_ids or to_node not in node_ids:
            raise ValueError(f"Component {instance_id} uses an unknown node.")
        if from_node == to_node:
            raise ValueError(f"Component {instance_id} cannot connect the same node twice.")

        parameters = dict(definition.get("defaultParameters", {}))
        parameters.update(raw.get("parameters") or {})

        component_state = dict(raw.get("state") or {})
        if definition["id"] == "switch":
            component_state["closed"] = bool(component_state.get("closed", parameters.get("closed", True)))

        normalized.append(
            {
                "instanceId": instance_id,
                "componentId": component_id,
                "name": raw.get("name") or definition["name"],
                "fromNode": from_node,
                "toNode": to_node,
                "parameters": parameters,
                "state": component_state,
            }
        )

    return normalized


def analyze_circuit(level: dict[str, Any], placed_components: list[dict[str, Any]]) -> dict[str, Any]:
    library = {item["id"]: item for item in COMPONENT_LIBRARY}
    batteries = [item for item in placed_components if item["componentId"] == "battery"]

    if not batteries:
        return empty_analysis("No battery placed. The backend cannot define source polarity yet.", placed_components)
    if len(batteries) > 1:
        return empty_analysis("Only one battery is supported in this version.", placed_components)

    battery = batteries[0]
    graph = build_graph(placed_components, library, battery["instanceId"])
    positive_node = battery["fromNode"]
    negative_node = battery["toNode"]
    source_voltage = number_param(battery, "voltage", 5.0)

    paths = enumerate_paths(graph, positive_node, negative_node, len(placed_components) + 1)
    branches = [
        summarize_branch(path, source_voltage, index + 1)
        for index, path in enumerate(paths)
    ]
    conducting_branches = [branch for branch in branches if branch["conducts"]]
    floating_components = detect_floating_components(placed_components, branches)
    total_current = sum(branch["current"] for branch in conducting_branches)
    short_branch = next((branch for branch in branches if branch["shortCircuit"]), None)

    warnings: list[str] = []
    if short_branch:
        warnings.append(f"{short_branch['label']} behaves like a short path.")
    if floating_components:
        warnings.append(f"{len(floating_components)} component(s) are not part of any complete source-to-source branch.")

    if short_branch:
        status = "short"
        summary = f"Short-circuit risk detected on {short_branch['label']}."
    elif conducting_branches:
        status = "powered"
        summary = f"{len(conducting_branches)} powered branch(es) detected."
    else:
        status = "open"
        summary = "No powered source-to-source branch was found."

    return {
        "ok": True,
        "levelId": level["id"],
        "status": status,
        "summary": summary,
        "battery": {
            "instanceId": battery["instanceId"],
            "positiveNode": positive_node,
            "negativeNode": negative_node,
            "voltage": source_voltage,
        },
        "metrics": [
            {"label": "Voltage", "value": f"{format_number(source_voltage)} V"},
            {"label": "All branches", "value": str(len(branches))},
            {"label": "Powered branches", "value": str(len(conducting_branches))},
            {"label": "Total current", "value": f"{format_number(total_current)} A"},
            {"label": "Floating parts", "value": str(len(floating_components))},
        ],
        "branches": branches,
        "warnings": warnings,
        "floatingComponents": floating_components,
        "reachable": summarize_reachability(graph, positive_node, negative_node),
    }


def empty_analysis(summary: str, placed_components: list[dict[str, Any]]) -> dict[str, Any]:
    floating = [item["instanceId"] for item in placed_components if item["componentId"] != "battery"]
    return {
        "ok": False,
        "status": "missing-source",
        "summary": summary,
        "battery": None,
        "metrics": [],
        "branches": [],
        "warnings": [],
        "floatingComponents": floating,
        "reachable": {"positiveSide": [], "negativeSide": []},
    }


def build_graph(
    placed_components: list[dict[str, Any]],
    library: dict[str, dict[str, Any]],
    battery_instance_id: str,
) -> dict[str, list[Edge]]:
    graph: dict[str, list[Edge]] = {}
    for component in placed_components:
        from_node = component["fromNode"]
        to_node = component["toNode"]
        graph.setdefault(from_node, [])
        graph.setdefault(to_node, [])

        if component["instanceId"] == battery_instance_id:
            continue
        if component["componentId"] == "switch" and not switch_closed(component):
            continue

        definition = library[component["componentId"]]
        graph[from_node].append(Edge(component=component, definition=definition, next_node=to_node, direction=1))
        graph[to_node].append(Edge(component=component, definition=definition, next_node=from_node, direction=-1))
    return graph


def enumerate_paths(
    graph: dict[str, list[Edge]],
    start_node: str,
    end_node: str,
    max_depth: int,
) -> list[list[dict[str, Any]]]:
    paths: list[list[dict[str, Any]]] = []

    def walk(
        node: str,
        visited_nodes: set[str],
        used_components: set[str],
        steps: list[dict[str, Any]],
    ) -> None:
        if len(steps) > max_depth:
            return
        if node == end_node and steps:
            paths.append([dict(step) for step in steps])
            return

        for edge in graph.get(node, []):
            instance_id = edge.component["instanceId"]
            if edge.next_node in visited_nodes or instance_id in used_components:
                continue

            steps.append(
                {
                    "instanceId": instance_id,
                    "componentId": edge.component["componentId"],
                    "name": edge.component["name"],
                    "fromNode": node,
                    "toNode": edge.next_node,
                    "direction": edge.direction,
                    "parameters": edge.component["parameters"],
                    "state": edge.component["state"],
                }
            )
            walk(
                edge.next_node,
                visited_nodes | {edge.next_node},
                used_components | {instance_id},
                steps,
            )
            steps.pop()

    walk(start_node, {start_node}, set(), [])
    return dedupe_paths(paths)


def dedupe_paths(paths: list[list[dict[str, Any]]]) -> list[list[dict[str, Any]]]:
    seen: set[tuple[str, ...]] = set()
    unique: list[list[dict[str, Any]]] = []
    for path in paths:
        signature = tuple(
            f"{step['instanceId']}:{step['fromNode']}->{step['toNode']}"
            for step in path
        )
        if signature in seen:
            continue
        seen.add(signature)
        unique.append(path)
    return unique


def summarize_branch(path: list[dict[str, Any]], source_voltage: float, index: int) -> dict[str, Any]:
    resistance = 0.0
    forward_drop = 0.0
    reasons: list[str] = []
    conducts = True
    has_load = False
    contains_led = False

    for step in path:
        component_id = step["componentId"]
        parameters = step["parameters"]
        direction = step["direction"]

        if component_id == "led":
            contains_led = True
            if direction < 0:
                conducts = False
                reasons.append("LED orientation is reversed on this branch.")
            else:
                forward_drop += number_from(parameters.get("forwardVoltage"), 2.0)
                resistance += number_from(parameters.get("resistance"), 180.0)
                has_load = True
            continue

        if component_id in {"lamp", "resistor", "fuse"}:
            resistance += component_resistance(step)
            if component_id == "lamp":
                has_load = True
            continue

        if component_id == "wire":
            resistance += component_resistance(step)
            continue

        if component_id == "switch":
            continue

    current = 0.0
    short_circuit = False

    if not conducts:
        reasons.append("This branch cannot conduct because at least one directional rule fails.")
    elif source_voltage <= forward_drop + EPSILON:
        reasons.append("Source voltage is not enough to overcome the branch forward drop.")
    else:
        available_voltage = max(source_voltage - forward_drop, 0.0)
        if resistance <= SHORT_RESISTANCE_THRESHOLD and not has_load and not contains_led:
            short_circuit = True
            current = available_voltage / max(resistance, EPSILON)
            reasons.append("The branch has almost no effective load, so it behaves like a short.")
        else:
            current = available_voltage / max(resistance, EPSILON)
            if current > EPSILON:
                reasons.append("A complete powered branch exists from battery positive to battery negative.")
            else:
                reasons.append("The branch closes geometrically, but its calculated current is near zero.")

    component_names = [step["name"] for step in path]
    component_ids = [step["instanceId"] for step in path]
    path_nodes = [path[0]["fromNode"], *[step["toNode"] for step in path]]

    return {
        "label": f"Branch {index}",
        "pathNodes": path_nodes,
        "componentIds": component_ids,
        "componentNames": component_names,
        "conducts": current > EPSILON and conducts,
        "current": round(current, 6),
        "resistance": round(resistance, 6),
        "forwardVoltage": round(forward_drop, 6),
        "shortCircuit": short_circuit,
        "explanation": " ".join(reasons) if reasons else "No explanation available.",
    }


def detect_floating_components(
    placed_components: list[dict[str, Any]],
    branches: list[dict[str, Any]],
) -> list[str]:
    used: set[str] = set()
    for branch in branches:
        used.update(branch["componentIds"])
    return [
        item["instanceId"]
        for item in placed_components
        if item["componentId"] != "battery" and item["instanceId"] not in used
    ]


def summarize_reachability(
    graph: dict[str, list[Edge]],
    positive_node: str,
    negative_node: str,
) -> dict[str, list[str]]:
    return {
        "positiveSide": sorted(reachable_nodes(graph, positive_node)),
        "negativeSide": sorted(reachable_nodes(graph, negative_node)),
    }


def reachable_nodes(graph: dict[str, list[Edge]], start_node: str) -> set[str]:
    seen = {start_node}
    stack = [start_node]
    while stack:
        node = stack.pop()
        for edge in graph.get(node, []):
            if edge.next_node in seen:
                continue
            seen.add(edge.next_node)
            stack.append(edge.next_node)
    return seen


def validate_level(
    level: dict[str, Any],
    placed_components: list[dict[str, Any]],
    analysis: dict[str, Any],
) -> dict[str, Any]:
    component_map = {item["instanceId"]: item for item in placed_components}
    component_types = count_component_types(placed_components)
    branches = analysis.get("branches", [])
    conducting = [branch for branch in branches if branch.get("conducts")]

    pass_items: list[str] = []
    fail_items: list[str] = []
    error_components: set[str] = set()
    error_nodes: set[str] = set()
    stage_checks: list[dict[str, Any]] = []

    def add_stage(label: str, passed: bool, detail: str) -> None:
        stage_checks.append({"label": label, "passed": passed, "detail": detail})
        if passed:
            pass_items.append(detail)
        else:
            fail_items.append(detail)

    ensure_required_types(level, component_types, add_stage)

    if analysis.get("battery") is None:
        fail_items.append("A single battery must be placed before backend analysis can succeed.")
        return finalize_validation(False, fail_items, pass_items, error_components, error_nodes, stage_checks)

    objective = level["objective"]

    if objective == "closed-lamp-loop":
        validate_lamp_loop(placed_components, conducting, component_map, error_components, error_nodes, add_stage)
    elif objective == "resistor-led-loop":
        validate_resistor_led(placed_components, branches, conducting, component_map, error_components, error_nodes, add_stage)
    elif objective == "switch-controls-resistor-led":
        validate_switch_led(placed_components, branches, conducting, component_map, error_components, error_nodes, add_stage)
    elif objective == "parallel-loads":
        validate_parallel_loads(placed_components, conducting, component_map, error_components, error_nodes, add_stage)
    elif objective == "fuse-protection":
        validate_fuse_level(placed_components, branches, conducting, component_map, error_components, error_nodes, add_stage)
    else:
        add_stage("Objective", False, f"Unsupported objective: {objective}")

    if analysis.get("status") == "short":
        fail_items.append("A short-circuit branch exists. Remove the near-zero-resistance bypass.")
        error_components.update(short_branch_components(branches))

    for floating in analysis.get("floatingComponents", []):
        mark_component(component_map, floating, error_components, error_nodes)

    passed = not fail_items
    summary = level["successText"] if passed else build_failure_summary(level, fail_items)
    return finalize_validation(passed, fail_items, pass_items, error_components, error_nodes, stage_checks, summary)


def ensure_required_types(
    level: dict[str, Any],
    component_types: dict[str, int],
    add_stage,
) -> None:
    for component_id in level.get("inventory", {}):
        if component_id == "wire":
            continue
        present = component_types.get(component_id, 0) > 0
        add_stage(
            f"Contains {component_id}",
            present,
            f"{component_id} {'is placed' if present else 'is still missing'}.",
        )


def validate_lamp_loop(
    placed_components: list[dict[str, Any]],
    conducting: list[dict[str, Any]],
    component_map: dict[str, dict[str, Any]],
    error_components: set[str],
    error_nodes: set[str],
    add_stage,
) -> None:
    lamp = first_component(placed_components, "lamp")
    powered_branch = next((branch for branch in conducting if contains_component_type(branch, component_map, "lamp")), None)
    add_stage(
        "Closed loop",
        bool(conducting),
        "A full source-to-source loop exists." if conducting else "No powered loop reaches battery negative yet.",
    )
    add_stage(
        "Lamp on main path",
        powered_branch is not None,
        "The lamp is on a powered branch." if powered_branch else "The lamp is not on any powered branch.",
    )
    if lamp and powered_branch is None:
        mark_component(component_map, lamp["instanceId"], error_components, error_nodes)


def validate_resistor_led(
    placed_components: list[dict[str, Any]],
    branches: list[dict[str, Any]],
    conducting: list[dict[str, Any]],
    component_map: dict[str, dict[str, Any]],
    error_components: set[str],
    error_nodes: set[str],
    add_stage,
) -> None:
    resistor = first_component(placed_components, "resistor")
    led = first_component(placed_components, "led")

    target_branch = next(
        (
            branch
            for branch in conducting
            if ordered_types(branch, component_map, ["resistor", "led"])
        ),
        None,
    )
    bypass_branch = next(
        (
            branch
            for branch in conducting
            if contains_component_type(branch, component_map, "led")
            and not contains_component_type(branch, component_map, "resistor")
        ),
        None,
    )
    add_stage(
        "Powered LED loop",
        any(contains_component_type(branch, component_map, "led") for branch in conducting),
        "The LED belongs to a powered loop."
        if any(contains_component_type(branch, component_map, "led") for branch in conducting)
        else "The LED still does not return to battery negative through a powered loop.",
    )
    add_stage(
        "Resistor before LED",
        target_branch is not None,
        "The resistor is placed before the LED on the main path."
        if target_branch
        else "The resistor is not in series before the LED.",
    )
    add_stage(
        "No resistor bypass",
        bypass_branch is None,
        "No powered branch reaches the LED without the resistor."
        if bypass_branch is None
        else "A powered branch reaches the LED without passing through the resistor.",
    )

    if resistor and target_branch is None:
        mark_component(component_map, resistor["instanceId"], error_components, error_nodes)
    if led and target_branch is None:
        mark_component(component_map, led["instanceId"], error_components, error_nodes)
    if bypass_branch:
        for instance_id in bypass_branch["componentIds"]:
            mark_component(component_map, instance_id, error_components, error_nodes)

    reversed_led_branch = next(
        (
            branch
            for branch in branches
            if contains_component_type(branch, component_map, "led")
            and "reversed" in branch["explanation"]
        ),
        None,
    )
    if reversed_led_branch and led:
        add_stage("LED orientation", False, "The LED is reversed on at least one attempted branch.")
        mark_component(component_map, led["instanceId"], error_components, error_nodes)
    else:
        add_stage("LED orientation", True, "No reversed LED branch is currently active.")


def validate_switch_led(
    placed_components: list[dict[str, Any]],
    branches: list[dict[str, Any]],
    conducting: list[dict[str, Any]],
    component_map: dict[str, dict[str, Any]],
    error_components: set[str],
    error_nodes: set[str],
    add_stage,
) -> None:
    switch = first_component(placed_components, "switch")
    resistor = first_component(placed_components, "resistor")
    led = first_component(placed_components, "led")

    target_branch = next(
        (
            branch
            for branch in conducting
            if ordered_types(branch, component_map, ["switch", "resistor", "led"])
        ),
        None,
    )
    bypass_switch = next(
        (
            branch
            for branch in conducting
            if contains_component_type(branch, component_map, "led")
            and not contains_component_type(branch, component_map, "switch")
        ),
        None,
    )
    bypass_resistor = next(
        (
            branch
            for branch in conducting
            if contains_component_type(branch, component_map, "led")
            and not contains_component_type(branch, component_map, "resistor")
        ),
        None,
    )

    add_stage(
        "Controlled LED loop",
        target_branch is not None,
        "The powered branch passes through switch, resistor and LED in order."
        if target_branch
        else "The main LED branch does not pass through switch -> resistor -> LED in order.",
    )
    add_stage(
        "No switch bypass",
        bypass_switch is None,
        "No branch can reach the LED without the switch."
        if bypass_switch is None
        else "A branch can power the LED while bypassing the switch.",
    )
    add_stage(
        "No resistor bypass",
        bypass_resistor is None,
        "No branch can reach the LED without the resistor."
        if bypass_resistor is None
        else "A branch can power the LED while bypassing the resistor.",
    )

    for component in (switch, resistor, led):
        if component and target_branch is None:
            mark_component(component_map, component["instanceId"], error_components, error_nodes)
    for bad_branch in (bypass_switch, bypass_resistor):
        if bad_branch:
            for instance_id in bad_branch["componentIds"]:
                mark_component(component_map, instance_id, error_components, error_nodes)

    if switch:
        add_stage(
            "Switch state",
            switch_closed(switch),
            "The switch is closed, so the backend can test the powered branch."
            if switch_closed(switch)
            else "The switch is open, so no powered LED branch can pass through it.",
        )
        if not switch_closed(switch):
            mark_component(component_map, switch["instanceId"], error_components, error_nodes)


def validate_parallel_loads(
    placed_components: list[dict[str, Any]],
    conducting: list[dict[str, Any]],
    component_map: dict[str, dict[str, Any]],
    error_components: set[str],
    error_nodes: set[str],
    add_stage,
) -> None:
    load_components = [item for item in placed_components if item["componentId"] in {"lamp", "led"}]
    branch_load_sets = [load_instances(branch, component_map) for branch in conducting]
    powered_loads = set().union(*branch_load_sets) if branch_load_sets else set()
    independent_branches = [loads for loads in branch_load_sets if len(loads) == 1]
    series_branch = next((loads for loads in branch_load_sets if len(loads) >= 2), None)

    add_stage(
        "Two powered branches",
        len(independent_branches) >= 2,
        "Two independent powered load branches exist."
        if len(independent_branches) >= 2
        else "The backend cannot find two independent powered branches yet.",
    )
    add_stage(
        "Each load is powered",
        len(powered_loads) >= 2,
        "Both loads are part of powered branches."
        if len(powered_loads) >= 2
        else "At least one load still does not belong to a powered branch.",
    )
    add_stage(
        "No series chain",
        series_branch is None,
        "The loads are not trapped in one single series branch."
        if series_branch is None
        else "At least one branch contains both loads in series.",
    )

    for load in load_components:
        if load["instanceId"] not in powered_loads:
            mark_component(component_map, load["instanceId"], error_components, error_nodes)
    if series_branch:
        for instance_id in series_branch:
            mark_component(component_map, instance_id, error_components, error_nodes)


def validate_fuse_level(
    placed_components: list[dict[str, Any]],
    branches: list[dict[str, Any]],
    conducting: list[dict[str, Any]],
    component_map: dict[str, dict[str, Any]],
    error_components: set[str],
    error_nodes: set[str],
    add_stage,
) -> None:
    switch = first_component(placed_components, "switch")
    fuse = first_component(placed_components, "fuse")
    lamp = first_component(placed_components, "lamp")

    target_branch = next(
        (
            branch
            for branch in conducting
            if ordered_types(branch, component_map, ["switch", "fuse", "lamp"])
        ),
        None,
    )
    bypass_switch = next(
        (
            branch
            for branch in conducting
            if contains_component_type(branch, component_map, "lamp")
            and not contains_component_type(branch, component_map, "switch")
        ),
        None,
    )
    bypass_fuse = next(
        (
            branch
            for branch in conducting
            if contains_component_type(branch, component_map, "lamp")
            and not contains_component_type(branch, component_map, "fuse")
        ),
        None,
    )

    add_stage(
        "Protected lamp loop",
        target_branch is not None,
        "The powered branch passes through switch -> fuse -> lamp."
        if target_branch
        else "The lamp branch does not pass through switch -> fuse -> lamp in order.",
    )
    add_stage(
        "No switch bypass",
        bypass_switch is None,
        "No powered branch bypasses the switch."
        if bypass_switch is None
        else "A powered branch reaches the lamp without the switch.",
    )
    add_stage(
        "No fuse bypass",
        bypass_fuse is None,
        "No powered branch bypasses the fuse."
        if bypass_fuse is None
        else "A powered branch reaches the lamp without the fuse.",
    )

    for component in (switch, fuse, lamp):
        if component and target_branch is None:
            mark_component(component_map, component["instanceId"], error_components, error_nodes)
    for bad_branch in (bypass_switch, bypass_fuse):
        if bad_branch:
            for instance_id in bad_branch["componentIds"]:
                mark_component(component_map, instance_id, error_components, error_nodes)

    if switch:
        add_stage(
            "Switch state",
            switch_closed(switch),
            "The switch is closed and the protection path can be tested."
            if switch_closed(switch)
            else "The switch is open, so the protection branch is cut off.",
        )
        if not switch_closed(switch):
            mark_component(component_map, switch["instanceId"], error_components, error_nodes)


def finalize_validation(
    passed: bool,
    fail_items: list[str],
    pass_items: list[str],
    error_components: set[str],
    error_nodes: set[str],
    stage_checks: list[dict[str, Any]],
    summary: str | None = None,
) -> dict[str, Any]:
    return {
        "passed": passed,
        "summary": summary or ("Validation passed." if passed else "Validation failed."),
        "passItems": pass_items,
        "failItems": fail_items,
        "errorComponents": sorted(error_components),
        "errorNodes": sorted(error_nodes),
        "stageChecks": stage_checks,
    }


def build_failure_summary(level: dict[str, Any], fail_items: list[str]) -> str:
    if not fail_items:
        return level["successText"]
    first_issue = fail_items[0]
    return f"{level['title']} is not complete yet. First blocking issue: {first_issue}"


def short_branch_components(branches: list[dict[str, Any]]) -> set[str]:
    flagged: set[str] = set()
    for branch in branches:
        if branch.get("shortCircuit"):
            flagged.update(branch.get("componentIds", []))
    return flagged


def count_component_types(placed_components: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for component in placed_components:
        counts[component["componentId"]] = counts.get(component["componentId"], 0) + 1
    return counts


def first_component(placed_components: list[dict[str, Any]], component_id: str) -> dict[str, Any] | None:
    return next((item for item in placed_components if item["componentId"] == component_id), None)


def ordered_types(
    branch: dict[str, Any],
    component_map: dict[str, dict[str, Any]],
    required_order: list[str],
) -> bool:
    sequence = [
        component_map[instance_id]["componentId"]
        for instance_id in branch["componentIds"]
        if instance_id in component_map
    ]
    pointer = 0
    for component_id in sequence:
        if component_id == required_order[pointer]:
            pointer += 1
            if pointer == len(required_order):
                return True
    return False


def contains_component_type(
    branch: dict[str, Any],
    component_map: dict[str, dict[str, Any]],
    component_id: str,
) -> bool:
    return any(
        component_map.get(instance_id, {}).get("componentId") == component_id
        for instance_id in branch["componentIds"]
    )


def load_instances(branch: dict[str, Any], component_map: dict[str, dict[str, Any]]) -> set[str]:
    return {
        instance_id
        for instance_id in branch["componentIds"]
        if component_map.get(instance_id, {}).get("componentId") in {"lamp", "led"}
    }


def mark_component(
    component_map: dict[str, dict[str, Any]],
    instance_id: str,
    error_components: set[str],
    error_nodes: set[str],
) -> None:
    component = component_map.get(instance_id)
    if component is None:
        return
    error_components.add(instance_id)
    error_nodes.add(component["fromNode"])
    error_nodes.add(component["toNode"])


def switch_closed(component: dict[str, Any]) -> bool:
    return bool(component.get("state", {}).get("closed", component.get("parameters", {}).get("closed", True)))


def component_resistance(step: dict[str, Any]) -> float:
    return max(number_from(step["parameters"].get("resistance"), 0.001), EPSILON)


def number_param(component: dict[str, Any], key: str, default: float) -> float:
    return number_from(component.get("parameters", {}).get(key), default)


def number_from(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def format_number(value: float) -> str:
    text = f"{value:.4f}"
    return text.rstrip("0").rstrip(".") or "0"


def find_level(level_id: Any) -> dict[str, Any] | None:
    return next((item for item in LEVELS if item["id"] == level_id), None)
