# Repository architecture and current package responsibilities

## Shared package layer

- `nomoyra.core`: domain types, configuration, contracts, registries, execution and artifact caching.
- `nomoyra.data`: provider/source abstractions, data repositories, ingestion and generic transformations.
- `nomoyra.evaluation`: reusable scoring and statistical evaluation primitives.
- `nomoyra.models`: generic model contracts and adapters.
- `nomoyra.visualization`: cross-technology visualization infrastructure.
- `nomoyra.applications`: application workflows that may consume one or more technology modules without merging their physical equations.

## Implemented technology

`nomoyra.technologies.solar` is the only technology with a substantive implementation at this point. Its current responsibilities include:

- `sources`: COES, ERA5-Land, ERA5 TCC, technical-sheet and Open-Meteo adapters.
- `data`: generation consolidation, temporal validation, meteorology and PV-specific cleaning.
- `features`: static features from technical sheets, OSINERGMIN GIS and elevation.
- `physics`: PV-specific calculations where implemented.
- `models`: Smart Persistence and AutoGluon-related adapters.
- `models.walkforward`: input validation/signatures, fit loading/training, daily prediction persistence and orchestration.
- `orchestration`: external acquisition, preparation and model execution stages.
- `analysis.services`: data access, forecast diagnostics, explainability, research experiments and plotting orchestration.
- `experiments`: MBCn, cold-start, three-condition and terrain experiments.

The public `SolarResearchWorkflow` and `SolarAnalysisWorkflow` remain facades. The domain code is separated into cohesive service modules; this is not a collection of empty placeholder packages.

## Planned technology boundaries

`wind`, `hydro` and `thermoelectric` currently contain only package entry points and per-technology YAML configuration. They are not operational technology modules. Implement each future domain with its own domain variables, units, constraints, equations, sources, validation, models and experiment definitions.

## Cross-domain applications

An application may coordinate data and predictions from multiple technology modules. It may use shared contracts for timestamps, model metadata and experiment manifests, but each technology remains responsible for its own physical semantics and validations.

## Architectural dependency rule

Technology-specific packages may depend on shared core contracts and data infrastructure. Shared core modules must not import technology-specific implementations. Application orchestration may depend on multiple technology providers, but a solar-specific model or equation must never be promoted to a generic energy implementation merely to achieve symmetry.
