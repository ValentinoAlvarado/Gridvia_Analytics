# Repository layout

- `src/nomoyra/core`: technology-neutral domain entities, interfaces, registries, execution, cache and storage.
- `src/nomoyra/data`: shared source adapters and dataset repositories.
- `src/nomoyra/evaluation`: shared forecast metrics.
- `src/nomoyra/technologies/solar`: solar-specific sources, preprocessing, features, models, MBCn and analyses.
- `src/nomoyra/technologies/wind`, `hydro`, `thermoelectric`: planned extension boundaries only.
- `src/nomoyra/applications`: cross-technology software applications.
- `conf`: common, technology and experiment configuration.
- `notebooks`: one notebook per scientific problem.
- `tests`: contracts, caching, data integrity, migration and notebook invariants.

Raw datasets, trained predictors and generated outputs remain outside Git. Hardware and firmware are out of scope.
