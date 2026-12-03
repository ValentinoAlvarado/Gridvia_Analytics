# Gridvia Analytics

Computational research software for renewable-energy systems.

Gridvia is one Python package with reusable platform components and independent technology-specific scientific models. The current implemented research workflow is solar generation forecasting. Wind, hydroelectric and thermoelectric implementations are future work, not completed modules.

## Scope

Version source code, experiment definitions, one notebook per research problem, tests and documentation. Keep raw datasets, trained predictors, model checkpoints, prediction archives and generated research outputs outside Git.

This is a software-only repository. Hardware schematics, PCB layouts, embedded firmware and physical prototypes belong in separate engineering projects.

## Architecture

    conf/
      base.yaml
      technologies/solar.yaml
      experiments/solar/forecasting_v1.yaml

    notebooks/
      solar/
        solar_generation_forecasting.ipynb

    src/gridvia/
      core/                   Configuration, stage cache and artifact storage
      data/sources/           Shared source interface
      evaluation/             Shared evaluation metrics
      technologies/solar/
        sources/              COES / ERA5 / Open-Meteo adapters
        data/                 Consolidation, physical cleaning, validation
        features/             Static solar-plant features
        models/               Smart persistence and walk-forward forecasting
        bias_correction/      Solar meteorological bias correction
        pipelines/            Reusable solar workflow orchestration

    tests/
    docs/

## Notebook policy

There is one operational notebook for the solar-generation forecasting problem. Acquisition, preprocessing, MBCn and walk-forward training are stages inside that notebook; they are not separate notebooks. Each code cell is kept below approximately 50 lines and delegates implementation to modules under `src/gridvia/`.

The notebook checks existing COES CSVs, ERA5 files, technical sheets, Open-Meteo Parquets, MBCn outputs, AutoGluon fits and daily prediction Parquets before doing work. Intermediate Parquet files use an input/parameter/output stage manifest. If an older Parquet exists without a manifest, the notebook adopts it once after a schema check and records the current inputs.

## Environment

The local development environment uses Python 3.13. Install the package and solar research dependencies into the project's existing environment:

    python -m pip install -e ".[solar,notebooks,dev]"

Install only the base package and development tools for core utilities:

    python -m pip install -e ".[dev]"

## Configuration

Configuration is layered in this order:

1. `conf/base.yaml`: common paths and project settings.
2. `conf/technologies/solar.yaml`: solar sources, physical cleaning rules and plant registry.
3. `conf/experiments/solar/forecasting_v1.yaml`: dates, forecasting parameters and evaluation settings.

Load the active solar experiment:

    from gridvia.core import Config
    cfg = Config.for_experiment("solar", "forecasting_v1")

Do not put machine-specific absolute paths, cookies, API keys or credentials in YAML committed to Git. Keep secrets in ignored local files or environment variables.

## Data and model artifacts

Raw datasets live under `data/`; existing trained models and walk-forward outputs live under the repository-root `models/` directory. Both are excluded from Git. The walk-forward runner deliberately uses `models/walkforward_v1/` so it resumes the existing `fit_YYYYMMDD` directories and daily predictions instead of creating a second model store.

Google Drive archival is a separate operation and has not been connected to the model store yet. Do not move the existing model directories until the Drive root is configured and a verified archive has been created.

## Scientific reproducibility

Every experiment should record its configuration, source data provenance, code revision, temporal resolution, timezone, target and covariates with units, validation rules, random seed (where applicable), and evaluation protocol. The default solar cleaning mode reproduces the final full-day shutdown rule in the original notebook; pointwise and combined modes remain selectable.

## Current implementation status

Read `docs/migration/status.md` before relying on any pipeline component. The original multi-cell notebook remains recoverable from the pre-refactor Git history; this branch contains one operational solar notebook. Taylor diagrams, permutation importance, SHAP, reliability/error reports, cloud-regime analysis, cold-start, three-condition comparisons and TRI statistics are not yet fully migrated into tested modules.
