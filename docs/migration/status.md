# Migration and implementation status

## Canonical identity

- Python distribution: `nomoyra-analytics`.
- Canonical import package: `nomoyra`.
- Temporary compatibility namespace: `gridvia`.
- Project/config/artifact label: Nomoyra Analytics.
- GitHub remote slug: still `Gridvia_Analytics`.

## Implemented architecture

- Layered YAML configuration: base → technology → experiment.
- Domain objects: `EnergyAsset`, `GeoLocation`, `VariableSpec`, `ExperimentSpec`.
- Abstract contracts: `SourceAdapter`, `DatasetRepository`, `FeatureEngineer`, `ForecastModel`, `TechnologyModule`.
- Registries: `SourceRegistry`, `ModelRegistry`, `TechnologyRegistry`.
- Dependency-aware `PipelineRegistry` / `PipelineRunner`.
- Parquet dataset repository and local-first artifact storage.
- Shared Open-Elevation coordinate cache.
- Solar COES, ERA5-Land, ERA5-TCC, technical-sheet and Open-Meteo adapters.
- Solar consolidation, P-vs-GHI cleaning, static features and temporal validation.
- Smart Persistence, AutoGluon walk-forward and MBCn.
- Solar quality, GHI-threshold Spearman, Taylor, permutation importance, SHAP, hourly error, quantile reliability, cloud regimes, MBCn diagnostics, three-condition evaluation, cold-start, TRI and flexible-load modules.
- Temporary compatibility re-exports for previous `gridvia` imports.

## Technology implementation state

| Technology | State | Scope |
|---|---|---|
| Solar PV | First implemented domain | Extraction completed for main acquisition, preparation, model and analysis responsibilities; end-to-end scientific equivalence remains pending |
| Wind | Planned, not implemented | Extension package/config only |
| Hydroelectric | Planned, not implemented | Extension package/config only |
| Thermoelectric | Planned, not implemented | Extension package/config only |

Do not reuse physical equations across technologies simply because the data sources or variable names overlap.

## Notebook state

The complete solar notebook is preserved as one active problem notebook with **91 cells (81 code, 10 Markdown)**. Its cell-to-module ledger is `docs/migration/notebook-cell-map.md`.

The notebook has **not yet** been reduced to the final approximate 10-line code cells. Extraction into modules does not itself prove numerical equivalence. No original code cell may be removed until its outputs/tables/figures are checked against the original result and the replacement is recorded.

## Scientific validation still required

- Live COES and CDS requests, response schemas and credentials.
- All 11 technical-sheet parses, GIS mappings and plant elevations.
- ERA5 local timestamp and derived-variable parity against existing outputs.
- Open-Meteo date/coordinate coverage, units and overlap with ERA5.
- MBCn corrected series and diagnostics against saved original outputs.
- AutoGluon fit-folder load/resume against actual local predictors.
- Walk-forward prediction idempotency against local `models/walkforward_v1/` artifacts.
- Taylor, Smart Persistence, SHAP, permutation and report equivalence.
- TCC timestamp joins, cloud categories, three-condition inference, cold-start and TRI.
- End-to-end controlled comparison against the original notebook.

## Artifact safety and storage

The cache signature uses file path, size, modification time and stage parameters; it does not compute full content hashes. Legacy Parquets can be adopted after schema checks; stale manifest-backed outputs and unrecognized model folders are preserved and cause explicit errors.

Google Drive archival is explicit through `NOMOYRA_DRIVE_ROOT`; the old `GRIDVIA_DRIVE_ROOT` remains an alias during migration. No local data or predictors are moved by a code update.
