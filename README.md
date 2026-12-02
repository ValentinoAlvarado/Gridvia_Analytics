# Gridvia Analytics

Computational research software for renewable-energy generation, forecasting and model evaluation.

## Scope

This repository contains software only: Python modules, model implementations, experiment configurations, notebooks used to execute and document experiments, and automated tests.

It does **not** contain hardware designs, firmware, PCB layouts, large source datasets, trained model checkpoints or generated experiment outputs.

The currently retained scientific workflow is solar-generation forecasting. Wind, hydroelectric, thermoelectric and other technologies are future extensions; they are not considered implemented merely because directories or configuration examples exist.

## Repository principles

1. **Python modules contain implementation.** Reusable acquisition, preprocessing, feature engineering, training, validation and evaluation logic belongs in importable modules.
2. **Notebooks are thin experiment interfaces.** A notebook should load a configuration, call reusable functions/classes, inspect results and document scientific decisions. It should not become the canonical location for pipeline implementations.
3. **YAML describes experiments.** Technology-specific physical assumptions and experiment parameters must not leak into shared utilities.
4. **Scientific models remain technology-specific.** Common software interfaces are useful; forcing incompatible physical equations into one abstraction is not.
5. **Generated artifacts live outside Git.** Raw data, fitted models, checkpoints, predictions and large outputs must use external storage.
6. **Every experiment must be traceable.** Record configuration, data provenance, code revision, model version, units, temporal resolution and evaluation protocol.

## Current layout

```text
conf/                         Existing solar workflow configuration
data/                         Local datasets; excluded from Git
models/                       Local trained artifacts; excluded from Git
notebooks/solar/legacy/       Original notebooks retained during migration
src/                          Existing Python implementation under audit
```

The current `src/` modules are being audited and migrated incrementally. Some files are scaffolds with unfinished methods. Do not assume that every class or pipeline phase is operational until it has tests and an end-to-end run.

## Local artifact storage

Keep training and checkpoint writes on a local disk first. After a run completes successfully, archive the complete experiment artifact directory to a Google Drive for desktop synchronized folder. This avoids treating a cloud-synced folder as a high-I/O training filesystem.

Set the environment variable `GRIDVIA_DRIVE_ROOT` to the local synchronized Google Drive path. Do not commit absolute machine-specific paths or credentials.

The repository's local `models/` directory is ignored by Git. This rule is deliberately anchored at the repository root so Python packages such as `src/models/` remain versionable.

## Environment

The project currently uses Python 3.13 in the local development environment. Dependencies are being moved from the legacy `requirements.txt` into `pyproject.toml` extras as the package boundaries are finalized.

## Migration policy

Work on `refactor/software-multitechnology` until the solar workflow has a verified, reproducible end-to-end execution. Keep `master` unchanged until review. Remove hardware, firmware, PCB and manuscript-output material from this software repository; preserve the original Git history on `master`.

## Planned direction

- shared software: configuration, data contracts, units, data quality, experiment tracking and evaluation;
- technology packages: solar, wind, hydro, thermoelectric and other technologies, each with its own scientific assumptions;
- one configuration per experiment;
- one or more thin notebooks per model/experiment;
- tests for numerical behavior, physical invariants, data contracts and integration.
