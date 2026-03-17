# Climate Chamber Monitor (Python 3)

Python 3 tools for SIMPAC/LabEvent climate chamber monitoring and control.

## Main scripts

- `monitor.py`: live monitoring (Qt dashboard by default, batch mode with `-b`).
- `plotter.py`: render historical plots from monitor CSV logs.
- `status.py`: one-shot status snapshot and warnings summary.
- `run_manual.py`: start manual run and monitor.
- `run_program.py`: start programmed run and monitor.
- `stop.py`: stop/warmup helper and monitor.
- `smoke_test.py`: connectivity and key command smoke test.

## Monitor output format

- Default monitor log file: `monitor.csv`.
- CSV header is written automatically for new files:
  - `timestamp,temp,setp,air,dryer,run`
- Existing legacy rows are still readable by plot/monitor helpers.

## Qt dashboard behavior

- Default UI mode (when GUI is available) is the Qt dashboard.
- The dashboard is view-only:
  - `Stop Viewer`: closes the UI cleanly.
  - `Refresh Status`: refreshes chamber status labels.
- Batch mode (`-b`) logs in terminal and writes CSV without launching UI.
- Non-UI mode (`-U` / `--no-ui`) also skips the dashboard, and is useful for indefinite monitoring without selecting batch mode.

## Environment setup

### Option 1: standard venv / pip

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirement.txt
```

### Option 2: Conda

```bash
conda env create -f environment.yaml
conda activate simpac
```

### Packaging metadata

- `pyproject.toml` is included for standard Python project metadata.

## Typical usage

```bash
python smoke_test.py -i 192.168.1.15
python monitor.py -i 192.168.1.15
python monitor.py -i 192.168.1.15 -b -n 60
python monitor.py -i 192.168.1.15 -U -n -1
python plotter.py -i monitor.csv -o monitor_plot
python status.py -i 192.168.1.15
```

## Troubleshooting notes

- If PyQt5 is missing, monitor falls back to batch mode with a warning.
- On Wayland, Qt may print:
  - `Ignoring XDG_SESSION_TYPE=wayland ...`
  This warning is environment-related and does not usually block batch mode.
- Use `-v` to enable verbose SIMSERV command logs.

## Quick validation

```bash
python -m compileall .
```

Hardware behavior depends on your chamber firmware, network endpoint, and GUI environment.
