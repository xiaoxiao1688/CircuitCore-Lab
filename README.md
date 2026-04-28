# CircuitCore Workbench

This repo is a backend-first circuit workbench with a thin browser UI on top.

The design priority is electrical analysis first, not canvas editing first:

- compile board placements into a normalized netlist
- collapse ideal conductors into electrical nets
- solve steady-state DC with PySpice/ngspice when available
- fall back to the built-in modified nodal analysis solver when the SPICE path is unavailable
- run sampled transient analysis for pulse and RC-style circuits
- bind node-voltage and branch-current probes back into frontend-friendly payloads
- surface engineering diagnostics such as floating parts, bypassed loads, open switches, and near-short conditions

## Current Status

Supported workbench elements today:

- battery
- pulse source
- wire
- switch
- resistor
- lamp
- fuse
- LED placeholder
- capacitor

Implemented analysis features:

- DC operating point solve
- transient preview solve
- node voltage probes
- branch current probes for resistor, LED, voltage source, pulse source, and capacitor
- sampled waveform payloads for frontend plotting
- browser waveform panel with trace legend, hide/show toggles, grid, and basic zoom/pan controls

## Project Layout

Backend:

- `backend/catalog.py`: component library and board defaults
- `backend/workbench.py`: request normalization and probe normalization
- `backend/netlist.py`: placement normalization and netlist compilation
- `backend/spice_builder.py`: SPICE circuit construction
- `backend/solver.py`: DC solve through PySpice/ngspice plus manual fallback
- `backend/transient.py`: transient execution, waveform sampling, and branch current trace generation
- `backend/probes.py`: probe binding helpers
- `backend/diagnostics.py`: engineering findings and highlight targets
- `backend/api.py`: HTTP payload assembly

Frontend:

- `index.html`: workbench shell and analysis panels
- `scripts/app.js`: UI state, probe placement, result rendering, and waveform viewer logic
- `styles/main.css`: workbench layout and waveform styling

## Run

```powershell
& 'C:\Users\admin\AppData\Local\Programs\Python\Python312\python.exe' -m venv .venv
.\.venv\Scripts\Activate.ps1
& .\.venv\Scripts\python.exe .\dev_server.py
```

Then open `http://127.0.0.1:8000`.

## Notes

- The current repo snapshot uses `numpy` and `PySpice`, and transient/DC SPICE execution expects a working local `ngspice` setup.
- `requirements.txt` has not yet been updated to reflect the active runtime dependencies.
- The waveform viewer is functional but still lightweight. It is not yet a full oscilloscope-grade interaction layer.

## Known Gaps

- waveform hover readout, crosshair, and per-timepoint multi-trace inspection are not implemented yet
- mixed-unit traces still share one Y axis, so voltage and current overlays can be visually misleading
- branch current probing is not yet generalized for every component type
- project persistence is still missing; probes and transient settings live in browser state only

## Next Practical Steps

1. Add waveform hover inspection with crosshair and synchronized trace readout.
2. Split waveform rendering by unit or add multi-axis support.
3. Extend branch current tracing to the remaining component classes that should expose transient current.
4. Add saved project state for placements, probes, and analysis settings.
