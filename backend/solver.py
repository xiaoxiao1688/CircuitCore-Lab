from __future__ import annotations

from typing import Any

from .models import as_float
from .spice_builder import EPSILON, build_circuit_for_spice, nets_used_by_elements, waveform_scalar


def solve_dc(netlist: dict[str, Any]) -> dict[str, Any]:
    try:
        return solve_dc_with_pyspice(netlist)
    except Exception as error:
        fallback = solve_dc_manually(netlist)
        fallback["engine"] = "manual-fallback"
        fallback["engineDetail"] = f"PySpice/ngspice unavailable for this solve: {error}"
        fallback["metrics"] = [
            {"label": "Solver engine", "value": "manual-fallback"} if metric["label"] == "Solver engine" else metric
            for metric in fallback["metrics"]
        ]
        return fallback


def solve_dc_with_pyspice(netlist: dict[str, Any]) -> dict[str, Any]:
    context = build_circuit_for_spice(netlist, include_dynamic=False)
    elements = context["elements"]
    ground_net = context["groundNet"]
    active_nets = context["activeNets"]
    source_branch_lookup = context["sourceBranchLookup"]
    voltage_sources = [element for element in elements if element["model"] in {"voltage_source", "pulse_voltage_source"}]

    simulator = context["circuit"].simulator()
    analysis = simulator.operating_point()

    voltages = {ground_net: 0.0}
    for net in netlist["nets"]:
        net_id = net["id"]
        if net_id == ground_net:
            continue
        if net_id not in active_nets:
            continue
        waveform = analysis.nodes[str(net_id.lower())]
        voltages[net_id] = waveform_scalar(waveform)

    branches = []
    total_source_current = 0.0
    for element in netlist["elements"]:
        branch = summarize_branch(
            element=element,
            voltages=voltages,
            source_current_lookup={
                instance_id: waveform_scalar(analysis.branches[branch_name])
                for instance_id, branch_name in source_branch_lookup.items()
            },
        )
        branches.append(branch)
        if element["model"] == "voltage_source" and branch["current"] is not None:
            total_source_current += abs(branch["current"])

    equivalent_resistance = None
    if len(voltage_sources) == 1:
        source_voltage = dc_source_value(voltage_sources[0])
        if total_source_current > EPSILON:
            equivalent_resistance = abs(source_voltage / total_source_current)

    node_payload = [
        {
            "netId": net["id"],
            "memberNodes": net["memberNodes"],
            "voltage": round(voltages[net["id"]], 6) if net["id"] in voltages else None,
        }
        for net in netlist["nets"]
    ]

    metrics = [
        {"label": "Solver engine", "value": "pyspice-ngspice"},
        {"label": "Active nets", "value": str(len(active_nets))},
        {"label": "Board nets", "value": str(len(netlist["nets"]))},
        {"label": "Solved branches", "value": str(len([item for item in branches if item["current"] is not None]))},
        {"label": "Source current", "value": f"{format_number(total_source_current)} A"},
        {"label": "Equivalent resistance", "value": f"{format_number(equivalent_resistance)} ohm" if equivalent_resistance is not None else "n/a"},
    ]

    return {
        "solved": True,
        "reason": "DC steady-state solution completed with PySpice/ngspice.",
        "engine": "pyspice-ngspice",
        "engineDetail": f"Primary source negative net {ground_net} was mapped to SPICE ground.",
        "groundNet": ground_net,
        "nodeVoltages": node_payload,
        "branchResults": branches,
        "metrics": metrics,
    }


def solve_dc_manually(netlist: dict[str, Any]) -> dict[str, Any]:
    elements = [element for element in netlist["elements"] if element["solverRole"] in {"source", "load", "approx-load"}]
    voltage_sources = [element for element in elements if element["model"] in {"voltage_source", "pulse_voltage_source"}]
    if not voltage_sources:
        return empty_solution("No voltage source is present.", engine="manual")

    active_nets = nets_used_by_elements(elements)
    nets = [net["id"] for net in netlist["nets"] if net["id"] in active_nets]
    ground_net = voltage_sources[0]["nodeB"]
    unknown_nets = [net_id for net_id in nets if net_id != ground_net]
    node_index = {net_id: index for index, net_id in enumerate(unknown_nets)}
    source_index = {element["instanceId"]: len(unknown_nets) + index for index, element in enumerate(voltage_sources)}
    size = len(unknown_nets) + len(voltage_sources)

    matrix = [[0.0 for _ in range(size)] for _ in range(size)]
    vector = [0.0 for _ in range(size)]

    for element in elements:
        if element["model"] in {"resistor", "led"}:
            stamp_resistor(matrix, node_index, element)
        elif element["model"] == "voltage_source":
            stamp_voltage_source(matrix, vector, node_index, source_index, element)

    solved, solution_vector, reason = gaussian_solve(matrix, vector)
    if not solved:
        return {
            "solved": False,
            "reason": reason,
            "engine": "manual",
            "engineDetail": "Manual MNA fallback could not solve the circuit matrix.",
            "groundNet": ground_net,
            "nodeVoltages": [],
            "branchResults": [],
            "metrics": [{"label": "Solver engine", "value": "manual"}],
        }

    voltages = {ground_net: 0.0}
    for net_id, index in node_index.items():
        voltages[net_id] = solution_vector[index]

    source_currents = {
        instance_id: solution_vector[index]
        for instance_id, index in source_index.items()
    }

    branches = []
    total_source_current = 0.0
    for element in netlist["elements"]:
        branch = summarize_branch(element, voltages, source_currents)
        branches.append(branch)
        if element["model"] == "voltage_source" and branch["current"] is not None:
            total_source_current += abs(branch["current"])

    equivalent_resistance = None
    if len(voltage_sources) == 1:
        source_voltage = dc_source_value(voltage_sources[0])
        if total_source_current > EPSILON:
            equivalent_resistance = abs(source_voltage / total_source_current)

    node_payload = [
        {
            "netId": net["id"],
            "memberNodes": net["memberNodes"],
            "voltage": round(voltages[net["id"]], 6) if net["id"] in voltages else None,
        }
        for net in netlist["nets"]
    ]

    metrics = [
        {"label": "Solver engine", "value": "manual"},
        {"label": "Active nets", "value": str(len(active_nets))},
        {"label": "Board nets", "value": str(len(netlist["nets"]))},
        {"label": "Solved branches", "value": str(len([item for item in branches if item["current"] is not None]))},
        {"label": "Source current", "value": f"{format_number(total_source_current)} A"},
        {"label": "Equivalent resistance", "value": f"{format_number(equivalent_resistance)} ohm" if equivalent_resistance is not None else "n/a"},
    ]

    return {
        "solved": True,
        "reason": "DC steady-state solution completed with the built-in solver.",
        "engine": "manual",
        "engineDetail": "Built-in modified nodal analysis fallback was used.",
        "groundNet": ground_net,
        "nodeVoltages": node_payload,
        "branchResults": branches,
        "metrics": metrics,
    }


def empty_solution(reason: str, engine: str) -> dict[str, Any]:
    return {
        "solved": False,
        "reason": reason,
        "engine": engine,
        "engineDetail": "",
        "groundNet": None,
        "nodeVoltages": [],
        "branchResults": [],
        "metrics": [{"label": "Solver engine", "value": engine}],
    }


def stamp_resistor(matrix: list[list[float]], node_index: dict[str, int], element: dict[str, Any]) -> None:
    resistance = max(as_float(element["parameters"].get("resistance"), 1.0), EPSILON)
    conductance = 1.0 / resistance
    node_a = element["nodeA"]
    node_b = element["nodeB"]
    index_a = node_index.get(node_a)
    index_b = node_index.get(node_b)

    if index_a is not None:
        matrix[index_a][index_a] += conductance
    if index_b is not None:
        matrix[index_b][index_b] += conductance
    if index_a is not None and index_b is not None:
        matrix[index_a][index_b] -= conductance
        matrix[index_b][index_a] -= conductance


def stamp_voltage_source(
    matrix: list[list[float]],
    vector: list[float],
    node_index: dict[str, int],
    source_index: dict[str, int],
    element: dict[str, Any],
) -> None:
    node_a = element["nodeA"]
    node_b = element["nodeB"]
    row = source_index[element["instanceId"]]
    index_a = node_index.get(node_a)
    index_b = node_index.get(node_b)

    if index_a is not None:
        matrix[index_a][row] += 1.0
        matrix[row][index_a] += 1.0
    if index_b is not None:
        matrix[index_b][row] -= 1.0
        matrix[row][index_b] -= 1.0

    vector[row] += dc_source_value(element)


def dc_source_value(element: dict[str, Any]) -> float:
    if element["model"] == "pulse_voltage_source":
        return as_float(element["parameters"].get("initialVoltage"), 0.0)
    return as_float(element["parameters"].get("voltage"), 5.0)


def gaussian_solve(matrix: list[list[float]], vector: list[float]) -> tuple[bool, list[float], str]:
    size = len(vector)
    if size == 0:
        return False, [], "Empty equation system."

    augmented = [row[:] + [vector[index]] for index, row in enumerate(matrix)]

    for pivot in range(size):
        pivot_row = max(range(pivot, size), key=lambda row: abs(augmented[row][pivot]))
        if abs(augmented[pivot_row][pivot]) < EPSILON:
            return False, [], "Circuit matrix is singular. The network is likely open, floating, or underconstrained."
        if pivot_row != pivot:
            augmented[pivot], augmented[pivot_row] = augmented[pivot_row], augmented[pivot]

        pivot_value = augmented[pivot][pivot]
        for column in range(pivot, size + 1):
            augmented[pivot][column] /= pivot_value

        for row in range(size):
            if row == pivot:
                continue
            factor = augmented[row][pivot]
            if abs(factor) < EPSILON:
                continue
            for column in range(pivot, size + 1):
                augmented[row][column] -= factor * augmented[pivot][column]

    solution = [augmented[row][size] for row in range(size)]
    return True, solution, "ok"


def summarize_branch(
    element: dict[str, Any],
    voltages: dict[str, float],
    source_current_lookup: dict[str, float],
) -> dict[str, Any]:
    node_a = element["nodeA"]
    node_b = element["nodeB"]
    voltage_a = voltages.get(node_a, 0.0)
    voltage_b = voltages.get(node_b, 0.0)
    voltage_drop = voltage_a - voltage_b
    current: float | None
    power: float | None

    if element["model"] in {"resistor", "led"}:
        resistance = max(as_float(element["parameters"].get("resistance"), 1.0), EPSILON)
        current = voltage_drop / resistance
        power = voltage_drop * current
    elif element["model"] in {"voltage_source", "pulse_voltage_source"}:
        current = source_current_lookup.get(element["instanceId"])
        power = voltage_drop * current if current is not None else None
    else:
        current = None
        power = None

    return {
        "instanceId": element["instanceId"],
        "name": element["name"],
        "model": element["model"],
        "nodeA": node_a,
        "nodeB": node_b,
        "voltageDrop": round(voltage_drop, 6),
        "current": round(current, 6) if current is not None else None,
        "power": round(power, 6) if power is not None else None,
        "solverRole": element["solverRole"],
    }


def format_number(value: float | None) -> str:
    if value is None:
        return "n/a"
    text = f"{value:.6f}"
    return text.rstrip("0").rstrip(".") or "0"
