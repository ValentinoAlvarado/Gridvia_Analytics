# Gridvia Analytics

Computational research software for renewable-energy systems.

Gridvia is organized as one Python package with reusable platform components and independent technology-specific scientific models. The repository currently contains a solar-generation research workflow. Wind, hydroelectric and thermoelectric implementations are future work, not completed modules.

## Scope

Version source code, experiment definitions, notebooks, tests and documentation. Keep raw datasets, trained predictors, model checkpoints, prediction archives and generated research outputs outside Git.

This is a software-only repository. Hardware schematics, PCB layouts, embedded firmware and physical prototypes belong in separate engineering projects.

## Architecture

    conf/
      base.yaml
      technologies/solar.yaml
      experiments/solar/forecasting_v1.yaml

    notebooks/
      solar/                  Thin experiment entry points
      solar/legacy/           Original research notebooks; migration reference

    src/gridvia/
      core/                   Layered config and artifact storage
      data/sources/           Shared source interface
      evaluation/             Shared evaluation metrics
      technologies/solar/
        sources/              COES / ERA5 / technical-sheet adapters
        data/                 Consolidation, physical cleaning, validation
        features/             Static solar-plant features
        models/               Smart persistence and walk-forward forecasting
        bias_correction/      Solar meteorological bias correction
        pipelines/            Reusable solar workflow orchestration

    tests/
    docs/

## Environment

The local development environment uses Python 3.13. Install the package and solar research dependencies into the project's existing environment:

    python -m pip install -e ".[solar,notebooks,dev]"

Install only the base package and development tools for core utilities:

    python -m pip install -e ".[dev]"

## Configuration

Configuration is layered in this order:

1. conf/base.yaml: common paths and project settings.
2. conf/technologies/solar.yaml: solar sources, physical cleaning rules and plant registry.
3. conf/experiments/solar/forecasting_v1.yaml: dates, forecasting parameters and evaluation settings.

Load the active solar experiment:

    from gridvia.core import Config
    cfg = Config.for_experiment("solar", "forecasting_v1")

Do not put machine-specific absolute paths, cookies, API keys or credentials in YAML committed to Git. Keep secrets in ignored local files or environment variables.

## Data and model artifacts

Default local locations are under data/ and artifacts/; both are excluded from Git. Configure Google Drive for desktop with GRIDVIA_DRIVE_ROOT to archive completed experiment artifacts:

    $env:GRIDVIA_DRIVE_ROOT = "G:\My Drive"

Use gridvia.core.storage.ArtifactStore to create local experiment directories and archive completed runs. Training should occur locally; archive only after the run finishes. This repository does not use the Google Drive API or store Google credentials.

## Scientific reproducibility

Every experiment should record its configuration, source data provenance, code revision, temporal resolution, timezone, target and covariates with units, validation rules, random seed (where applicable), and evaluation protocol. The default solar cleaning mode reproduces the final full-day shutdown rule in the original notebook; pointwise and combined modes remain selectable.

## Current implementation status

Read docs/migration/status.md before relying on any pipeline component. The original notebooks are retained under notebooks/solar/legacy/ as evidence and migration references; they are not the intended execution interface.
