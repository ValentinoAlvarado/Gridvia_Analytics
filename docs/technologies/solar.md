# Solar photovoltaic technology

**Status:** first implemented technology; scientific and provider integration gates remain open.

The existing module covers COES generation acquisition/consolidation, ERA5-Land weather, TCC, Open-Meteo, technical-sheet and static-feature extraction, PV-specific P-vs-GHI cleaning, walk-forward model evaluation, Smart Persistence, MBCn, forecast diagnostics and research visualizations.

Solar-specific quantities and calculations remain inside the solar package: irradiance, module temperature, PV capacity, DC/AC generation where measured, PV-specific clear-sky baselines, and PV physical-cleaning criteria. Meteorological measurements are not substituted for measured electrical generation.

Current migration/equivalence status is tracked in `docs/migration/notebook-cell-map.md` and `docs/migration/status.md`. No claim is made that every original numerical result has been reproduced.
