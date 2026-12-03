# Solar notebook cell-to-module migration map

Source of truth: `master/main.ipynb`, containing 91 cells (81 code, 10 Markdown). Active working copy: `notebooks/solar/solar_generation_forecasting.ipynb`.

This ledger records extraction, not proven numerical equivalence. Keep every original cell until the replacement has been compared against saved intermediate data, metrics, tables or figures.

| Original cells | Responsibility | New module | Status |
|---:|---|---|---|
| 0–4 | Introduction, dependencies and layered configuration | `nomoyra.core.Config`, `pyproject.toml` | Extracted |
| 5–10 | COES monthly downloads and resume | `COESDownloader` | Extracted; live COES validation pending |
| 11–12 | Monthly CSV consolidation | `PlantConsolidator` | Extracted; result parity pending |
| 13–15 | Operating history, 18 months and 0.05 MW | `SolarDataQuality`, `PhysicalCleaner` | Thresholds encoded; validate against the source table |
| 16–18 | OSINERGMIN GIS and meteo input | `ERA5Downloader.tabla_insumo` | Extracted; GIS integration pending |
| 19 | ERA5-Land timeseries | `ERA5Downloader.descargar` | Extracted; live CDS validation pending |
| 20–21 | ERA5 total cloud cover and ZIP/NetCDF | `ERA5CloudCoverDownloader`, `ERA5CloudCoverReader` | Extracted; timestamp parity pending |
| 22 | ERA5 derived meteorological variables and UTC−5 | `ERA5Downloader.procesar` | Extracted; numerical parity pending |
| 23, 26 | Visual time alignment and stopped days | `SolarVisualization` | Partially extracted; stopped-day figure remains pending |
| 24–25 | Pointwise/full-day P-vs-GHI cleaning | `PhysicalCleaner` | Extracted; physical truth-table regression tests pending |
| 27 | Valid days and hours | `SolarDataQuality.valid_days` | Extracted; summary parity pending |
| 28 | Hourly-grid integrity | `TemporalValidator` | Extracted and unit-tested |
| 29 | Spearman GHI thresholds >0, 5, 10, 50, 100 | `SolarDataQuality.ghi_threshold_sensitivity` | Thresholds and 100-row per-plant gate encoded |
| 30 | Spearman heatmap and distribution | `SolarVisualization.correlation_eda` | Extracted; figure parity pending |
| 31–33 | COES sheets, PV static features and elevation | `FichaDownloader`, `StaticFeatureBuilder`, `OpenElevationSource` | Extracted; 11-workbook parity pending |
| 34–38 | Training schema and missing-value inspection | `SolarTrainingDataValidator` | Extracted; report parity pending |
| 39 | Pearson correlation scorer | `PearsonR` | Extracted |
| 40 | PV Smart Persistence baseline | `SmartPersistenceModelV2` | Existing model module; numerical parity pending |
| 41–43 | AutoGluon walk-forward | `WalkForwardRunner`, `SolarForecastingPipeline` | Extracted; saved-fit resume validation pending |
| 44–50 | Forecast metrics and baseline comparison | `ForecastMetrics`, `SmartPersistenceAudit` | Extracted; original metric parity pending |
| 51–54 | Taylor statistics and diagrams | `TaylorStatistics`, `TaylorDiagramPlotter` | Extracted; figure/value parity pending |
| 55–59 | Permutation importance | `SolarPermutationImportance` | Extracted; AutoGluon API version validation pending |
| 60 | SHAP for DirectTabular q=0.5 | `SolarShapAnalyzer` | Extracted; booster/feature parity pending |
| 61–64 | Forecast plots, reliability, hourly error and model/plant comparison | `SolarVisualization`, `SolarForecastDiagnostics` | Main outputs extracted; report parity pending |
| 65–67 | TCC/cloud regimes | `ERA5CloudCoverReader`, `SolarForecastDiagnostics.cloud_regimes` | Extracted; local-time join/categories pending |
| 68–70 | Open-Meteo Historical Forecast | `OpenMeteoHistoricalDownloader` | Extracted with date/coordinate-aware cache; live provider pending |
| 71–73 | MBCn and distribution diagnostics | `SolarMBCnExperiment`, `MBCnDiagnostics` | Extracted; series and statistic parity pending |
| 74 | ERA5/raw/corrected conditions | `ThreeConditionExperiment` | Evaluation extracted; separate condition inference pending |
| 75 | CLEMESI flexible-load simulation | `FlexibleLoadController` | Parameters retained; compare exact 24-hour state series |
| 76–87 | Cold-start and additional assets | `SolarColdStartEvaluator` | Predictor inference extracted; source/preparation flow pending |
| 88 | 5×5, 9-km Riley TRI | `TerrainRuggednessAnalyzer` | Geometry/formula encoded; compare 11-plant TRI table |
| 89–90 | Paired SQL/Wilcoxon analysis | `PairedForecastTests` | Generic paired test extracted; exact original score/pairs pending |

## Final notebook form

After scientific comparisons, an orchestration cell should be short and delegate its work:

    cfg = Config.for_experiment("solar", "forecasting_v1")
    workflow = SolarResearchWorkflow(cfg)
    prepared = workflow.prepare()
    analysis = SolarAnalysisWorkflow(workflow)

Subsequent code cells call one analysis method and display its result. Acquisitions, MBCn, model fitting, SHAP and TRI remain explicit actions, never implicit side effects of opening the notebook.

No source cell is deleted until its replacement passes schema/unit tests, saved-output comparisons, figure/report comparisons and a second-run idempotency check.
