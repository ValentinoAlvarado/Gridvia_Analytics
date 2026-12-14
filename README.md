# Nomoyra Analytics

Nomoyra Analytics is a modular computational research platform for energy-system data, forecasting and scientific evaluation.

**Canonical distribution:** `nomoyra-analytics`  
**Canonical Python namespace:** `nomoyra`

## Current implementation boundary

Solar photovoltaic generation is the first implemented technology. Its current package contains provider adapters, PV-specific data cleaning and features, model adapters, walk-forward forecasting, scientific metrics and research analyses.

Wind, hydroelectric and thermoelectric technologies are extension points with configuration and package boundaries only. Their physics, datasets, models and validation have not yet been implemented. The shared core must not fabricate common technology variables or equations.

## Repository layout

```text
conf/                         base, technology and experiment YAML
src/nomoyra/core/              shared domain, contracts, registries and execution
src/nomoyra/data/              provider abstractions, ingestion and repositories
src/nomoyra/evaluation/        generic metrics and evaluation contracts
src/nomoyra/technologies/      domain-specific energy implementations
src/nomoyra/applications/     cross-domain applications
src/nomoyra/models/            model contracts/adapters/registry
src/nomoyra/visualization/     reusable visual output
notebooks/solar/               solar research orchestration notebook
tests/                         unit, contract and integration tests
docs/                          architecture and migration evidence
```

The complete code tree, including subpackages, is the source of truth. Empty directories are not used to imply implemented capability.

## Solar forecasting notebook

The single active problem notebook is `notebooks/solar/solar_generation_forecasting.ipynb`. It retains the original 91-cell sequence (81 code and 10 Markdown) and has a strict maximum of 10 source lines per code cell; the current maximum is 7. Scientific work is delegated to importable modules. Opening the notebook does not trigger provider downloads or model fitting.

The exact cell-to-module ledger is `docs/migration/notebook-cell-map.md`. Several integrations and scientific-equivalence comparisons remain open; see `docs/migration/status.md`. A thin notebook is not evidence that every original numerical result has been reproduced.

## Installation

Use the existing project environment:

```powershell
python -m pip install -e ".[solar,notebooks,dev]"
```

## Validation

```powershell
python -m ruff check src tests
python -m pytest -v
python -m compileall -q src tests
```

## Data and artifact safety

Local datasets, fitted models, checkpoints, forecasts and research outputs are not part of routine code cleanup. The project preserves unrecognized or stale model artifacts rather than silently replacing them. External storage can be configured using `NOMOYRA_DRIVE_ROOT`; no Google Drive connection is implied by this setting.

See `docs/migration/status.md` for exact implementation status and local validation gates.


## Product direction: Nomoyra Grid Shield

The selected next product direction is **Nomoyra Grid Shield**, a predictive supervisory controller for continuity of prioritized loads in existing PV+BESS installations. It uses probabilistic PV generation forecasts, site telemetry and a dynamic energy reserve policy to anticipate deficits and manage only approved secondary-load feeders. It does not replace or override native inverter, MPPT, BMS or protection functions.

The product and embedded-system requirements, research hypothesis, mathematical starting point, safety boundary, SIL/HIL plan, commercial assumptions and staged engineering backlog are documented in [the Grid Shield product and embedded engineering charter](docs/product/nomoyra-grid-shield-charter.md).

This is an approved development direction, not a claim of commercial validation or field-proven control. The immediate next step is a hardware/interface inventory and a hardware-independent supervisory core with simulation and tests. Live actuation remains disabled until device-specific engineering and safety acceptance are complete.
