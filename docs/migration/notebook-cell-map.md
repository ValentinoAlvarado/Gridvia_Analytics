# Matriz de migración del notebook solar

## Identidad y conservación

- Notebook de origen: `master/main.ipynb` en el baseline de esta rama.
- Notebook activo: `notebooks/solar/solar_generation_forecasting.ipynb`.
- Estructura preservada: **91 celdas; 81 de código y 10 Markdown**.
- Límite verificado en el nuevo archivo: **7 líneas de código por celda como máximo**.
- No se ejecutó el notebook durante esta reestructuración. Las salidas embebidas de celdas se limpiaron para evitar presentar resultados antiguos como resultados de la nueva implementación.
- El notebook ahora contiene llamadas a servicios, inspección de resultados y comentarios explícitos de pendientes. No contiene bucles, funciones, clases, fórmulas, transformaciones de pandas, entrenamiento ni preparación de gráficos.
- Que el notebook cumpla el contrato de interfaz no demuestra equivalencia numérica. Las pruebas científicas indicadas abajo siguen abiertas cuando no hay datasets/resultados históricos accesibles.

## Correspondencia celda por celda

| Celda | Responsabilidad de la celda original | Destino actual | Estado real |
|---:|---|---|---|
| 0–1 | Introducción, alcance y entorno | Markdown preservado; dependencias en `pyproject.toml` | Preservado |
| 2 | Versión del paquete | `nomoyra.__version__` | Delegado |
| 3–4 | Configuración del experimento y servicios | `Config`, `SolarResearchWorkflow`, `SolarAnalysisWorkflow` | Delegado |
| 5–10 | Descarga COES, sesión, prueba de un mes y descarga reanudable | `COESDownloader.download_month`, `SolarResearchWorkflow.acquire_coes` | Implementado; validación live con cookie pendiente |
| 11–12 | Consolidación mensual CSV a formato largo | `PlantConsolidator`, `SolarResearchWorkflow.consolidate_generation` | Implementado; paridad de filas/valores pendiente |
| 13–15 | Historia operativa, umbral 0.05 MW y mínimo 18 meses | `PhysicalCleaner.filter_inclusion`, `SolarDataQuality` | Implementado; contraste con tabla original pendiente |
| 16–18 | GIS OSINERGMIN y tabla de coordenadas/cobertura | `ERA5Downloader.tabla_insumo`, `SolarResearchWorkflow.build_meteo_input` | Implementado; correspondencia GIS pendiente |
| 19 | Descarga ERA5-Land por planta | `ERA5Downloader.descargar` | Implementado; acceso CDS/credenciales pendiente |
| 20–21 | Total Cloud Cover y lectura ZIP/NetCDF | `ERA5CloudCoverDownloader`, `ERA5CloudCoverReader` | Implementado; cobertura/alineación temporal pendiente |
| 22 | Variables derivadas ERA5 y conversión a hora Perú | `ERA5Downloader.procesar` | Implementado; comparación numérica pendiente |
| 23 | Alineación visual de RUBI, CARHUAQUERO y YARUCAYA | `SolarDataAccessMixin.alignment_samples` | Delegado; inspección visual pendiente |
| 24 | Limpieza puntual P-vs-GHI exploratoria | `PhysicalCleaner.mark_pointwise` | Implementado; tabla de verdad científica pendiente |
| 25 | Corrección de limpieza por parada de día completo | `PhysicalCleaner.mark_full_day`, `SolarResearchWorkflow.prepare` | Implementado; paridad de timestamps/NaN pendiente |
| 26 | Diagnóstico visual de paradas de día completo | `SolarForecastPlotter.stopped_day_diagnostics` | Implementado; comparación de figuras pendiente |
| 27 | Días válidos, días con NaN, horas válidas | `SolarDataQuality.valid_days`, `SolarAnalysisWorkflow.quality_reports` | Delegado; paridad de agregados pendiente |
| 28 | Rejilla horaria, huecos y duplicados | `TemporalValidator` | Implementado; test unitario añadido |
| 29 | Sensibilidad Spearman a umbrales GHI 0/5/10/50/100 | `SolarDataQuality.ghi_threshold_sensitivity` | Implementado; contraste numérico pendiente |
| 30 | Heatmap Spearman y distribuciones entre plantas | `SolarVisualization.correlation_eda` | Implementado; paridad de figuras pendiente |
| 31 | Descarga de fichas técnicas COES | `FichaDownloader` | Implementado; validación de los archivos locales pendiente |
| 32 | Parser de hojas COES, campos de módulos/inversores y canonización | `COESTechnicalSheetParser`, `SolarMetadataNormalizer` | Modularizado; comparación de las fichas reales pendiente |
| 33 | Elevación y ensamblaje de variables estáticas | `StaticFeatureBuilder`, `OpenElevationSource` | Implementado; paridad de las 11 plantas pendiente |
| 34 | Diagnóstico del entorno CUDA | Se mantiene como comentario de diagnóstico de entorno | No es análisis científico |
| 35–38 | Validación de esquema, TSDF, NaN de target y covariables | `SolarTrainingDataValidator` | Implementado; reporte local pendiente |
| 39 | Métrica Pearson R para análisis | `PearsonR` | Implementado; comparar contra resultados históricos |
| 40 | Clase de baseline Smart Persistence | `SmartPersistenceModelV2` | Existe como adaptador de modelo; no debe confundirse con el cálculo baseline del análisis |
| 41–43 | Configuración y ejecución walk-forward | `WalkForwardDataset`, `WalkForwardFitManager`, `DailyPredictionWriter`, `WalkForwardRunner` | Descompuesto; carga/reanudación de fits locales pendiente |
| 44–45 | Evaluación de predicciones y diagnóstico de columnas | `SolarForecastScorecard`, `SolarAnalysisWorkflow.predictions` | Implementado para nMAE, nRMSE, WQL, SQL, R, media y mediana; paridad pendiente |
| 46–47 | Inspección interna de AutoGluon y archivos Parquet | La introspección queda encapsulada; la carga se delega a `load_predictions` | Sin lógica inline |
| 48–50 | Baseline Smart Persistence por planta y cobertura común | `SmartPersistenceAudit.build_baseline`, `smart_persistence_audit`, `smart_persistence_coverage` | Fórmula migrada; comparar muestra/valores con artefactos originales pendiente |
| 51–54 | Estadísticas Taylor globales y por planta | `TaylorStatistics`, `TaylorDiagramPlotter.plot`, `plot_by_asset` | Implementado; equivalencia numérica/gráfica pendiente |
| 55 | Permutation Importance para covariables meteorológicas | `SolarPermutationImportance` y `SolarForecastPlotter.permutation_importance` | Implementado; compatibilidad de predictor real pendiente |
| 56–59 | Acceso a modelos internos del predictor tabular | `SolarShapAnalyzer.load_booster` | Encapsulado fuera del notebook |
| 60 | SHAP sobre DirectTabular q=0.5 | `SolarShapAnalyzer` | Implementado; versión de booster, muestra y valores SHAP pendientes de comparar |
| 61 | Pronóstico de un día por modelo | `SolarVisualization.forecast_day` | Delegado; paridad visual pendiente |
| 62–63 | Fiabilidad cuantílica y error por hora | `SolarForecastDiagnostics`, `SolarForecastPlotter` | Implementado; paridad de tablas/figuras pendiente |
| 64 | Heatmap nMAE modelo × planta | `SolarForecastPlotter.model_asset_heatmap` | Implementado; paridad de agregación/figura pendiente |
| 65 | Inspección manual de archivos TCC | `ERA5CloudCoverReader` y servicio de adquisición | Encapsulado |
| 66–67 | nMAE por régimen de nubosidad, heatmap, barras top-3 y tablas | `SolarForecastDiagnostics.cloud_regimes`, `SolarForecastPlotter.cloud_regimes`, `ResearchTableRenderer` | Implementado; alineación local y paridad pendiente |
| 68–70 | Dependencias y adquisición Open-Meteo Historical | Extra `solar`, `OpenMeteoHistoricalDownloader`, `openmeteo_summary` | Implementado; validación con proveedor pendiente |
| 71 | Corrección de sesgo MBCn ERA5 → Open-Meteo | `SolarMBCnExperiment` | Implementado; comparar series corregidas pendientes |
| 72 | KS de GHI diurno y comparación distribucional MBCn | `MBCnDiagnostics`, `mbcn_daylight_ghi` | Implementado; paridad estadística pendiente |
| 73 | Lectura del cache histórico de tres condiciones | `cached_three_condition_results` | Implementado; archivo local requerido |
| 74 | Inferencia separada ERA5/OM crudo/OM corregido con predictor guardado | Requiere runner de inferencia por condición y validación del predictor | **Pendiente; no se simula como implementado** |
| 75 | Simulación de carga flexible CLEMESI y SoC | `FlexibleLoadController`, `analysis.flexible_load` | Implementado; comparar exactamente la secuencia de 24 horas pendiente |
| 76–87 | GIS/COES/ERA5/elevación, alineación, reutilización de predictor y cold-start de planta excluida | `SolarColdStartEvaluator` cubre el adaptador de inferencia; no cubre todavía la adquisición/preparación completa | **Parcial; orquestación de datos, compatibilidad y salida pendiente** |
| 88 | TRI Riley 5×5 / 9 km versus nMAE | `TerrainRuggednessAnalyzer`, `analysis.terrain`, `SolarForecastPlotter.terrain_association` | Implementado; comparar los 11 valores y p-valores pendiente |
| 89–90 | SQL y pruebas pareadas/Wilcoxon | `PairedForecastTests`, `ThreeConditionExperiment.paired_wilcoxon` | Infraestructura implementada; paridad de muestras/métricas pendiente |

## Criterios para cerrar equivalencia

Para cada fila con paridad pendiente se debe comparar, usando los mismos inputs originales: columnas y dtypes, número de filas, claves `(item_id, timestamp)`, cobertura temporal, NaN, unidades, parámetros, valores y agregaciones. Para figuras se comparan datos de origen y escalas además del aspecto visual. Un test de importación o una ejecución sin excepción no constituye evidencia de equivalencia.

Los artefactos históricos de `master` se restauran byte-a-byte cuando fueron retirados por la refactorización anterior. No deben regenerarse con los módulos nuevos hasta que exista una comparación documentada.

## Seguridad de ejecución

El notebook no ejecuta descargas masivas, entrenamiento, SHAP, MBCn o TRI al abrirse. Esas operaciones permanecen como llamadas explícitas del usuario. Los archivos locales de datos, modelos y predicciones no se eliminan ni sobrescriben por esta refactorización.
