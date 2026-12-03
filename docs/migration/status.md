# Migration and implementation status

This page distinguishes implemented code from retained scaffolds. A class declaration or notebook cell is not evidence of a completed, tested implementation.

## Implemented in the refactor branch

- Layered YAML configuration with deep-merge precedence and repository-relative path resolution.
- File-backed stage cache using source metadata, configuration parameters and output metadata.
- COES monthly downloader separated from the COES CSV consolidator; existing monthly CSVs are skipped.
- Solar generation CSV consolidation and plant-label normalization.
- Solar plant inclusion filter and configurable P-vs-GHI cleaning modes.
- Temporal join and timestamp-grid validation.
- COES technical-sheet acquisition and solar static-feature parsing; existing sheets are skipped.
- ERA5-Land downloader and processor; existing NetCDF files are skipped.
- Open-Meteo historical forecast downloader; valid Parquet caches are reused.
- PearsonR scorer.
- Smart-persistence PV baseline using pvlib clear-sky irradiance.
- Expanding-window / daily-forecast AutoGluon walk-forward runner, pointed at the existing `models/walkforward_v1/` tree.
- Reusable solar preparation and walk-forward orchestration.
- One consolidated operational solar notebook with code cells below 50 lines.

## Migrated but still requiring end-to-end validation

- COES HTTP acquisition against the live COES service.
- ERA5-Land download and NetCDF/ZIP parsing against current CDS responses.
- Open-Meteo acquisition and ERA5-to-Open-Meteo MBCn correction.
- COES technical-sheet parsing across all 11 workbooks.
- OSINERGMIN GIS and Open-Elevation responses.
- AutoGluon checkpoint reload/resume against all existing `fit_YYYYMMDD` directories.
- Stage-cache adoption of any legacy Parquet products without manifests; these are schema-checked but their historical provenance may be incomplete.

## Incomplete / not yet production-ready

The pre-existing Taylor, SHAP and reporting classes were scaffolds with unfinished methods. They must be implemented and tested against the outputs of the walk-forward runner before being presented as active evaluators.

The original 91-cell notebook contains additional exploratory analyses (permutation importance, cloud-regime analysis, cold-start, three-condition comparisons, TRI and statistical tests). They have been inventoried but not all migrated into reusable modules. They are explicitly identified as pending in the single operational notebook.

Solcast integration is not part of the active package. The earlier module was only a placeholder and was not promoted as a supported data source.

## Verification gate before merging

- Install the solar and development extras into the target environment.
- Run the unit suite and static linting.
- Verify the same input fixture produces matching COES consolidation, filtering, cleaning and metrics.
- Confirm the walk-forward runner loads the existing fit directories before training any missing fit.
- Run one controlled solar experiment end-to-end with a small date range.
- Compare the final output against saved results from the original notebook.
