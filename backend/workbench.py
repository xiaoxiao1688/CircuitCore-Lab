from __future__ import annotations

from typing import Any

from .models import AnalysisRequest, Probe, as_float


def normalize_analysis_request(payload: dict[str, Any]) -> AnalysisRequest:
    mode = str(payload.get("mode") or "dc_operating_point")
    return AnalysisRequest(
        mode=mode,
        transient_stop_time=max(as_float(payload.get("transientStopTime"), 0.01), 1e-6),
        transient_step_time=max(as_float(payload.get("transientStepTime"), 0.001), 1e-7),
    )


def normalize_probes(raw_probes: list[dict[str, Any]]) -> list[Probe]:
    probes: list[Probe] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_probes):
        probe_id = str(raw.get("probeId") or f"probe-{index + 1}")
        if probe_id in seen_ids:
            raise ValueError(f"Duplicate probe id: {probe_id}")
        seen_ids.add(probe_id)

        probe_type = str(raw.get("probeType") or "node_voltage")
        target_kind = str(raw.get("targetKind") or ("node" if probe_type == "node_voltage" else "component"))
        target_id = str(raw.get("targetId") or "")
        if not target_id:
            raise ValueError(f"Probe {probe_id} is missing a target.")
        label = str(raw.get("label") or target_id)
        probes.append(
            Probe(
                probe_id=probe_id,
                probe_type=probe_type,
                target_kind=target_kind,
                target_id=target_id,
                label=label,
            )
        )
    return probes
