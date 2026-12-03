# Migration and implementation status

This document distinguishes code that exists from code that has passed end-to-end scientific validation.

## Source workflow preserved

The original solar notebook was restored from `master/main.ipynb` into the single active notebook `notebooks/solar/solar_generation_forecasting.ipynb`.

- 91 cells restored: 81 code cells and 10 Markdown cells.
- All original cell source was retained, including forecasting, model diagnostics, Taylor diagrams, permutation importance, SHAP, reliability/error analysis, cloud-regime analysis, MBCn, three-condition experiments, cold-start, TRI and statistical tests.
- No historical analysis was intentionally discarded in the restoration.
- 32 code cells are longer than 50 lines. Their contents must be migrated into reusable modules and checked for numerical equivalence before replacing their original cells.

## Implemented in the refactor branch

- Layered YAML configuration with deep-merge precedence and repository-relative path resolution.
- File-backed stage cache using source metadata, configuration parameters and output metadata.
- COES monthly downloader separated from the COES CSV consolidator.
- Solar generation CSV consolidation and plant-label normalization.
- Solar plant inclusion filter and configurable P-vs-GHI cleaning modes.
- Temporal join and timestamp-grid validation.
- COES technical-sheet acquisition and solar static-feature parsing.
- ERA5-Land downloader and processor.
- Open-Meteo historical forecast downloader with valid Parquet-cache reuse.
- PearsonR scorer.
- Smart-persistence PV baseline using pvlib clear-sky irradiance.
- Expanding-window / daily-forecast AutoGluon walk-forward runner.
- Reusable solar preparation and walk-forward orchestration.

## Incomplete / awaiting local scientific validation

- COES HTTP acquisition against the live COES service.
- ERA5-Land download and NetCDF/ZIP parsing against current CDS responses.
- Open-Meteo acquisition and ERA5-to-Open-Meteo MBCn correction.
- COES technical-sheet parsing across all 11 workbooks.
- OSINERGMIN GIS and Open-Elevation responses.
- AutoGluon checkpoint reload/resume against all existing `fit_YYYYMMDD` directories.
- Stage-cache adoption of legacy Parquet products without manifests; their schema can be checked, but historical provenance may be incomplete.
- Exact numerical equivalence of the refactored preparation and model workflow against the original notebook.

## Required module migration

The following research sections are preserved in the notebook but are not yet all implemented as tested reusable analysis modules:

- Taylor statistics and diagrams, aggregate and per plant.
- Permutation importance and SHAP.
- Reliability diagrams and error by hour.
- Error by cloud regime.
- Three meteorological conditions and paired statistical comparisons.
- Cold-start for excluded/new plants.
- TRI/Riley topographic roughness analysis and correlations.
- Final Wilcoxon comparisons.

Do not delete or replace these cells until a module is implemented, tested against the historical result and explicitly adopted in the notebook.

Solcast is not part of the active package. The earlier module was only a placeholder and was not promoted as a supported data source.

## Verification gate before merging

- Install the solar and development extras into the target environment.
- Run unit tests and static linting.
- Verify preprocessing against original saved outputs.
- Confirm the walk-forward runner loads existing fit directories before training any missing fit.
- Run one controlled solar experiment end-to-end with a small date range.
- Compare every migrated analysis output against the original notebook.
