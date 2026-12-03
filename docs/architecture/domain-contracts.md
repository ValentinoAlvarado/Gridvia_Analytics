# Nomoyra domain contracts and cardinality

## Layer boundaries

- `nomoyra.core`: domain entities, abstract interfaces, registries, configuration, artifact cache, storage and pipeline execution.
- `nomoyra.data`: provider adapters and technology-neutral dataset repositories.
- `nomoyra.evaluation`: forecast metrics whose definitions do not depend on generation physics.
- `nomoyra.technologies.<technology>`: technology-specific variables, equations, data preparation, models and experiments.
- `nomoyra.applications`: cross-technology software simulations.
- `notebooks`: one notebook per scientific problem, as a thin orchestration/presentation layer.
- `conf`: base, technology and experiment configuration.

## Domain objects

### Technology

`TechnologyCode` enumerates solar PV, wind, hydroelectric and thermoelectric. `TechnologyRegistry` enforces 1:1 cardinality between a registered code and its active `TechnologyModule`. Each module owns its variable schema, asset validation and experiment creation.

Only `SolarPVModule` is implemented. Wind, hydroelectric and thermoelectric are extension boundaries with planned implementation gates, not physical models.

### Asset and location

One technology module can validate many `EnergyAsset` instances. Each asset has one technology code, stable asset ID, positive nominal capacity and one `GeoLocation`. Coordinates are range-checked. Technology-specific metadata remains extensible until its schema is defined by the physics and source requirements.

### Variable and experiment

Each `VariableSpec` declares name, unit, role, physical domain and optional frequency. Roles distinguish:

- `TARGET`: dependent variable being forecast.
- `OBSERVED`: measured variable not necessarily used as target.
- `KNOWN_COVARIATE`: exogenous variable available for the forecast horizon.
- `PAST_COVARIATE`: historical variable unavailable over the forecast horizon.
- `STATIC`: time-invariant asset metadata.
- `EXOGENOUS`: external driver.

Each `ExperimentSpec` has exactly one target and zero or more dynamic/static variables. Duplicate names are rejected. Physical variables must be defined by the relevant technology module, not inferred from another generation domain.

The solar target is active generation in MW. Solar dynamic covariates include GHI in W/m², air temperature in °C, relative humidity in %, wind speed in m/s, pressure in hPa and precipitation in mm. Solar static variables include latitude, longitude and elevation. This is a PV schema, not a universal generation schema.

## Interfaces

- `SourceAdapter[Request, Result]`: provider identity, request cache key and fetch contract.
- `DatasetRepository`: canonical dataset loading/persistence abstraction.
- `FeatureEngineer`: declared output schema and observation/asset transformation.
- `ForecastModel`: fit/predict contract independent of a specific ML framework.
- `TechnologyModule`: technology ID, variable schema, asset validation and experiment definition.
- `PipelineStep`: dependencies, inputs, outputs, parameters, version and execution.
- `PipelineRunner`: dependency closure, topological ordering and cache-aware execution.

## Cardinality table

| Relationship | Cardinality |
|---|---|
| Technology code → active technology module | 1:1 |
| Technology module → energy assets | 1:N |
| Experiment → target variable | exactly 1 |
| Experiment → covariates/static variables | 0:N |
| Experiment → model candidates | 1:N |
| Model registry → model ID | 1:1 |
| Source registry → source ID | 1:1 |
| Pipeline registry → pipeline steps | 1:N |
| Pipeline step → dependencies | 0:N |
| Pipeline step → output artifacts | 1:N |

## Shared versus technology-specific responsibilities

### Share only when semantics agree

Provider HTTP/session handling, local caches, Parquet repositories, path/configuration resolution, artifact manifests, common timestamp contracts and technology-neutral forecast metrics.

### Keep in the physical technology domain

PV power generation and GHI/clear-sky relations, P-vs-GHI cleaning and solar metadata; wind power curves and wake losses; hydro head/flow/turbine conversion; thermal fuel, heat-rate, efficiency and dispatch constraints.

A wind-speed covariate in a PV model does not make it a wind-power model. Identical provider names do not prove identical units, temporal semantics or physical meaning.

## Artifact lifecycle

1. Load layered experiment configuration.
2. Check raw source files; request only absent/invalid ranges.
3. Compare stage manifests against input metadata, parameters and output metadata.
4. Adopt legacy Parquet only after schema validation.
5. Write computed output to a temporary file and atomically replace the destination.
6. Record the stage manifest only after a successful write.
7. Reuse recognized model fit directories and prediction Parquets.
8. Preserve stale/unrecognized outputs and stop rather than overwriting silently.
9. Archive completed experiment outputs only through explicit Drive archival.

The current cache signature uses canonical path, file size and modification time plus parameters; it is not a cryptographic digest of file contents. Increment a stage/implementation version whenever scientific code changes.

## Namespace migration

`nomoyra` is the only supported Python namespace and the only namespace included in the distribution. The former `gridvia` compatibility package and import aliases are removed on this branch; callers must import from `nomoyra`. The GitHub repository slug is an external repository setting and is handled separately in `docs/migration/status.md`.
