# Circuit Backend Lab

This project is intentionally frontend-light and backend-heavy.

The browser only does four things:

- show the fixed board nodes
- let the user place components between two nodes
- send the current level plus placed components to the backend
- render backend analysis and validation results

The Python backend owns everything important:

- component library
- level definitions
- graph construction
- path enumeration
- branch current estimation
- short-circuit detection
- floating component detection
- level-specific validation and diagnostics

## Run

Use the Python launcher on Windows:

```powershell
py -3 .\dev_server.py
```

Then open `http://127.0.0.1:8000`.

## Structure

- `dev_server.py`: static file server plus JSON API
- `simulator.py`: circuit model, analysis and level validation
- `index.html`: minimal UI shell
- `scripts/app.js`: thin client
- `styles/main.css`: plain layout styling
