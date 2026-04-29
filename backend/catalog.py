from __future__ import annotations

from .models import BoardNode, ComponentDefinition


APP_TITLE = "CircuitCore Workbench"
APP_DESCRIPTION = "A backend-first DC circuit workbench. The browser places parts. Python owns netlist building, solving, and diagnostics."
SOLVER_NOTES = [
    "This version solves steady-state DC networks.",
    "The backend now tries PySpice/ngspice first and falls back to the built-in DC solver only if SPICE execution fails.",
    "Wires and closed switches are treated as ideal conductors and collapse into one net.",
    "Lamp, resistor, and fuse are solved as resistive elements.",
    "LED is currently approximated as a resistive directional load placeholder and is not yet a full nonlinear diode model.",
]
ANALYSIS_MODES = [
    {
        "id": "dc_operating_point",
        "name": "DC Operating Point",
        "description": "Solve node voltages and branch currents for the current steady-state circuit.",
        "ready": True,
    },
    {
        "id": "transient_preview",
        "name": "Transient",
        "description": "Run time-domain simulation and return probe waveform samples.",
        "ready": True,
    },
]
PROBE_LIBRARY = [
    {
        "id": "node_voltage",
        "name": "Node Voltage Probe",
        "targetKind": "node",
        "description": "Measure the solved voltage of one board node through its electrical net.",
    },
    {
        "id": "branch_current",
        "name": "Branch Current Probe",
        "targetKind": "component",
        "description": "Reserve a current readout for one branch component.",
    },
]


BOARD_NODES = [
    BoardNode("N1", "N1", 90, 90),
    BoardNode("N2", "N2", 290, 90),
    BoardNode("N3", "N3", 490, 90),
    BoardNode("N4", "N4", 690, 90),
    BoardNode("N5", "N5", 90, 320),
    BoardNode("N6", "N6", 290, 320),
    BoardNode("N7", "N7", 490, 320),
    BoardNode("N8", "N8", 690, 320),
]


COMPONENT_LIBRARY = [
    ComponentDefinition(
        id="battery",
        name="Battery",
        symbol="+/-",
        model="voltage_source",
        description="Ideal DC source. First node is positive, second node is negative.",
        default_parameters={"voltage": 5.0},
    ),
    ComponentDefinition(
        id="pulse_source",
        name="Pulse Source",
        symbol="VP",
        model="pulse_voltage_source",
        description="Transient source with initial level, pulsed level, delay, width, and period.",
        default_parameters={
            "initialVoltage": 0.0,
            "pulsedVoltage": 5.0,
            "delayTime": 1e-3,
            "riseTime": 1e-6,
            "fallTime": 1e-6,
            "pulseWidth": 5e-3,
            "period": 10e-3,
        },
    ),
    ComponentDefinition(
        id="wire",
        name="Wire",
        symbol="W",
        model="wire",
        description="Ideal conductor used to join two board nodes into one electrical net.",
        default_parameters={},
    ),
    ComponentDefinition(
        id="switch",
        name="Switch",
        symbol="S",
        model="switch",
        description="Open switch breaks the path. Closed switch behaves like an ideal wire.",
        default_parameters={"closed": True},
    ),
    ComponentDefinition(
        id="resistor",
        name="Resistor",
        symbol="R",
        model="resistor",
        description="Linear resistor in ohms.",
        default_parameters={"resistance": 220.0},
    ),
    ComponentDefinition(
        id="lamp",
        name="Lamp",
        symbol="L",
        model="resistor",
        description="Simple lamp modeled as a resistive load.",
        default_parameters={"resistance": 120.0},
    ),
    ComponentDefinition(
        id="fuse",
        name="Fuse",
        symbol="F",
        model="resistor",
        description="Small series resistance placeholder for protection studies.",
        default_parameters={"resistance": 0.3},
    ),
    ComponentDefinition(
        id="capacitor",
        name="Capacitor",
        symbol="C",
        model="capacitor",
        description="Dynamic storage element for RC transient studies.",
        default_parameters={"capacitance": 1e-6, "initialVoltage": 0.0},
    ),
    ComponentDefinition(
        id="led",
        name="LED",
        symbol="LED",
        model="led",
        description="Placeholder directional load. Full nonlinear diode solving is planned, not finished.",
        default_parameters={"resistance": 180.0, "forwardVoltage": 2.0},
    ),
]


def board_payload() -> list[dict]:
    return [node.to_payload() for node in BOARD_NODES]


def component_payload() -> list[dict]:
    return [component.to_payload() for component in COMPONENT_LIBRARY]


def component_lookup() -> dict[str, ComponentDefinition]:
    return {component.id: component for component in COMPONENT_LIBRARY}


def valid_node_ids() -> set[str]:
    return {node.id for node in BOARD_NODES}
