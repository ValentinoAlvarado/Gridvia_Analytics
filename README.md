# Nomoyra Analytics

Software-only computational research platform for renewable-energy systems.

The canonical Python distribution is **nomoyra-analytics** and the import package is **nomoyra**. The GitHub repository URL retains its historical slug, `Gridvia_Analytics`, during the migration to avoid breaking existing clones and links.

Solar PV is the first implemented technology. Wind, hydroelectric and thermoelectric are explicit extension points only; their physical equations and variable schemas are not fabricated or claimed as implemented.

## Scope

Version source code, experiment definitions, tests, documentation and one notebook per scientific problem. Keep raw datasets, trained predictors, checkpoints, daily predictions and generated research outputs outside Git.

This repository is software-only. Hardware design, PCB, embedded firmware and physical prototype files are out of scope.

## Repository structure

    conf/
      base.yaml
      technologies/
        solar.yaml
        wind.yaml
        hydro.yaml
        thermoelectric.yaml
      experiments/solar/
        forecasting_v1.yaml

    notebooks/solar/
      solar_generation_forecasting.ipynb

    src/nomoyra/
      core/                       domain, contracts, registries, execution, cache, storage
      data/                       shared sources and dataset repositories
      evaluation/                 technology-neutral forecast metrics
      technologies/
        solar/                    PV-specific data, physics, models and experiments
        wind/                     extension boundary
        hydro/                    extension boundary
        thermoelectric/           extension boundary
      applications/
        energy_management/        software-only flexible-load simulation

    src/gridvia/                   temporary backward-compatible re-exports

## Object-oriented contracts and cardinality

- One active `TechnologyModule` per registered physical technology code.
- One `ExperimentSpec` declares exactly one target, plus zero or more covariates and static variables.
- One technology module validates many `EnergyAsset` objects.
- One `ModelRegistry` entry maps each model ID to one model instance; an experiment can compare multiple model IDs.
- One `SourceRegistry` entry maps each provider/source ID to one adapter.
- A `PipelineRegistry` contains many `PipelineStep` objects with declared dependencies, inputs, parameters and outputs.

The definitions are in `src/nomoyra/core/domain.py`, `contracts.py`, `registry.py` and `execution.py`. See `docs/architecture/domain-contracts.md`.

## Notebook policy

The solar forecasting notebook contains the original **91 cells (81 code, 10 Markdown)**. Those source cells are preserved. The migration ledger in `docs/migration/notebook-cell-map.md` maps the original analysis responsibilities to reusable modules.

The notebook has **not yet** been reduced to the target of approximately 10 lines per code cell. A code cell must not be deleted or rewritten until its replacement has been compared with the original saved outputs and scientific criteria. This prevents a second loss of research content.

## Installation

Use the existing project virtual environment:

    python -m pip install -e ".[solar,notebooks,dev]"

For core development tests without optional solar integrations:

    python -m pip install -e ".[dev]"

## Configuration

Configuration precedence is:

1. `conf/base.yaml`: common paths, project and storage.
2. `conf/technologies/<technology>.yaml`: technology-specific physical/source settings.
3. `conf/experiments/<technology>/<experiment>.yaml`: dates, target, covariates, models and experiment parameters.

    from nomoyra.core import Config
    cfg = Config.for_experiment("solar", "forecasting_v1")

Do not commit machine-specific paths, credentials, cookies, API keys or secrets.

## Data, predictors and Google Drive

Raw data stay under `data/`; model fits and prediction archives stay under `models/`. Both are excluded from Git. The walk-forward runner keeps the pre-existing `models/walkforward_v1/` location.

`ArtifactCache` records inputs, parameters and output metadata. Valid legacy Parquets can be adopted after schema checks. Recognized AutoGluon fits and daily prediction Parquets are preserved and reused. A stale or malformed manifest-backed output causes an explicit error instead of silent overwrite.

Google Drive for desktop can be configured with `NOMOYRA_DRIVE_ROOT`. Archiving is explicit and writes a zip plus SHA-256 file; the workflow does not move or delete local datasets or predictors.

## Validation

    python -m ruff check src tests
    python -m pytest -v
    python -m compileall -q src tests

Live COES/CDS/Open-Meteo/GIS integration and numerical equivalence of every extracted analysis remain separate validation gates. Review `docs/migration/status.md` before running expensive acquisition, MBCn or model fitting.
