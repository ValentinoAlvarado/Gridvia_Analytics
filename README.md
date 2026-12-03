# Gridvia Analytics

Computational research software for renewable-energy systems. The project is being renamed to Nomoyra; the Python import package remains `gridvia` until the namespace migration is completed and validated.

The repository is structured as one Python package with reusable platform components and independent technology-specific scientific models. The implemented domain is the solar-generation research workflow. Wind, hydroelectric and thermoelectric implementations are future work, not completed modules.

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
        models/               Solar baselines and walk-forward forecasting
        bias_correction/      Solar meteorological bias correction
        pipelines/            Reusable solar workflow orchestration

    tests/
    docs/

## Notebook policy

There is one operational notebook for the solar research problem. The complete original solar notebook was restored from Git history: 91 cells (81 code, 10 Markdown), including acquisition, preprocessing, forecasting, Taylor diagrams, permutation importance, SHAP, cloud-regime analysis, MBCn, three-condition experiments, cold-start and TRI/statistical tests.

The notebook is currently in a transition state: 32 code cells exceed 50 lines because their original implementations were restored intact to prevent scientific content loss. The refactor target is to move those implementations into reusable modules and reduce notebook cells to short orchestration calls (approximately 50 lines maximum). A cell must not be removed until its replacement is tested for scientific equivalence. The notebook content is the migration reference, not proof that every analysis has already been modularized.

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

Raw datasets live under `data/`; existing trained models and walk-forward outputs live under the repository-root `models/` directory. Both are excluded from Git. The walk-forward runner is intended to reuse `models/walkforward_v1/` and existing `fit_YYYYMMDD` predictors rather than creating a second model store. This resume behavior still needs local validation against the actual fit directories before a new training run.

Google Drive archival is a separate operation. Do not move existing model directories until the Drive root is configured and a verified archive has been created.

## Scientific reproducibility

Every experiment should record its configuration, source data provenance, code revision, temporal resolution, timezone, target and covariates with units, validation rules, random seed (where applicable), and evaluation protocol. The default solar cleaning mode reproduces the final full-day shutdown rule in the original notebook; pointwise and combined modes remain selectable.

## Current implementation status

Read `docs/migration/status.md` before relying on any pipeline component. The original research cells are preserved in the single operational notebook while their implementations are migrated and validated as reusable Python modules.
