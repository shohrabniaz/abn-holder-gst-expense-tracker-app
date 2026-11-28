# ABN Holder GST Expense Tracker App

> **Portfolio / learning project.** This repository is a self-contained design pack and a small runnable prototype. It is intended to demonstrate how a GST/expense-tracking tool for Australian sole traders (ABN holders) could be scoped, designed and prototyped. It is **not** a production application and is not connected to the ATO or any real financial data.

## Overview

This project explores the design of an expense-tracking workflow for sole traders who hold an Australian Business Number (ABN) and need to keep GST-relevant records organised. The repository bundles the planning and design artefacts (a short report, a presentation and design notes) together with a minimal, dependency-light Python prototype that models the underlying "track items through a workflow" mechanic with a command-line interface and an optional local web console.

The domain-specific analysis and scope live in the documents under `Final_Submission/`, `01_Design/` and `02_Evaluation/`. The code under `src/` is a generic, reusable record-tracking engine used to prototype the interaction, not a complete GST accounting implementation.

## Problem / context

Sole traders often record expenses in ad-hoc spreadsheets, which makes GST reporting and record-keeping error-prone. This project frames that problem, sets an MVP scope, and defines a security baseline suitable for handling financial records, then backs the design with a working prototype so the workflow can be demonstrated end to end.

## Features

What actually exists in this repository:

- A small record-tracking engine (`src/engine.py`) with a JSON-backed store supporting create, list, status-update and summary operations.
- A command-line interface (`src/cli.py`) that seeds sample data, runs the workflow and prints a JSON summary.
- An optional zero-dependency local web console (`src/webapp.py`) for adding records and marking them done in the browser.
- Sample seed data (`data/seed_records.json`) and a labelled synthetic baseline (`evidence/`).
- A smoke test (`tests/test_smoke.py`) that exercises the run pipeline.
- Design and evaluation artefacts: report, presentation and design notes under `Final_Submission/`, plus a scorecard under `02_Evaluation/`.

## Repository structure

```
.
├── 01_Design/           Design and method notes (DOCX)
├── 02_Evaluation/       Evaluation scorecard (XLSX)
├── Final_Submission/    Report, presentation and appendices
├── automation/          run.ps1 convenience script (Windows PowerShell)
├── data/                Sample seed records
├── evidence/            Labelled synthetic baseline (JSON)
├── src/                 Python package (engine, CLI, service, web console)
├── tests/               Smoke test
├── project_meta.json    Project metadata
├── requirements.txt     Python dependencies
└── README.md
```

## Tech stack

- **Language:** Python 3.10+ (standard library only for runtime; `pyyaml` listed in `requirements.txt`).
- **Interfaces:** command-line (`argparse`) and a local HTTP console (`http.server`).
- **Storage:** JSON files on disk (no external database).

## Getting started

Requires Python 3.10 or newer.

```bash
# (optional) create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # on Windows: .\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

# run the automation against the sample data
python -m src.cli run

# print the package version
python -m src.cli version

# run the smoke test
python tests/test_smoke.py
```

On Windows you can run the whole flow with the helper script:

```powershell
.\automation\run.ps1
```

## Usage

`python -m src.cli run` seeds the records from `data/seed_records.json`, advances the first records through the workflow and writes a summary to `output/` (git-ignored). The JSON summary is also printed to stdout.

To explore the records interactively, start the local web console:

```bash
python -m src.webapp
```

Then open `http://127.0.0.1:8765` to add records and mark them done.

## Project status & limitations

- **Status:** prototype / portfolio piece. The runnable code demonstrates the workflow mechanic only; it is a generic record-tracking engine rather than a full GST accounting system.
- The baseline figures in `evidence/` are **labelled synthetic data**, not measurements from real usage.
- There is no integration with the ATO, banking data or any real tax calculation.
- The design documents describe intended scope; not every described capability is implemented in code.

## Security notes

The prototype stores records in local JSON files and includes no authentication; it is meant for local, single-user demonstration only. No real financial data, secrets or tenant credentials are included in the repository.

## License

Released under the [MIT License](LICENSE). © 2026 Shohrab Hossen Niaz.

## Author

**Shohrab Hossen Niaz** — Senior DevOps & Cloud Engineer.
Website: [www.shohrabniaz.com](https://www.shohrabniaz.com)
