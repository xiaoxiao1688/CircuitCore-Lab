from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class BoardNode:
    id: str
    label: str
    x: int
    y: int

    def to_payload(self) -> dict[str, Any]:
        return {"id": self.id, "label": self.label, "x": self.x, "y": self.y}


@dataclass(frozen=True)
class ComponentDefinition:
    id: str
    name: str
    symbol: str
    model: str
    description: str
    default_parameters: dict[str, Any] = field(default_factory=dict)

    def to_payload(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "symbol": self.symbol,
            "model": self.model,
            "description": self.description,
            "defaultParameters": dict(self.default_parameters),
        }


@dataclass
class Placement:
    instance_id: str
    component_id: str
    from_node: str
    to_node: str
    parameters: dict[str, Any]
    state: dict[str, Any]


@dataclass
class Probe:
    probe_id: str
    probe_type: str
    target_kind: str
    target_id: str
    label: str


@dataclass
class AnalysisRequest:
    mode: str
    transient_stop_time: float
    transient_step_time: float


@dataclass
class NetlistElement:
    instance_id: str
    component_id: str
    name: str
    model: str
    node_a: str
    node_b: str
    parameters: dict[str, Any]
    state: dict[str, Any]


def as_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)
