# CircuitCore Workbench

This repo was rebuilt as a backend-first circuit workbench.

The goal is not a visual editor first. The goal is a real electrical backend first:

- compile placements into a netlist
- collapse ideal conductors into electrical nets
- solve steady-state DC with PySpice/ngspice first
- fall back to the built-in modified nodal analysis solver if SPICE execution fails
- compute node voltages, branch currents, and power
- report floating parts, bypassed parts, open switches, and near-short conditions

## Current Scope

Supported today:

- battery
- pulse source
- wire
- switch
- resistor
- lamp
- fuse
- LED placeholder
- capacitor

Backend modules:

- `backend/catalog.py`: board and component library
- `backend/workbench.py`: analysis request and probe normalization
- `backend/netlist.py`: placement normalization and netlist compilation
- `backend/solver.py`: PySpice/ngspice path plus built-in DC fallback
- `backend/probes.py`: probe readout binding
- `backend/transient.py`: transient analysis framework placeholder
- `backend/diagnostics.py`: engineering findings and highlight targets
- `backend/api.py`: HTTP payload assembly

## Run

```powershell
& 'C:\Users\admin\AppData\Local\Programs\Python\Python312\python.exe' -m venv .venv
.\.venv\Scripts\Activate.ps1
& .\.venv\Scripts\python.exe .\dev_server.py
```

Then open `http://127.0.0.1:8000`.

## Roadmap

Next meaningful backend steps:

1. nonlinear diode and LED model
2. capacitor / RC transient solver
3. branch current waveform probes for capacitors and switches
4. saved projects instead of transient browser state
