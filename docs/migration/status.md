# Migration and implementation status

This page distinguishes implemented code from retained scaffolds. A class declaration or notebook cell is not evidence of a completed, tested implementation.

## Implemented in the refactor branch

- Layered YAML configuration with deep-merge precedence and repository-relative path resolution.
- Local-first artifact store with optional archival to a Google Drive for desktop synchronized directory.
- COES monthly downloader separated from the COES CSV consolidator.
- Solar generation CSV consolidation and plant-label normalization.
- Solar plant inclusion filter and configurable P-vs-GHI cleaning modes.
- Temporal join and timestamp-grid validation.
- COES technical-sheet acquisition and solar static-feature parsing.
- PearsonR scorer.
- Smart-persistence PV baseline using pvlib clear-sky irradiance.
- Expanding-window / daily-forecast AutoGluon walk-forward runner.
- Reusable solar preparation and walk-forward orchestration class.

## Migrated but still requiring end-to-end validation

- COES HTTP acquisition against the live COES service.
- ERA5-Land download and NetCDF/ZIP parsing against current CDS responses.
- Open-Meteo to ERA5 multivariate bias correction (MBCn).
- COES technical-sheet parsing across all 11 workbooks.
- OSINERGMIN GIS and Open-Elevation responses.
- AutoGluon checkpoint reload/resume behavior and complete prediction archive.

## Incomplete / not yet production-ready

The pre-existing Taylor, SHAP and reporting classes were scaffolds with unfinished methods. They were moved into the solar package for continuity, but must be implemented and tested against the outputs of the new walk-forward runner before being presented as active evaluators.

The old one-file notebook contains additional exploratory analyses (permutation importance, cloud-regime analysis, cold-start, three-condition comparisons and statistical tests). They remain in the legacy notebook; they have not all been migrated into reusable modules.

Solcast integration is not part of the active package. The earlier module was only a placeholder and was not promoted as a supported data source.

## Verification gate before merging

- Install the solar and development extras into the target environment.
- Run the unit suite and static linting.
- Verify the same input fixture produces matching COES consolidation, filtering, cleaning and metrics.
- Run one controlled solar experiment end-to-end with a small date range.
- Confirm model checkpoints are written locally and successfully archived to Drive.
- Compare the final output against saved results from the original notebook.
